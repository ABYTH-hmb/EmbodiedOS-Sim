/*
 * embodied-buffer：受管缓冲的 P2 核心用例（对应计划 11/29–12/5 的 G2a）。
 *
 * 五组断言，每组都打印固定字符串，宿主侧按字符串判定：
 *   1) 导入与重复导入（同一 memfd 两个对象；查询；销毁）
 *   2) 并发准入（8 个子进程各导入 1 MiB，类别 AI 额度 4 MiB → 恰好 4 成功 4 EDQUOT）
 *      并在子进程退出后验证配额与对象全部回收（owner 退出路径）
 *   3) 生命周期（销毁 → 部分 munmap 触发 VMA 分裂 → 仅剩的映射仍可读 → 最后映射释放才回账）
 *   4) 受管环形缓冲（内存来自用户 memfd，被内核登记为受管对象；消费者持租约；
 *      生产者中途 BUF_DESTROY，消费者仍能读完剩余帧；全部释放后才回收）
 *   5) 压力循环（1500 次 create→mmap→destroy→munmap，计数与配额回到起点）
 *
 * 判错约定：libembodied 的 ioctl 成功时返回"写回字节数"，所以一律用 `< 0` 判错。
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdalign.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#include "libembodied.h"

#define BUF_PAGE 4096ull
#define BUF_SUITE_FILE "/dev/embodied"

/* ---------- 小工具 ---------- */

static uint64_t now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ull + (uint64_t)ts.tv_nsec;
}

/* 读文本观测面里的某个 key（26 行 "key value"；新增 4 个按类用量后为 30 行）。 */
static int counter_value(const char *key, uint64_t *out) {
    char buf[BUF_PAGE];
    int fd = open(BUF_SUITE_FILE, O_RDONLY);
    if (fd < 0) {
        return -1;
    }
    ssize_t n = pread(fd, buf, sizeof(buf) - 1, 0);
    close(fd);
    if (n <= 0) {
        return -1;
    }
    buf[n] = '\0';
    size_t klen = strlen(key);
    char *line = buf;
    while (line != NULL && *line != '\0') {
        char *end = strchr(line, '\n');
        if (end != NULL) {
            *end = '\0';
        }
        if (strncmp(line, key, klen) == 0 && line[klen] == ' ') {
            *out = strtoull(line + klen + 1, NULL, 10);
            return 0;
        }
        line = (end != NULL) ? end + 1 : NULL;
    }
    return -1;
}

static int wait_counter(const char *key, uint64_t expected, int polls) {
    uint64_t v = ~0ull;
    for (int i = 0; i < polls; i++) {
        if (counter_value(key, &v) == 0 && v == expected) {
            return 0;
        }
        usleep(2000);
    }
    fprintf(stderr, "wait_counter %s expected=%llu got=%llu\n", key,
            (unsigned long long)expected, (unsigned long long)v);
    return -1;
}

/* 创建一个已 seal 的 memfd，长度固定为 size（调用方负责 close）。
 * 注意：必须带 MFD_ALLOW_SEALING，否则这个 memfd 不允许加 seal，F_ADD_SEALS 会返回 EPERM。 */
static int make_sealed_memfd(uint64_t size, uint32_t seal_mask) {
    int fd = (int)syscall(SYS_memfd_create, "emb-buffer",
                          (unsigned)(MFD_CLOEXEC | MFD_ALLOW_SEALING));
    if (fd < 0) {
        return -1;
    }
    if (ftruncate(fd, (off_t)size) != 0) {
        close(fd);
        return -1;
    }
    if (seal_mask != 0 && fcntl(fd, F_ADD_SEALS, (int)seal_mask) != 0) {
        close(fd);
        return -1;
    }
    return fd;
}

static void fill_pattern(unsigned char *p, size_t bytes, uint32_t seed) {
    for (size_t i = 0; i < bytes; i++) {
        p[i] = (unsigned char)((seed * 17u + i * 29u) & 0xffu);
    }
}

static int check_pattern(const unsigned char *p, size_t bytes, uint32_t seed) {
    for (size_t i = 0; i < bytes; i++) {
        if (p[i] != (unsigned char)((seed * 17u + i * 29u) & 0xffu)) {
            return -1;
        }
    }
    return 0;
}

/* ---------- 1) 导入与重复导入 ---------- */

static int import_case(void) {
    const uint64_t size = 8192;
    int fd = make_sealed_memfd(size, F_SEAL_SHRINK | F_SEAL_GROW);
    if (fd < 0) {
        printf("BUF_IMPORT_MEMFD_FAILED errno=%d\n", errno);
        return -1;
    }
    uint64_t h1 = 0, h2 = 0;
    uint64_t base = 0;
    (void)counter_value("buffer_objects", &base);
    if (emb_buf_import(fd, EMB_CLASS_SC, size, &h1) < 0) {
        printf("BUF_IMPORT_FAILED errno=%d\n", errno);
        close(fd);
        return -1;
    }
    /* 同一个 memfd 可以登记出两个独立对象：它们各自计账、各自有代际。 */
    if (emb_buf_import(fd, EMB_CLASS_SC, size, &h2) < 0) {
        printf("BUF_IMPORT_SECOND_FAILED errno=%d\n", errno);
        emb_buf_destroy(h1);
        close(fd);
        return -1;
    }
    if (h1 == h2) {
        printf("BUF_IMPORT_SAME_HANDLE\n");
        emb_buf_destroy(h1);
        emb_buf_destroy(h2);
        close(fd);
        return -1;
    }
    struct emb_buf_status st;
    memset(&st, 0, sizeof(st));
    if (emb_buf_query(h1, &st) < 0) {
        printf("BUF_IMPORT_QUERY_FAILED errno=%d\n", errno);
        emb_buf_destroy(h1);
        emb_buf_destroy(h2);
        close(fd);
        return -1;
    }
    uint64_t objects = 0;
    if (counter_value("buffer_objects", &objects) != 0 || objects != base + 2) {
        printf("BUF_IMPORT_OBJECTS_MISMATCH base=%llu now=%llu\n",
               (unsigned long long)base, (unsigned long long)objects);
        emb_buf_destroy(h1);
        emb_buf_destroy(h2);
        close(fd);
        return -1;
    }
    printf("BUF_IMPORT_OK h1=%llu h2=%llu class=%s size=%llu objects=%llu\n",
           (unsigned long long)h1, (unsigned long long)h2,
           emb_task_class_name(st.class), (unsigned long long)st.size,
           (unsigned long long)objects);

    if (emb_buf_destroy(h1) < 0 || emb_buf_destroy(h2) < 0) {
        printf("BUF_IMPORT_DESTROY_FAILED errno=%d\n", errno);
        close(fd);
        return -1;
    }
    if (wait_counter("buffer_objects", base, 200) != 0) {
        printf("BUF_IMPORT_RECLAIM_FAILED\n");
        close(fd);
        return -1;
    }
    printf("BUF_IMPORT_RECLAIMED objects=%llu\n", (unsigned long long)base);
    close(fd);
    return 0;
}

/* ---------- 2) 并发准入 + owner 退出回收 ---------- */

#define BUF_RACE_PROCS 8
#define BUF_RACE_BYTES (1024ull * 1024ull) /* 8 × 1 MiB 竞逐 4 MiB 的 AI 额度 */

