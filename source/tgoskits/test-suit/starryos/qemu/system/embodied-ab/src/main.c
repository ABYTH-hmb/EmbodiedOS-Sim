/*
 * embodied-ab: A/B/C/CS 四组对照的 guest 侧驱动器（lcr）。
 *
 * 每组的差别只有两处——调度基线（--baseline A|B）与受管机制（--managed、--ablate）：
 *   A  = Fair + 管道复制（未受管）
 *   B  = 原生 SCHED_DEADLINE + memfd 共享内存（未受管）
 *   C  = B + REGISTER/JOB_BEGIN/JOB_END 记账与准入（受管）
 *   CS = C + ABLATION_SCHED_LINK（消融：仍切模式，但不产生降级效果）
 *
 * 每个 (组, 轮次) 跑两个负载档位：nominal(1ms/10ms) 与 overload(3ms/10ms, D=T)。
 * 输出用 ===CSV-BEGIN=== / ===CSV-END=== 包裹，宿主脚本按块切分成
 * raw/run-<组>-<轮次>.csv 后交给 tools/analyze/analyze.py。
 *
 * 本文件只负责"起进程、标边界"，不做任何测量；所有时间戳都来自 wl-controller。
 */
#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

#define AB_RUNS 5
#define AB_JOBS 100
#define AB_PERIOD_NS 10000000ULL
#define AB_NOMINAL_WORK_NS 1000000ULL
#define AB_OVERLOAD_WORK_NS 2000000ULL
#define AB_RUNTIME_HI_NS 4000000ULL
#define AB_TIMEOUT_MS 12000
#define AB_MAX_FAILURES 8

struct group {
    const char *name;
    const char *baseline;
    const char *transport;
    int managed;
    int ablate;
    int ablate_buffer;
    int ring;
};

static const struct group GROUPS[] = {
    {"A", "A", "pipe", 0, 0, 0, 0},
    {"B", "B", "shm", 0, 0, 0, 0},
    {"C", "B", "shm", 1, 0, 0, 1},
    {"CS", "B", "shm", 1, 1, 0, 1},
    {"CM", "B", "shm", 1, 0, 1, 1},
};
#define AB_GROUPS ((int)(sizeof(GROUPS) / sizeof(GROUPS[0])))

struct phase {
    const char *name;
    unsigned long long work_ns;
    /* 本档的每周期 CPU 预算。B/C/CS 三组必须用同一个值，否则"受管开销"的
     * 比较会把"预算不同"算进去；该值同时喂给原生 sched_setattr（B）和
     * /dev/embodied 的画像（C/CS，由 wl-controller 按 2*work 推导）。 */
    unsigned long long hi_ns;
};

static const struct phase PHASES[] = {
    {"nominal", AB_NOMINAL_WORK_NS, 2000000ULL},
    {"overload", AB_OVERLOAD_WORK_NS, 4000000ULL},
};
#define AB_PHASES ((int)(sizeof(PHASES) / sizeof(PHASES[0])))

static void push(char **argv, int *argc, const char *value)
{
    argv[(*argc)++] = (char *)value;
}

