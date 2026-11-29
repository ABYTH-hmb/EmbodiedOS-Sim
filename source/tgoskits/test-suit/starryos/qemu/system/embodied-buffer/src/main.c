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

/* ---------- 5) 压力循环 ---------- */

#define PRESSURE_CYCLES 1500

static int pressure_case(void) {
    uint64_t base_objects = 0, base_closing = 0, base_be = 0;
    (void)counter_value("buffer_objects", &base_objects);
    (void)counter_value("buffer_closing_bytes", &base_closing);
    (void)counter_value("buffer_used_background", &base_be);

    const uint64_t size = BUF_PAGE;
    uint64_t start = now_ns();
    for (int i = 0; i < PRESSURE_CYCLES; i++) {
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
    printf("BUF_PRESSURE_OK cycles=%d elapsed_ms=%llu objects=%llu used_be=%llu\n",
           PRESSURE_CYCLES, (unsigned long long)elapsed_ms,
           (unsigned long long)base_objects, (unsigned long long)base_be);
    return 0;
}

int main(void) {
    /* 子进程可能已经退出并关掉了管道的读端，父进程再写就会拿到 SIGPIPE 而直接死掉；
     * 这里忽略该信号，让 write 返回 EPIPE 由我们自己处理。 */
    signal(SIGPIPE, SIG_IGN);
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
    if (pressure_case() != 0) {
        printf("BUF_SECTION_FAILED name=pressure\n");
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