static int concurrent_case(void) {
    uint64_t base_ai = 0, base_objects = 0;
    (void)counter_value("buffer_used_inference", &base_ai);
    (void)counter_value("buffer_objects", &base_objects);

    int result_pipe[2], release_pipe[2];
    if (pipe(result_pipe) != 0 || pipe(release_pipe) != 0) {
        printf("BUF_RACE_PIPE_FAILED errno=%d\n", errno);
        return -1;
    }
    pid_t kids[BUF_RACE_PROCS];
    for (int i = 0; i < BUF_RACE_PROCS; i++) {
        pid_t pid = fork();
        if (pid < 0) {
            printf("BUF_RACE_FORK_FAILED errno=%d\n", errno);
            return -1;
        }
        if (pid == 0) {
            close(result_pipe[0]);
            close(release_pipe[1]);
            int fd = make_sealed_memfd(BUF_RACE_BYTES, F_SEAL_SHRINK | F_SEAL_GROW);
            unsigned char verdict = 1; /* 1 = 意外错误 */
            if (fd >= 0) {
                uint64_t h = 0;
                if (emb_buf_import(fd, EMB_CLASS_AI, BUF_RACE_BYTES, &h) == 0) {
                    verdict = 0; /* 准入成功 */
                } else if (errno == EDQUOT) {
                    verdict = 2; /* 被配额拒绝，这是预期的另一半 */
                }
            } else {
                verdict = 3; /* memfd 创建失败 */
            }
            /* 先报结果再阻塞：父进程要按结果判断，不能让父进程等一个"还没写结果"的管道。 */
            (void)!write(result_pipe[1], &verdict, 1);
            if (verdict == 0) {
                /* 保持对象存活，等父进程检查完额度再放行。 */
                unsigned char token = 0;
                (void)!read(release_pipe[0], &token, 1);
            }
            _exit(0);
        }
        kids[i] = pid;
    }
    close(result_pipe[1]);
    close(release_pipe[0]);

    unsigned ok = 0, denied = 0, bad = 0;
    for (int i = 0; i < BUF_RACE_PROCS; i++) {
        unsigned char verdict = 0xff;
        if (read(result_pipe[0], &verdict, 1) != 1) {
            bad++;
            continue;
        }
        if (verdict == 0) {
            ok++;
        } else if (verdict == 2) {
            denied++;
        } else {
            bad++;
        }
    }

    uint64_t used_ai = 0;
    (void)counter_value("buffer_used_inference", &used_ai);
    uint64_t objects = 0;
    (void)counter_value("buffer_objects", &objects);

    printf("BUF_RACE ok=%u denied=%u bad=%u used_ai=%llu objects=%llu\n", ok, denied,
           bad, (unsigned long long)used_ai, (unsigned long long)objects);

    int rc = 0;
    if (ok != 4 || denied != 4 || bad != 0) {
        printf("BUF_RACE_VERDICT_MISMATCH ok=%u denied=%u bad=%u\n", ok, denied, bad);
        rc = -1;
    }
    if (used_ai != base_ai + 4ull * BUF_RACE_BYTES) {
        printf("BUF_RACE_QUOTA_MISMATCH used_ai=%llu expected=%llu\n",
               (unsigned long long)used_ai,
               (unsigned long long)(base_ai + 4ull * BUF_RACE_BYTES));
        rc = -1;
    }
    if (objects != base_objects + ok) {
        printf("BUF_RACE_OBJECTS_MISMATCH objects=%llu expected=%llu\n",
               (unsigned long long)objects, (unsigned long long)(base_objects + ok));
        rc = -1;
    }
    if (rc == 0) {
        printf("BUF_RACE_ADMISSION_OK used_ai=%llu\n", (unsigned long long)used_ai);
    }

    /* 放行子进程：它们退出时走 owner 退出钩子，对象与租约都应被回收。 */
    for (int i = 0; i < BUF_RACE_PROCS; i++) {
        unsigned char token = 1;
        (void)!write(release_pipe[1], &token, 1);
    }
    for (int i = 0; i < BUF_RACE_PROCS; i++) {
        int status = 0;
        (void)waitpid(kids[i], &status, 0);
    }
    close(release_pipe[1]);
    close(result_pipe[0]);

    if (wait_counter("buffer_used_inference", base_ai, 400) != 0 ||
        wait_counter("buffer_objects", base_objects, 400) != 0) {
        printf("BUF_OWNER_EXIT_RECLAIM_FAILED\n");
        return -1;
    }
    printf("BUF_OWNER_EXIT_RECLAIM used_ai=%llu objects=%llu\n",
           (unsigned long long)base_ai, (unsigned long long)base_objects);
    return rc;
}

/* ---------- 3) 生命周期：销毁 + VMA 分裂 + 最后映射才回收 ---------- */

static int lifecycle_case(void) {
    const uint64_t size = 8192;
    uint64_t base_sc = 0, base_objects = 0;
    (void)counter_value("buffer_used_sensor", &base_sc);
    (void)counter_value("buffer_objects", &base_objects);

    uint64_t h = 0;
    if (emb_buf_create(EMB_CLASS_SC, size, &h) < 0) {
        printf("BUF_LIFE_CREATE_FAILED errno=%d\n", errno);
        return -1;
    }
    unsigned char *p = mmap(NULL, (size_t)size, PROT_READ | PROT_WRITE, MAP_SHARED,
                            emb_fd(), (off_t)(h << 12));
    if (p == MAP_FAILED) {
        printf("BUF_LIFE_MMAP_FAILED errno=%d\n", errno);
        emb_buf_destroy(h);
        return -1;
    }
    fill_pattern(p, (size_t)size, 7);

    if (emb_buf_destroy(h) < 0) {
        printf("BUF_LIFE_DESTROY_FAILED errno=%d\n", errno);
        munmap(p, (size_t)size);
        return -1;
    }
    uint64_t closing = 0;
    (void)counter_value("buffer_closing_bytes", &closing);
    if (closing < size) {
        printf("BUF_LIFE_CLOSING_MISMATCH closing=%llu size=%llu\n",
               (unsigned long long)closing, (unsigned long long)size);
        munmap(p, (size_t)size);
        return -1;
    }
    printf("BUF_LIFE_DESTROY_DEFERRED closing=%llu\n", (unsigned long long)closing);

    /* 只解除前 4 KiB：VMA 在这里被分裂成两段，各自持一份引用；
     * 已解除的那一段释放自己的引用，但对象不应被销毁。 */
    if (munmap(p, (size_t)BUF_PAGE) != 0) {
        printf("BUF_LIFE_PARTIAL_UNMAP_FAILED errno=%d\n", errno);
        munmap(p + BUF_PAGE, (size_t)(size - BUF_PAGE));
        return -1;
    }
    (void)counter_value("buffer_closing_bytes", &closing);
    if (closing < size) {
        printf("BUF_LIFE_PARTIAL_UNMAP_TOO_EARLY closing=%llu\n",
               (unsigned long long)closing);
        munmap(p + BUF_PAGE, (size_t)(size - BUF_PAGE));
        return -1;
    }
    printf("BUF_LIFE_PARTIAL_UNMAP_KEPT closing=%llu\n", (unsigned long long)closing);

    /* 仅剩的第二页仍必须可读，且内容没有被清掉。 */
    if (check_pattern(p + BUF_PAGE, (size_t)(size - BUF_PAGE), 7) != 0) {
        printf("BUF_LIFE_SURVIVING_PAGE_CORRUPT\n");
        munmap(p + BUF_PAGE, (size_t)(size - BUF_PAGE));
        return -1;
    }
    printf("BUF_LIFE_SURVIVING_PAGE_OK bytes=%llu\n",
           (unsigned long long)(size - BUF_PAGE));

    if (munmap(p + BUF_PAGE, (size_t)(size - BUF_PAGE)) != 0) {
        printf("BUF_LIFE_FINAL_UNMAP_FAILED errno=%d\n", errno);
        return -1;
    }
    if (wait_counter("buffer_closing_bytes", 0, 400) != 0 ||
        wait_counter("buffer_used_sensor", base_sc, 400) != 0 ||
        wait_counter("buffer_objects", base_objects, 400) != 0) {
        printf("BUF_LIFE_RECLAIM_FAILED\n");
        return -1;
    }
    printf("BUF_LIFE_RECLAIMED used_sensor=%llu\n", (unsigned long long)base_sc);
    return 0;
}

/* ---------- 4) 受管环形缓冲：内存来自用户 memfd，内核登记 + 租约保护 ---------- */

#define RING_SLOTS 8u
#define RING_FRAMES 32u
#define RING_PAYLOAD 256u

struct ring_hdr {
    _Atomic uint64_t prod;
    _Atomic uint64_t cons;
    _Atomic uint64_t consumed; /* 子进程写：已消费帧数，供父进程观察进度 */
    _Atomic uint64_t rented;   /* 子进程写：是否已持有租约（1/0） */
    uint32_t slots;
    uint32_t slot_bytes;
};

struct ring_slot {
    uint64_t seq;
    uint32_t sum;
    uint32_t bytes;
    unsigned char payload[RING_PAYLOAD];
};

static uint32_t simple_sum(const unsigned char *p, size_t n) {
    uint32_t s = 2166136261u;
    for (size_t i = 0; i < n; i++) {
        s = (s ^ p[i]) * 16777619u;
    }
    return s;
}