/* 起一次 wl-runner 并把它的输出夹在标记之间；返回子进程退出码。 */
static int run_once(const struct group *g, const struct phase *p, int run_no)
{
    char jobs[24], period[24], work[24], hi[24], timeout[24];
    snprintf(jobs, sizeof(jobs), "%d", AB_JOBS);
    snprintf(period, sizeof(period), "%llu", AB_PERIOD_NS);
    snprintf(work, sizeof(work), "%llu", p->work_ns);
    snprintf(hi, sizeof(hi), "%llu", p->hi_ns);
    snprintf(timeout, sizeof(timeout), "%d", AB_TIMEOUT_MS);

    char *argv[32];
    int argc = 0;
    push(argv, &argc, "/usr/bin/wl-runner");
    push(argv, &argc, "--sensor");
    push(argv, &argc, "/usr/bin/wl-sensor");
    push(argv, &argc, "--perception");
    push(argv, &argc, "/usr/bin/wl-perception");
    push(argv, &argc, "--controller");
    push(argv, &argc, "/usr/bin/wl-controller");
    push(argv, &argc, "--background");
    push(argv, &argc, "/usr/bin/wl-background");
    push(argv, &argc, "--baseline");
    push(argv, &argc, g->baseline);
    push(argv, &argc, "--transport");
    push(argv, &argc, g->transport);
    push(argv, &argc, "--cpu");
    push(argv, &argc, "0");
    push(argv, &argc, "--runtime-hi-ns");
    push(argv, &argc, hi);
    push(argv, &argc, "--jobs");
    push(argv, &argc, jobs);
    push(argv, &argc, "--period-ns");
    push(argv, &argc, period);
    push(argv, &argc, "--work-ns");
    push(argv, &argc, work);
    push(argv, &argc, "--timeout-ms");
    push(argv, &argc, timeout);
    if (g->managed)
        push(argv, &argc, "--managed");
    if (g->ablate)
        push(argv, &argc, "--ablate");
    if (g->ablate_buffer)
        push(argv, &argc, "--ablate-buffer");
    if (g->ring)
        push(argv, &argc, "--managed-ring");
    argv[argc] = NULL;

    printf("===CSV-BEGIN=== %s-%02d-%s\n", g->name, run_no, p->name);
    fflush(stdout);
    pid_t pid = fork();
    if (pid < 0) {
        printf("AB_FORK_FAILED group=%s run=%02d errno=%d\n", g->name, run_no, errno);
        fflush(stdout);
        return -1;
    }
    if (pid == 0) {
        execv("/usr/bin/wl-runner", argv);
        perror("AB exec wl-runner");
        _exit(127);
    }
    int status = 0;
    if (waitpid(pid, &status, 0) < 0) {
        status = -1;
    }
    int rc = -1;
    if (status >= 0 && WIFEXITED(status))
        rc = WEXITSTATUS(status);
    printf("===CSV-END===\n");
    printf("AB_RUN group=%s run=%02d phase=%s work_ns=%llu rc=%d\n", g->name, run_no,
           p->name, p->work_ns, rc);
    fflush(stdout);
    return rc;
}

int main(int argc, char **argv)
{
    if (argc == 2 && strcmp(argv[1], "--help") == 0) {
        puts("test-embodied-ab: A/B/C/CS x nominal/overload x AB_RUNS, driven through wl-runner");
        return 0;
    }
    printf("AB_PLAN runs=%d groups=%d phases=%d jobs=%d period_ns=%llu\n", AB_RUNS,
           AB_GROUPS, AB_PHASES, AB_JOBS, (unsigned long long)AB_PERIOD_NS);
    for (int pi = 0; pi < AB_PHASES; ++pi) {
        printf("AB_PHASE name=%s work_ns=%llu runtime_hi_ns=%llu\n", PHASES[pi].name,
               PHASES[pi].work_ns, PHASES[pi].hi_ns);
    }
    fflush(stdout);

    int failures = 0;
    for (int run = 1; run <= AB_RUNS; ++run) {
        /* 组顺序按轮次旋转，避免"总是 A 先跑"带来的系统性偏差。 */
        for (int gi = 0; gi < AB_GROUPS; ++gi) {
            const struct group *g = &GROUPS[(gi + run) % AB_GROUPS];
            for (int pi = 0; pi < AB_PHASES; ++pi) {
                int rc = run_once(g, &PHASES[pi], run);
                if (rc != 0) {
                    ++failures;
                    printf("AB_RUN_FAILED group=%s run=%02d phase=%s rc=%d failures=%d\n",
                           g->name, run, PHASES[pi].name, rc, failures);
                    fflush(stdout);
                }
            }
        }
        printf("AB_PROGRESS run=%02d failures=%d\n", run, failures);
        fflush(stdout);
        if (failures >= AB_MAX_FAILURES) {
            printf("AB_ABORT failures=%d\n", failures);
            return 1;
        }
    }
    printf("AB_SUITE_DONE runs=%d failures=%d\n", AB_RUNS, failures);
    return failures == 0 ? 0 : 1;
}