static int ring_case(void) {
    const uint64_t hdr_bytes = (uint64_t)BUF_PAGE;
    const uint64_t total = hdr_bytes + (uint64_t)RING_SLOTS * sizeof(struct ring_slot);
    const uint64_t map_bytes = (total + BUF_PAGE - 1) / BUF_PAGE * BUF_PAGE;

    uint64_t base_sc = 0;
    (void)counter_value("buffer_used_sensor", &base_sc);

    int fd = make_sealed_memfd(map_bytes, F_SEAL_SHRINK | F_SEAL_GROW);
    if (fd < 0) {
        printf("BUF_RING_MEMFD_FAILED errno=%d\n", errno);
        return -1;
    }
    unsigned char *base = mmap(NULL, (size_t)map_bytes, PROT_READ | PROT_WRITE, MAP_SHARED,
                               fd, 0);
    if (base == MAP_FAILED) {
        printf("BUF_RING_USERMAP_FAILED errno=%d\n", errno);
        close(fd);
        return -1;
    }
    struct ring_hdr *hdr = (struct ring_hdr *)base;
    struct ring_slot *slots = (struct ring_slot *)(base + hdr_bytes);
    atomic_store(&hdr->prod, 0);
    atomic_store(&hdr->cons, 0);
    atomic_store(&hdr->consumed, 0);
    atomic_store(&hdr->rented, 0);
    hdr->slots = RING_SLOTS;
    hdr->slot_bytes = (uint32_t)sizeof(struct ring_slot);

    uint64_t handle = 0;
    if (emb_buf_import(fd, EMB_CLASS_SC, map_bytes, &handle) < 0) {
        printf("BUF_RING_IMPORT_FAILED errno=%d\n", errno);
        munmap(base, (size_t)map_bytes);
        close(fd);
        return -1;
    }
    printf("BUF_RING_IMPORT_OK handle=%llu bytes=%llu\n", (unsigned long long)handle,
           (unsigned long long)map_bytes);

    pid_t child = fork();
    if (child < 0) {
        printf("BUF_RING_FORK_FAILED errno=%d\n", errno);
        emb_buf_destroy(handle);
        munmap(base, (size_t)map_bytes);
        close(fd);
        return -1;
    }
    if (child == 0) {
        /* 消费者：先借一条租约（表示"我正在用这块内存"），再逐帧读。 */
        uint64_t lease = 0;
        if (emb_buf_attach(handle, &lease) < 0) {
            printf("BUF_RING_LEASE_ACQUIRED_FAILED errno=%d\n", errno);
            fflush(stdout);
            _exit(1);
        }
        atomic_store(&hdr->rented, 1);
        printf("BUF_RING_LEASE_ACQUIRED role=consumer lease=%llu\n",
               (unsigned long long)lease);

        uint64_t expect = 0;
        uint64_t deadline = now_ns() + 20000000000ull; /* 20 秒兜底 */
        while (expect < RING_FRAMES && now_ns() < deadline) {
            uint64_t prod = atomic_load_explicit(&hdr->prod, memory_order_acquire);
            uint64_t cons = atomic_load_explicit(&hdr->cons, memory_order_relaxed);
            if (cons >= prod) {
                continue;
            }
            struct ring_slot *s = &slots[cons % RING_SLOTS];
            if (s->seq != cons) {
                printf("BUF_RING_SEQ_MISMATCH expected=%llu got=%llu\n",
                       (unsigned long long)cons, (unsigned long long)s->seq);
                fflush(stdout);
                _exit(1);
            }
            if (s->sum != simple_sum(s->payload, s->bytes)) {
                printf("BUF_RING_SUM_MISMATCH seq=%llu\n", (unsigned long long)s->seq);
                fflush(stdout);
                _exit(1);
            }
            atomic_store(&hdr->cons, cons + 1ull);
            expect++;
            atomic_store_explicit(&hdr->consumed, expect, memory_order_release);
        }
        printf("BUF_RING_CONSUMED n=%llu\n", (unsigned long long)expect);
        if (expect != RING_FRAMES) {
            fflush(stdout);
            _exit(1);
        }
        if (emb_buf_detach(lease) < 0) {
            printf("BUF_RING_LEASE_RELEASE_FAILED errno=%d\n", errno);
            fflush(stdout);
            _exit(1);
        }
        printf("BUF_RING_LEASE_RELEASED role=consumer\n");
        fflush(stdout);
        _exit(0);
    }

    /* 生产者：先发一半，等消费者真的消费到一半，再销毁对象，然后继续发剩下的一半。
     * 这模拟"销毁发生在消费者正在读的时候"。 */
    const uint64_t half = RING_FRAMES / 2;
    uint64_t produced = 0;
    while (produced < RING_FRAMES) {
        if (produced == half) {
            uint64_t deadline = now_ns() + 20000000000ull;
            while (atomic_load(&hdr->consumed) < half && now_ns() < deadline) {
                usleep(1000);
            }
            uint64_t consumed = atomic_load(&hdr->consumed);
            if (consumed < half) {
                printf("BUF_RING_MIDWAY_WAIT_TIMEOUT consumed=%llu\n",
                       (unsigned long long)consumed);
                break;
            }
            if (emb_buf_destroy(handle) < 0) {
                printf("BUF_RING_DESTROY_FAILED errno=%d\n", errno);
                break;
            }
            uint64_t closing = 0;
            (void)counter_value("buffer_closing_bytes", &closing);
            printf("BUF_RING_DESTROY_MIDSTREAM closing=%llu consumed=%llu\n",
                   (unsigned long long)closing, (unsigned long long)consumed);
        }
        uint64_t prod = atomic_load_explicit(&hdr->prod, memory_order_relaxed);
        uint64_t cons = atomic_load_explicit(&hdr->cons, memory_order_acquire);
        if (prod - cons >= RING_SLOTS) {
            continue; /* 环满，等待 */
        }
        struct ring_slot *s = &slots[prod % RING_SLOTS];
        s->seq = prod;
        s->bytes = RING_PAYLOAD;
        fill_pattern(s->payload, RING_PAYLOAD, (uint32_t)prod);
        s->sum = simple_sum(s->payload, s->bytes);
        atomic_store_explicit(&hdr->prod, prod + 1ull, memory_order_release);
        produced++;
    }

    int status = 0;
    (void)waitpid(child, &status, 0);
    int child_ok = WIFEXITED(status) && WEXITSTATUS(status) == 0;
    printf("BUF_RING_CHILD rc=%d produced=%llu consumed=%llu\n", child_ok ? 0 : 1,
           (unsigned long long)produced,
           (unsigned long long)atomic_load(&hdr->consumed));

    /* 子进程已退出（它的映射与租约都没了），父进程这里是最后一份映射。 */
    uint64_t closing = 0;
    (void)counter_value("buffer_closing_bytes", &closing);
    uint64_t survived = closing;
    /* 先把共享内存里的进度读出来：munmap 之后这块内存已经不属于本进程，不能再读。 */
    uint64_t final_consumed = atomic_load(&hdr->consumed);
    munmap(base, (size_t)map_bytes);
    close(fd);

    if (wait_counter("buffer_closing_bytes", 0, 400) != 0 ||
        wait_counter("buffer_used_sensor", base_sc, 400) != 0) {
        printf("BUF_RING_RECLAIM_FAILED\n");
        return -1;
    }
    printf("BUF_RING_RECLAIMED closing_before_unmap=%llu used_sensor=%llu\n",
           (unsigned long long)survived, (unsigned long long)base_sc);

    if (!child_ok || produced != RING_FRAMES || final_consumed != RING_FRAMES) {
        return -1;
    }
    printf("BUF_RING_PASSED frames=%llu\n", (unsigned long long)produced);
    return 0;
}

/* ---------- 5) 作业租约：在途作业持引用时不允许回收 ---------- */

/* 场景：一个"推理作业"（子进程）对受管对象持租约；主进程此时销毁对象，
 * 对象必须进入 CLOSING 且页/额度不退还；作业释放租约后，最后一个引用消失，
 * 对象才真正销毁并把额度还回账本。这正是计划 §7.3 第 ⑤⑥ 条要求的
 * "在途引用释放后才销毁"在真实并发下的表现。 */
static int job_lease_case(void) {
    uint64_t base_objects = 0, base_closing = 0, base_sc = 0, base_leases = 0;
    (void)counter_value("buffer_objects", &base_objects);
    (void)counter_value("buffer_closing_bytes", &base_closing);
    (void)counter_value("buffer_used_sensor", &base_sc);
    (void)counter_value("buffer_job_leases", &base_leases);

    const uint64_t bytes = 8192ull;
    int fd = make_sealed_memfd(bytes, F_SEAL_SHRINK | F_SEAL_GROW);
    if (fd < 0) {
        printf("BUF_JOB_LEASE_MEMFD_FAILED errno=%d\n", errno);
        return -1;
    }
    uint64_t handle = 0;
    if (emb_buf_import(fd, EMB_CLASS_SC, bytes, &handle) < 0) {
        printf("BUF_JOB_LEASE_IMPORT_FAILED errno=%d\n", errno);
        close(fd);
        return -1;
    }

    int go[2] = {-1, -1};
    int ack[2] = {-1, -1};
    pid_t pid = -1;
    if (pipe(go) != 0 || pipe(ack) != 0) {
        printf("BUF_JOB_LEASE_PIPE_FAILED errno=%d\n", errno);
        goto fail;
    }
    pid = fork();
    if (pid < 0) {
        printf("BUF_JOB_LEASE_FORK_FAILED errno=%d\n", errno);
        goto fail;
    }
    if (pid == 0) {
        close(go[1]);
        close(ack[0]);
        uint64_t lease = 0;
        int rc = 3;
        if (emb_buf_attach(handle, &lease) == 0) {
            char ready = 'A';
            char resume = 0;
            ssize_t w = write(ack[1], &ready, 1);
            ssize_t r = (w == 1) ? read(go[0], &resume, 1) : -1;
            if (r == 1 && emb_buf_detach(lease) == 0)
                rc = 0;
        }
        printf("BUF_JOB_LEASE_CHILD detach_rc=%d\n", rc);
        fflush(stdout);
        _exit(rc);
    }
    close(go[0]);
    close(ack[1]);
    go[0] = -1;
    ack[1] = -1;

    char token = 0;
    if (read(ack[0], &token, 1) != 1 || token != 'A') {
        printf("BUF_JOB_LEASE_ATTACH_FAILED errno=%d\n", errno);
        goto fail;
    }
    if (wait_counter("buffer_job_leases", base_leases + 1, 200) != 0) {
        printf("BUF_JOB_LEASE_NOT_TRACKED base=%llu\n", (unsigned long long)base_leases);
        goto fail;
    }
    printf("BUF_JOB_LEASE_ACQUIRED leases=%llu\n", (unsigned long long)(base_leases + 1));

    /* 在途作业持引用时销毁：对象必须进 CLOSING，额度不能退还。 */
    if (emb_buf_destroy(handle) < 0) {
        printf("BUF_JOB_LEASE_DESTROY_FAILED errno=%d\n", errno);
        goto fail;
    }
    uint64_t closing = 0;
    uint64_t used = 0;
    if (counter_value("buffer_closing_bytes", &closing) != 0 ||
        counter_value("buffer_used_sensor", &used) != 0) {
        printf("BUF_JOB_LEASE_COUNTER_FAILED\n");
        goto fail;
    }
    printf("BUF_JOB_LEASE_HELD closing=%llu used_sensor=%llu\n", (unsigned long long)closing,
           (unsigned long long)used);
    if (closing < bytes || used != base_sc + bytes) {
        printf("BUF_JOB_LEASE_EARLY_RELEASE closing=%llu used=%llu want_used=%llu\n",
               (unsigned long long)closing, (unsigned long long)used,
               (unsigned long long)(base_sc + bytes));
        goto fail;
    }

    /* 作业结束：释放租约 → 最后一个引用消失 → 真正销毁并退还额度。 */
    char resume = 'R';
    if (write(go[1], &resume, 1) != 1) {
        printf("BUF_JOB_LEASE_RESUME_FAILED errno=%d\n", errno);
        goto fail;
    }
    close(go[1]);
    go[1] = -1;
    int status = 0;
    if (waitpid(pid, &status, 0) != pid) {
        printf("BUF_JOB_LEASE_WAIT_FAILED errno=%d\n", errno);
        pid = -1;
        goto fail;
    }
    pid = -1;
    int child_rc = WIFEXITED(status) ? WEXITSTATUS(status) : -1;
    printf("BUF_JOB_LEASE_CHILD_EXIT rc=%d\n", child_rc);
    if (child_rc != 0) {
        goto fail;
    }

    if (wait_counter("buffer_closing_bytes", base_closing, 400) != 0 ||
        wait_counter("buffer_used_sensor", base_sc, 400) != 0 ||
        wait_counter("buffer_job_leases", base_leases, 400) != 0 ||
        wait_counter("buffer_objects", base_objects, 400) != 0) {
        printf("BUF_JOB_LEASE_LEAK\n");
        goto fail;
    }
    printf("BUF_JOB_LEASE_RECLAIMED objects=%llu used_sensor=%llu leases=%llu\n",
           (unsigned long long)base_objects, (unsigned long long)base_sc,
           (unsigned long long)base_leases);
    close(fd);
    printf("BUF_JOB_LEASE_PASSED\n");
    return 0;

fail:
    if (pid > 0) {
        kill(pid, SIGKILL);
        waitpid(pid, NULL, 0);
    }
    if (go[0] >= 0)
        close(go[0]);
    if (go[1] >= 0)
        close(go[1]);
    if (ack[0] >= 0)
        close(ack[0]);
    if (ack[1] >= 0)
        close(ack[1]);
    close(fd);
    return -1;
}

/* ---------- 7) owner 级配额（项 8） ---------- */

/* 单个 owner（一个受管线程）的额度是 2 MiB，比传感器类别上限 4 MiB 更紧。
 * 依次申请 2 MiB（成功）与再 2 MiB（被拒），确认拒绝原因是 owner 额度而不是
 * 类别额度：真实原因体现在 buffer_reject_owner 计数加一，而 used_sensor 只涨
 * 了第一个 2 MiB。 */
#define BUF_OWNER_CHUNK (2ull * 1024ull * 1024ull)

static int owner_case(void) {
    uint64_t base_objects = 0, base_sc = 0, base_owner_rejects = 0;
    (void)counter_value("buffer_objects", &base_objects);
    (void)counter_value("buffer_used_sensor", &base_sc);
    (void)counter_value("buffer_reject_owner", &base_owner_rejects);

    int fd1 = make_sealed_memfd(BUF_OWNER_CHUNK, F_SEAL_SHRINK | F_SEAL_GROW);
    int fd2 = make_sealed_memfd(BUF_OWNER_CHUNK, F_SEAL_SHRINK | F_SEAL_GROW);
    if (fd1 < 0 || fd2 < 0) {
        printf("BUF_OWNER_MEMFD_FAILED errno=%d\n", errno);
        if (fd1 >= 0)
            close(fd1);
        if (fd2 >= 0)
            close(fd2);
        return -1;
    }

    uint64_t h1 = 0;
    if (emb_buf_import(fd1, EMB_CLASS_SC, BUF_OWNER_CHUNK, &h1) < 0) {
        printf("BUF_OWNER_FIRST_FAILED errno=%d\n", errno);
        close(fd1);
        close(fd2);
        return -1;
    }
    printf("BUF_OWNER_FIRST_OK handle=%llu used_sensor=%llu\n", (unsigned long long)h1,
           (unsigned long long)(base_sc + BUF_OWNER_CHUNK));

    uint64_t h2 = 0;
    if (emb_buf_import(fd2, EMB_CLASS_SC, BUF_OWNER_CHUNK, &h2) == 0) {
        printf("BUF_OWNER_SECOND_ACCEPTED handle=%llu\n", (unsigned long long)h2);
        emb_buf_destroy(h2);
        emb_buf_destroy(h1);
        close(fd1);
        close(fd2);
        return -1;
    }
    int second_errno = errno;
    printf("BUF_OWNER_SECOND_REJECTED errno=%s(%d)\n", emb_errno_name(second_errno), second_errno);
    if (second_errno != EDQUOT) {
        printf("BUF_OWNER_SECOND_WRONG_ERRNO errno=%d want=%d\n", second_errno, EDQUOT);
        emb_buf_destroy(h1);
        close(fd1);
        close(fd2);
        return -1;
    }

    uint64_t rejects_after = 0;
    if (counter_value("buffer_reject_owner", &rejects_after) != 0) {
        printf("BUF_OWNER_COUNTER_FAILED\n");
        emb_buf_destroy(h1);
        close(fd1);
        close(fd2);
        return -1;
    }
    printf("BUF_OWNER_REJECT_COUNTER before=%llu after=%llu\n",
           (unsigned long long)base_owner_rejects, (unsigned long long)rejects_after);
    if (rejects_after != base_owner_rejects + 1) {
        printf("BUF_OWNER_COUNTER_MISMATCH\n");
        emb_buf_destroy(h1);
        close(fd1);
        close(fd2);
        return -1;
    }

    if (emb_buf_destroy(h1) < 0) {
        printf("BUF_OWNER_DESTROY_FAILED errno=%d\n", errno);
        close(fd1);
        close(fd2);
        return -1;
    }
    close(fd1);
    close(fd2);
    if (wait_counter("buffer_used_sensor", base_sc, 400) != 0 ||
        wait_counter("buffer_objects", base_objects, 400) != 0) {
        printf("BUF_OWNER_LEAK\n");
        return -1;
    }
    printf("BUF_OWNER_PASSED chunk=%llu used_sensor=%llu\n",
           (unsigned long long)BUF_OWNER_CHUNK, (unsigned long long)base_sc);
    return 0;
}

/* ---------- 6) 压力循环（浅层 1500 次） ---------- */

#define PRESSURE_CYCLES 1500
#define PRESSURE_DEEP_CYCLES 10000

static int pressure_run(int cycles, const char *tag) {
    uint64_t base_objects = 0, base_closing = 0, base_be = 0;
    (void)counter_value("buffer_objects", &base_objects);
    (void)counter_value("buffer_closing_bytes", &base_closing);
    (void)counter_value("buffer_used_background", &base_be);

    const uint64_t size = BUF_PAGE;
    uint64_t start = now_ns();
    for (int i = 0; i < cycles; i++) {
        uint64_t h = 0;
        if (emb_buf_create(EMB_CLASS_BE, size, &h) < 0) {
            printf("BUF_PRESSURE_CREATE_FAILED cycle=%d errno=%d\n", i, errno);
            return -1;
        }
        unsigned char *p = mmap(NULL, (size_t)size, PROT_READ | PROT_WRITE, MAP_SHARED,
                                emb_fd(), (off_t)(h << 12));
        if (p == MAP_FAILED) {
            printf("BUF_PRESSURE_MMAP_FAILED cycle=%d errno=%d\n", i, errno);
            emb_buf_destroy(h);
            return -1;
        }
        p[0] = (unsigned char)i;
        if (emb_buf_destroy(h) < 0) {
            printf("BUF_PRESSURE_DESTROY_FAILED cycle=%d errno=%d\n", i, errno);
            munmap(p, (size_t)size);
            return -1;
        }
        if (munmap(p, (size_t)size) != 0) {
            printf("BUF_PRESSURE_UNMAP_FAILED cycle=%d errno=%d\n", i, errno);
            return -1;
        }
    }
    uint64_t elapsed_ms = (now_ns() - start) / 1000000ull;

    if (wait_counter("buffer_objects", base_objects, 400) != 0 ||
        wait_counter("buffer_closing_bytes", base_closing, 400) != 0 ||
        wait_counter("buffer_used_background", base_be, 400) != 0) {
        printf("BUF_PRESSURE_LEAK\n");
        return -1;
    }
    printf("BUF_PRESSURE_OK tag=%s cycles=%d elapsed_ms=%llu objects=%llu used_be=%llu\n",
           tag, cycles, (unsigned long long)elapsed_ms,
           (unsigned long long)base_objects, (unsigned long long)base_be);
    return 0;
}

static int pressure_case(void) { return pressure_run(PRESSURE_CYCLES, "shallow"); }

/* ---------- 6) 一万次资源循环（计划 §6.1 第 ⑦ 条） ---------- */

static int pressure_deep_case(void) {
    return pressure_run(PRESSURE_DEEP_CYCLES, "deep");
}

/* ---------- 7) exec 继承 与 mremap 收缩 ---------- */

/* exec 探针：被 exec 出来的新镜像里还能不能查到同一个受管对象。
 * 两种结果都是合法语义：句柄是内核标识而不是地址，所以“仍然有效”说得通；
 * 而原进程地址空间整体被替换、登记时记下的 owner 线程已不存在，所以“失效”
 *（ENOENT）也说得通。这里只如实记录，不预设哪一种才对。 */
static int exec_probe(const char *arg) {
    uint64_t handle = strtoull(arg, NULL, 10);
    if (emb_open() < 0) {
        printf("BUF_EXEC_PROBE_OPEN_FAILED errno=%d\n", errno);
        return 3;
    }
    struct emb_buf_status st;
    int rc = emb_buf_query(handle, &st);
    int qerr = errno;
    printf("BUF_EXEC_PROBE handle=%llu query_rc=%d errno=%d valid=%d\n",
           (unsigned long long)handle, rc, rc < 0 ? qerr : 0, rc == 0 ? 1 : 0);
    fflush(stdout);
    return rc == 0 ? 0 : 2;
}

static int exec_case(void) {
    uint64_t base_objects = 0, base_sc = 0;
    (void)counter_value("buffer_objects", &base_objects);
    (void)counter_value("buffer_used_sensor", &base_sc);

    const uint64_t bytes = BUF_PAGE;
    int fd = make_sealed_memfd(bytes, F_SEAL_SHRINK | F_SEAL_GROW);
    if (fd < 0) {
        printf("BUF_EXEC_MEMFD_FAILED errno=%d\n", errno);
        return -1;
    }
    uint64_t handle = 0;
    if (emb_buf_import(fd, EMB_CLASS_SC, bytes, &handle) < 0) {
        printf("BUF_EXEC_IMPORT_FAILED errno=%d\n", errno);
        close(fd);
        return -1;
    }

    char self[128] = {0};
    ssize_t n = readlink("/proc/self/exe", self, sizeof self - 1);
    if (n <= 0)
        snprintf(self, sizeof self, "%s", "/usr/bin/starry-test-suit/test-embodied-buffer");
    char htext[32];
    snprintf(htext, sizeof htext, "%llu", (unsigned long long)handle);

    pid_t pid = fork();
    if (pid < 0) {
        printf("BUF_EXEC_FORK_FAILED errno=%d\n", errno);
        close(fd);
        return -1;
    }
    if (pid == 0) {
        execl(self, "test-embodied-buffer", "--exec-probe", htext, (char *)NULL);
        printf("BUF_EXEC_EXEC_FAILED path=%s errno=%d\n", self, errno);
        fflush(stdout);
        _exit(4);
    }
    int status = 0;
    if (waitpid(pid, &status, 0) != pid) {
        printf("BUF_EXEC_WAIT_FAILED errno=%d\n", errno);
        close(fd);
        return -1;
    }
    int child_rc = WIFEXITED(status) ? WEXITSTATUS(status) : -1;
    printf("BUF_EXEC_OBSERVED child_rc=%d handle=%llu (0=仍有效 2=已失效)\n",
           child_rc, (unsigned long long)handle);

    if (emb_buf_destroy(handle) < 0) {
        printf("BUF_EXEC_DESTROY_FAILED errno=%d\n", errno);
        close(fd);
        return -1;
    }
    close(fd);
    if (wait_counter("buffer_objects", base_objects, 400) != 0 ||
        wait_counter("buffer_used_sensor", base_sc, 400) != 0) {
        printf("BUF_EXEC_LEAK\n");
        return -1;
    }
    if (child_rc != 0 && child_rc != 2) {
        printf("BUF_EXEC_UNEXPECTED child_rc=%d\n", child_rc);
        return -1;
    }
    printf("BUF_EXEC_PASSED child_rc=%d valid_after_exec=%d\n", child_rc,
           child_rc == 0 ? 1 : 0);
    return 0;
}

static int mremap_case(void) {
    uint64_t base_objects = 0, base_closing = 0, base_sc = 0;
    (void)counter_value("buffer_objects", &base_objects);
    (void)counter_value("buffer_closing_bytes", &base_closing);
    (void)counter_value("buffer_used_sensor", &base_sc);

    const uint64_t bytes = 2 * BUF_PAGE;
    uint64_t handle = 0;
    if (emb_buf_create(EMB_CLASS_SC, bytes, &handle) < 0) {
        printf("BUF_MREMAP_CREATE_FAILED errno=%d\n", errno);
        return -1;
    }
    unsigned char *p = mmap(NULL, (size_t)bytes, PROT_READ | PROT_WRITE, MAP_SHARED,
                            emb_fd(), (off_t)(handle << 12));
    if (p == MAP_FAILED) {
        printf("BUF_MREMAP_MMAP_FAILED errno=%d\n", errno);
        emb_buf_destroy(handle);
        return -1;
    }
    fill_pattern(p, (size_t)bytes, 7u);
    if (emb_buf_destroy(handle) < 0) {
        printf("BUF_MREMAP_DESTROY_FAILED errno=%d\n", errno);
        munmap(p, (size_t)bytes);
        return -1;
    }

    /* mremap 收缩：内核可能支持也可能不支持，两种都记录；但无论哪种，
     * 账本都不允许泄漏（不支持时保持原映射，支持时后续 munmap 才回收）。 */
    void *shrunk = mremap(p, (size_t)bytes, (size_t)BUF_PAGE, 0);
    int merr = errno;
    const unsigned char *page0 = (shrunk != MAP_FAILED) ? (const unsigned char *)shrunk : p;
    printf("BUF_MREMAP_OBSERVED supported=%d errno=%d\n", shrunk != MAP_FAILED ? 1 : 0,
           shrunk != MAP_FAILED ? 0 : merr);
    if (check_pattern(page0, (size_t)BUF_PAGE, 7u) != 0) {
        printf("BUF_MREMAP_PATTERN_BROKEN\n");
        return -1;
    }
    printf("BUF_MREMAP_SURVIVING_PAGE_OK bytes=%llu\n", (unsigned long long)BUF_PAGE);

    munmap(shrunk != MAP_FAILED ? shrunk : p, (size_t)BUF_PAGE);
    if (shrunk != MAP_FAILED)
        munmap((unsigned char *)shrunk + BUF_PAGE, (size_t)(bytes - BUF_PAGE));
    if (wait_counter("buffer_closing_bytes", base_closing, 400) != 0 ||
        wait_counter("buffer_used_sensor", base_sc, 400) != 0 ||
        wait_counter("buffer_objects", base_objects, 400) != 0) {
        printf("BUF_MREMAP_LEAK\n");
        return -1;
    }
    printf("BUF_MREMAP_PASSED objects=%llu used_sensor=%llu\n",
           (unsigned long long)base_objects, (unsigned long long)base_sc);
    return 0;
}

/* ================= P3 新增：12/6 跨进程与映射失败 ================= */

/* 跨进程：父进程导入 → 子进程 attach 一条租约并映射同一 memfd → 父进程
 * BUF_DESTROY（台账摘除，但租约还在 → 进入 CLOSING 并继续计账）→ 子进程的
 * 映射仍能读到原数据（导入对象的数据面在 memfd 里，内核不搬页）→ 子进程
 * detach 后额度才真正回账；子进程再去 attach 一个已销毁的句柄必须 ENOENT。 */
static int crossproc_case(void) {
    uint64_t base_objects = 0, base_closing = 0, base_used = 0;
    uint64_t size = 8192, handle = 0;
    int p2c[2], c2p[2];
    unsigned char *pm = NULL;
    pid_t pid;

    if (pipe(p2c) != 0 || pipe(c2p) != 0) {
        printf("BUF_XPROC_PIPE_FAILED errno=%d\n", errno);
        return 1;
    }
    if (counter_value("buffer_objects", &base_objects) != 0 ||
        counter_value("buffer_closing_bytes", &base_closing) != 0 ||
        counter_value("buffer_used_sensor", &base_used) != 0) {
        printf("BUF_XPROC_COUNTER_FAILED\n");
        return 1;
    }
    int fd = make_sealed_memfd(size, F_SEAL_SHRINK | F_SEAL_GROW);
    if (fd < 0) {
        printf("BUF_XPROC_MEMFD_FAILED errno=%d\n", errno);
        return 1;
    }
    pm = mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    if (pm == MAP_FAILED) {
        printf("BUF_XPROC_PARENT_MAP_FAILED errno=%d\n", errno);
        close(fd);
        return 1;
    }
    fill_pattern(pm, size, 0x5A5Au);
    if (emb_buf_import(fd, EMB_CLASS_SC, size, &handle) != 0) {
        printf("BUF_XPROC_IMPORT_FAILED errno=%s(%d)\n", emb_errno_name(errno), errno);
        munmap(pm, size);
        close(fd);
        return 1;
    }
    printf("BUF_XPROC_IMPORT_OK handle=%llu used=%llu\n", (unsigned long long)handle,
           (unsigned long long)base_used);

    pid = fork();
    if (pid < 0) {
        printf("BUF_XPROC_FORK_FAILED errno=%d\n", errno);
        return 1;
    }
    if (pid == 0) {
        unsigned char *cm;
        uint64_t child_lease = 0;
        unsigned char token;

        close(p2c[1]);
        close(c2p[0]);
        cm = mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
        if (cm == MAP_FAILED) {
            printf("BUF_XPROC_CHILD_MAP_FAILED errno=%d\n", errno);
            _exit(20);
        }
        if (check_pattern(cm, size, 0x5A5Au) != 0) {
            printf("BUF_XPROC_CHILD_PATTERN_FAILED\n");
            _exit(21);
        }
        if (emb_buf_attach(handle, &child_lease) != 0) {
            printf("BUF_XPROC_CHILD_ATTACH_FAILED errno=%s(%d)\n", emb_errno_name(errno), errno);
            _exit(22);
        }
        printf("BUF_XPROC_CHILD_ATTACHED lease=%llu\n", (unsigned long long)child_lease);
        fflush(stdout);
        if (write(c2p[1], "R", 1) != 1) {
            _exit(23);
        }
        if (read(p2c[0], &token, 1) != 1) {
            _exit(24);
        }
        /* 父进程此时已 BUF_DESTROY：数据面仍在 memfd 里，子进程映射不受影响。 */
        if (check_pattern(cm, size, 0x5A5Au) != 0) {
            printf("BUF_XPROC_CHILD_SURVIVES_FAILED\n");
            _exit(25);
        }
        printf("BUF_XPROC_CHILD_SURVIVES_DESTROY bytes=%llu\n", (unsigned long long)size);
        if (emb_buf_attach(handle, &child_lease) == 0) {
            printf("BUF_XPROC_CHILD_STALE_ATTACH_ACCEPTED\n");
            _exit(26);
        }
        printf("BUF_XPROC_CHILD_STALE_ATTACH errno=%s(%d)\n", emb_errno_name(errno), errno);
        if (emb_buf_detach(child_lease) != 0) {
            printf("BUF_XPROC_CHILD_DETACH_FAILED errno=%s(%d)\n", emb_errno_name(errno), errno);
            _exit(27);
        }
        printf("BUF_XPROC_CHILD_DETACHED\n");
        fflush(stdout);
        _exit(0);
    }

    close(p2c[0]);
    close(c2p[1]);
    {
        unsigned char token;
        if (read(c2p[0], &token, 1) != 1) {
            printf("BUF_XPROC_SYNC_FAILED errno=%d\n", errno);
            kill(pid, SIGKILL);
            waitpid(pid, NULL, 0);
            return 1;
        }
        printf("BUF_XPROC_CHILD_READY\n");
    }

    if (emb_buf_destroy(handle) != 0) {
        printf("BUF_XPROC_DESTROY_FAILED errno=%s(%d)\n", emb_errno_name(errno), errno);
        kill(pid, SIGKILL);
        waitpid(pid, NULL, 0);
        return 1;
    }
    uint64_t closing = 0;
    if (wait_counter("buffer_closing_bytes", base_closing + size, 200) != 0) {
        (void)counter_value("buffer_closing_bytes", &closing);
        printf("BUF_XPROC_CLOSING_MISSING closing=%llu want=%llu\n",
               (unsigned long long)closing, (unsigned long long)(base_closing + size));
        kill(pid, SIGKILL);
        waitpid(pid, NULL, 0);
        return 1;
    }
    printf("BUF_XPROC_CLOSING_ACCOUNTED closing=%llu\n",
           (unsigned long long)(base_closing + size));
    if (check_pattern(pm, size, 0x5A5Au) != 0) {
        printf("BUF_XPROC_PARENT_MAP_FAILED\n");
        kill(pid, SIGKILL);
        waitpid(pid, NULL, 0);
        return 1;
    }
    printf("BUF_XPROC_PARENT_MAP_OK bytes=%llu\n", (unsigned long long)size);

    if (write(p2c[1], "G", 1) != 1) {
        printf("BUF_XPROC_RELEASE_FAILED errno=%d\n", errno);
        kill(pid, SIGKILL);
        waitpid(pid, NULL, 0);
        return 1;
    }
    int status = 0;
    if (waitpid(pid, &status, 0) < 0 || !WIFEXITED(status) || WEXITSTATUS(status) != 0) {
        printf("BUF_XPROC_CHILD_EXIT status=0x%x\n", status);
        return 1;
    }
    printf("BUF_XPROC_CHILD_EXIT rc=0\n");
    if (wait_counter("buffer_closing_bytes", base_closing, 200) != 0 ||
        wait_counter("buffer_objects", base_objects, 200) != 0 ||
        wait_counter("buffer_used_sensor", base_used, 200) != 0) {
        printf("BUF_XPROC_RECLAIM_FAILED\n");
        return 1;
    }
    printf("BUF_XPROC_PASSED objects=%llu used_sensor=%llu\n",
           (unsigned long long)base_objects, (unsigned long long)base_used);
    munmap(pm, size);
    close(fd);
    close(p2c[1]);
    close(c2p[0]);
    return 0;
}

/* 12/6：映射失败路径（长度 0、伪造句柄、导入对象不可经设备映射）。 */
static int mapfail_case(void) {
    uint64_t base_objects = 0, handle = 0, imported = 0;
    void *p;

    if (counter_value("buffer_objects", &base_objects) != 0) {
        printf("BUF_MAPFAIL_COUNTER_FAILED\n");
        return 1;
    }
    if (emb_buf_create(EMB_CLASS_HC, 4096, &handle) != 0) {
        printf("BUF_MAPFAIL_CREATE_FAILED errno=%s(%d)\n", emb_errno_name(errno), errno);
        return 1;
    }
    /* 长度 0 在任何层都应该被拒（EINVAL）。 */
    p = mmap(NULL, 0, PROT_READ | PROT_WRITE, MAP_SHARED, emb_fd(), (off_t)(handle << 12));
    if (p != MAP_FAILED) {
        printf("BUF_MAPFAIL_ZERO_LEN_ACCEPTED\n");
        munmap(p, 4096);
        return 1;
    }
    printf("BUF_MAPFAIL_ZERO_LEN errno=%s(%d)\n", emb_errno_name(errno), errno);
    if (errno != EINVAL) {
        return 1;
    }
    /* 伪造句柄：设备层查不到对象 → DeviceMmap::None → 落到 file_mmap，devfs 节点
     * 没有 file_mmap 实现，返回 ENODEV。 */
    p = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_SHARED, emb_fd(), (off_t)(0x00FFFFFFull << 12));
    if (p != MAP_FAILED) {
        printf("BUF_MAPFAIL_BAD_HANDLE_ACCEPTED\n");
        munmap(p, 4096);
        return 1;
    }
    printf("BUF_MAPFAIL_BAD_HANDLE errno=%s(%d)\n", emb_errno_name(errno), errno);
    if (errno != ENODEV) {
        return 1;
    }
    /* 导入对象没有内核页，不允许经设备映射（数据面用它自己的 memfd）。 */
    int fd = make_sealed_memfd(4096, F_SEAL_SHRINK | F_SEAL_GROW);
    if (fd < 0 || emb_buf_import(fd, EMB_CLASS_SC, 4096, &imported) != 0) {
        printf("BUF_MAPFAIL_IMPORT_FAILED errno=%s(%d)\n", emb_errno_name(errno), errno);
        return 1;
    }
    p = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_SHARED, emb_fd(), (off_t)(imported << 12));
    if (p != MAP_FAILED) {
        printf("BUF_MAPFAIL_IMPORTED_ACCEPTED\n");
        munmap(p, 4096);
        return 1;
    }
    printf("BUF_MAPFAIL_IMPORTED errno=%s(%d)\n", emb_errno_name(errno), errno);
    if (errno != ENODEV) {
        return 1;
    }
    if (emb_buf_destroy(imported) != 0 || emb_buf_destroy(handle) != 0) {
        printf("BUF_MAPFAIL_DESTROY_FAILED errno=%s(%d)\n", emb_errno_name(errno), errno);
        return 1;
    }
    close(fd);
    if (wait_counter("buffer_objects", base_objects, 200) != 0) {
        printf("BUF_MAPFAIL_LEDGER_FAILED\n");
        return 1;
    }
    printf("BUF_MAPFAIL_PASSED objects=%llu\n", (unsigned long long)base_objects);
    return 0;
}

/* ================= P3 新增：12/11 并发与竞态 ================= */

static void spin_ms(unsigned ms) {
    uint64_t until = now_ns() + (uint64_t)ms * 1000000ull;
    while (now_ns() < until) {
    }
}

/* 同一句柄被父子进程同时销毁：只能有一个成功，另一个必须是 ENOENT；
 * 账本不得因此多退或少退。 */
static int race_case(void) {
    uint64_t base_objects = 0;
    uint64_t handle = 0;
    int p2c[2], c2p[2];
    pid_t pid;

    if (counter_value("buffer_objects", &base_objects) != 0) {
        printf("BUF_RACE_DESTROY_COUNTER_FAILED\n");
        return 1;
    }
    if (emb_buf_create(EMB_CLASS_SC, 8192, &handle) != 0) {
        printf("BUF_RACE_DESTROY_CREATE_FAILED errno=%s(%d)\n", emb_errno_name(errno), errno);
        return 1;
    }
    if (pipe(p2c) != 0 || pipe(c2p) != 0) {
        printf("BUF_RACE_DESTROY_PIPE_FAILED errno=%d\n", errno);
        return 1;
    }
    pid = fork();
    if (pid < 0) {
        printf("BUF_RACE_DESTROY_FORK_FAILED errno=%d\n", errno);
        return 1;
    }
    if (pid == 0) {
        unsigned char token;
        struct {
            int rc;
            int err;
        } result;

        close(p2c[1]);
        close(c2p[0]);
        if (read(p2c[0], &token, 1) != 1) {
            _exit(30);
        }
        result.rc = emb_buf_destroy(handle);
        result.err = errno;
        if (write(c2p[1], &result, sizeof(result)) != (ssize_t)sizeof(result)) {
            _exit(31);
        }
        _exit(0);
    }
    close(p2c[0]);
    close(c2p[1]);
    {
        struct {
            int rc;
            int err;
        } mine, theirs;

        if (write(p2c[1], "G", 1) != 1) {
            printf("BUF_RACE_DESTROY_SYNC_FAILED errno=%d\n", errno);
            kill(pid, SIGKILL);
            waitpid(pid, NULL, 0);
            return 1;
        }
        mine.rc = emb_buf_destroy(handle);
        mine.err = errno;
        if (read(c2p[0], &theirs, sizeof(theirs)) != (ssize_t)sizeof(theirs)) {
            printf("BUF_RACE_DESTROY_READ_FAILED errno=%d\n", errno);
            kill(pid, SIGKILL);
            waitpid(pid, NULL, 0);
            return 1;
        }
        int successes = (mine.rc == 0 ? 1 : 0) + (theirs.rc == 0 ? 1 : 0);
        int enoent = (mine.rc != 0 && mine.err == ENOENT ? 1 : 0) +
                     (theirs.rc != 0 && theirs.err == ENOENT ? 1 : 0);
        if (successes != 1 || enoent != 1) {
            printf("BUF_RACE_DESTROY_BOTH successes=%d enoent=%d mine=%d/%d theirs=%d/%d\n",
                   successes, enoent, mine.rc, mine.err, theirs.rc, theirs.err);
            kill(pid, SIGKILL);
            waitpid(pid, NULL, 0);
            return 1;
        }
        printf("BUF_RACE_DESTROY exactly_once=1 enoent=1\n");
    }
    int status = 0;
    if (waitpid(pid, &status, 0) < 0 || !WIFEXITED(status) || WEXITSTATUS(status) != 0) {
        printf("BUF_RACE_DESTROY_CHILD status=0x%x\n", status);
        return 1;
    }
    if (wait_counter("buffer_objects", base_objects, 200) != 0) {
        printf("BUF_RACE_DESTROY_LEDGER_FAILED\n");
        return 1;
    }
    printf("BUF_RACE_DESTROY_PASSED objects=%llu\n", (unsigned long long)base_objects);
    close(p2c[1]);
    close(c2p[0]);

    /* 并发创建/销毁：4 个子进程各做 50 轮，账本必须回到起点。 */
    {
        int i;

        for (i = 0; i < 4; i++) {
            pid = fork();
            if (pid < 0) {
                printf("BUF_RACE_STORM_FORK_FAILED errno=%d\n", errno);
                return 1;
            }
            if (pid == 0) {
                int round;

                for (round = 0; round < 50; round++) {
                    uint64_t h = 0;

                    if (emb_buf_create(EMB_CLASS_BE, 4096, &h) != 0) {
                        printf("BUF_RACE_STORM_CREATE_FAILED round=%d errno=%s(%d)\n", round,
                               emb_errno_name(errno), errno);
                        _exit(32);
                    }
                    if (emb_buf_destroy(h) != 0) {
                        printf("BUF_RACE_STORM_DESTROY_FAILED round=%d errno=%s(%d)\n", round,
                               emb_errno_name(errno), errno);
                        _exit(33);
                    }
                }
                _exit(0);
            }
        }
        for (i = 0; i < 4; i++) {
            if (waitpid(-1, &status, 0) < 0 || !WIFEXITED(status) || WEXITSTATUS(status) != 0) {
                printf("BUF_RACE_STORM_CHILD status=0x%x\n", status);
                return 1;
            }
        }
    }
    if (wait_counter("buffer_objects", base_objects, 200) != 0 ||
        wait_counter("buffer_used_background", 0, 200) != 0) {
        printf("BUF_RACE_STORM_LEDGER_FAILED\n");
        return 1;
    }
    printf("BUF_RACE_STORM_PASSED rounds=50 procs=4 objects=%llu\n",
           (unsigned long long)base_objects);
    return 0;
}

/* ================= P3 新增：12/11 C-M 消融 ================= */

/* 把 HC 线程压成过载（墙钟与 CPU 双双超预算），进入 HI 后：
 *   1) BE 类新分配应被拒 EDQUOT；
 *   2) 打开 ABLATION_BUFFER_POLICY 后同一请求应被接受（旁路的是"策略"，不是配额）；
 *   3) 关掉消融位后立刻恢复拒绝。 */
static int ablation_case(void) {
    uint32_t mode = 0;
    uint64_t handle = 0;
    int i;

    if (emb_register(EMB_CLASS_HC, 1000000ull, 1000000ull, 2000000ull, 2000000ull) != 0) {
        printf("CM_ABLATION_REGISTER_FAILED errno=%s(%d)\n", emb_errno_name(errno), errno);
        return 1;
    }
    for (i = 0; i < 4; i++) {
        if (emb_job_begin() != 0) {
            printf("CM_ABLATION_JOB_BEGIN_FAILED errno=%s(%d)\n", emb_errno_name(errno), errno);
            (void)emb_unregister();
            return 1;
        }
        spin_ms(4);
        if (emb_job_end() != 0) {
            printf("CM_ABLATION_JOB_END_FAILED errno=%s(%d)\n", emb_errno_name(errno), errno);
            (void)emb_unregister();
            return 1;
        }
    }
    if (emb_get_mode(&mode) != 0) {
        printf("CM_ABLATION_MODE_FAILED errno=%d\n", errno);
        (void)emb_unregister();
        return 1;
    }
    printf("CM_ABLATION_MODE mode=%u\n", mode);
    if (mode != EMB_MODE_HI) {
        printf("CM_ABLATION_NOT_HI mode=%u\n", mode);
        (void)emb_unregister();
        return 1;
    }

    if (emb_buf_create(EMB_CLASS_BE, 4096, &handle) == 0) {
        printf("CM_ABLATION_BE_ACCEPTED_BEFORE handle=%llu\n", (unsigned long long)handle);
        (void)emb_buf_destroy(handle);
        (void)emb_unregister();
        return 1;
    }
    printf("CM_ABLATION_BE_REJECTED errno=%s(%d)\n", emb_errno_name(errno), errno);
    if (errno != EDQUOT) {
        (void)emb_unregister();
        return 1;
    }

    if (emb_set_ablation(EMB_ABLATION_BUFFER_POLICY) != 0) {
        printf("CM_ABLATION_SET_FAILED errno=%s(%d)\n", emb_errno_name(errno), errno);
        (void)emb_unregister();
        return 1;
    }
    if (emb_buf_create(EMB_CLASS_BE, 4096, &handle) != 0) {
        printf("CM_ABLATION_ABLATED_REJECTED errno=%s(%d)\n", emb_errno_name(errno), errno);
        (void)emb_set_ablation(0);
        (void)emb_unregister();
        return 1;
    }
    printf("CM_ABLATION_ABLATED_ACCEPTED handle=%llu\n", (unsigned long long)handle);
    (void)emb_buf_destroy(handle);

    if (emb_set_ablation(0) != 0) {
        printf("CM_ABLATION_CLEAR_FAILED errno=%s(%d)\n", emb_errno_name(errno), errno);
        (void)emb_unregister();
        return 1;
    }
    if (emb_buf_create(EMB_CLASS_BE, 4096, &handle) == 0) {
        printf("CM_ABLATION_BE_ACCEPTED_AFTER handle=%llu\n", (unsigned long long)handle);
        (void)emb_buf_destroy(handle);
        (void)emb_unregister();
        return 1;
    }
    printf("CM_ABLATION_RESTORED errno=%s(%d)\n", emb_errno_name(errno), errno);
    if (errno != EDQUOT) {
        (void)emb_unregister();
        return 1;
    }
    if (emb_unregister() != 0) {
        printf("CM_ABLATION_UNREGISTER_FAILED errno=%s(%d)\n", emb_errno_name(errno), errno);
        return 1;
    }
    printf("CM_ABLATION_PASSED\n");
    return 0;
}
int main(int argc, char **argv) {
    /* 子进程可能已经退出并关掉了管道的读端，父进程再写就会拿到 SIGPIPE 而直接死掉；
     * 这里忽略该信号，让 write 返回 EPIPE 由我们自己处理。 */
    signal(SIGPIPE, SIG_IGN);
    if (argc >= 3 && strcmp(argv[1], "--exec-probe") == 0)
        return exec_probe(argv[2]);
    printf("BUF_SUITE_BEGIN euid=%u\n", (unsigned)geteuid());
    if (emb_open() < 0) {
        printf("BUF_DEVICE_MISSING path=%s errno=%d\n", BUF_SUITE_FILE, errno);
        return 1;
    }
    uint32_t kernel_version = 0;
    if (emb_negotiate(&kernel_version) < 0) {
        printf("BUF_NEGOTIATE_FAILED errno=%d\n", errno);
        return 1;
    }
    printf("BUF_NEGOTIATE kernel=%u\n", kernel_version);

    int rc = 0;
    if (import_case() != 0) {
        printf("BUF_SECTION_FAILED name=import\n");
        rc = 1;
    }
    if (concurrent_case() != 0) {
        printf("BUF_SECTION_FAILED name=concurrent\n");
        rc = 1;
    }
    if (lifecycle_case() != 0) {
        printf("BUF_SECTION_FAILED name=lifecycle\n");
        rc = 1;
    }
    if (ring_case() != 0) {
        printf("BUF_SECTION_FAILED name=ring\n");
        rc = 1;
    }
    if (job_lease_case() != 0) {
        printf("BUF_SECTION_FAILED name=job_lease\n");
        rc = 1;
    }
    if (pressure_case() != 0) {
        printf("BUF_SECTION_FAILED name=pressure\n");
        rc = 1;
    }
    if (pressure_deep_case() != 0) {
        printf("BUF_SECTION_FAILED name=pressure_deep\n");
        rc = 1;
    }
    if (exec_case() != 0) {
        printf("BUF_SECTION_FAILED name=exec\n");
        rc = 1;
    }
    if (mremap_case() != 0) {
        printf("BUF_SECTION_FAILED name=mremap\n");
        rc = 1;
    }
    if (owner_case() != 0) {
        printf("BUF_SECTION_FAILED name=owner\n");
        rc = 1;
    }
    if (crossproc_case() != 0) {
        printf("BUF_SECTION_FAILED name=crossproc\n");
        rc = 1;
    }
    if (mapfail_case() != 0) {
        printf("BUF_SECTION_FAILED name=mapfail\n");
        rc = 1;
    }
    if (race_case() != 0) {
        printf("BUF_SECTION_FAILED name=race\n");
        rc = 1;
    }
    if (ablation_case() != 0) {
        printf("BUF_SECTION_FAILED name=ablation\n");
        rc = 1;
    }
    if (rc != 0) {
        printf("BUF_SUITE_FAILED\n");
        return 1;
    }
    emb_dump("buffer");
    emb_close();
    printf("BUF_SUITE_PASSED\n");
    return 0;
}
