/*
 * embodied-loop: closed-loop joint control inside the guest, 10 ms period.
 *
 * Two processes share one anonymous memory block (memfd):
 *
 *   plant  : 1 ms fixed-step simulator of a single joint (mass-spring-damper),
 *            applies the force written by the controller and publishes the
 *            measured position/velocity back.
 *   ctrl   : 10 ms periodic control task, reads position, computes a PD force,
 *            writes it back, and records period/jitter/deadline/tracking data.
 *
 * The case runs the same workload twice:
 *   phase=fair     both processes run as ordinary fair tasks
 *   phase=managed  the controller registers a managed HC profile (2 ms runtime,
 *                  10 ms deadline/period) through /dev/embodied
 *
 * Everything printed with the LOOP_ prefix is an assertion or a measurement.
 */

#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <signal.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#include "libembodied.h"

#define LOOP_PERIOD_NS 10000000ull
#define LOOP_CYCLES 300
#define PLANT_TICK_NS 1000000ull
#define PLANT_MASS 1.0
#define PLANT_DAMP 2.0
#define CTRL_KP 400.0
#define CTRL_KD 38.0
#define FORCE_LIMIT 60.0
#define TARGET_M 0.040
#define TARGET_CHANGE_CYCLES 50

struct loop_shared {
    _Atomic int64_t pos_um;
    _Atomic int64_t vel_um_s;
    _Atomic int64_t force_mn; /* millinewton, written by the controller */
    _Atomic uint64_t cmd_seq;
    _Atomic uint64_t applied_seq;
    _Atomic uint64_t cmd_write_ns;
    _Atomic uint64_t applied_at_ns;
    _Atomic int64_t act_lat_ns;
    _Atomic int64_t target_um;
    _Atomic int64_t plant_lag_ns;
    _Atomic int64_t plant_lag_max_ns;
    _Atomic uint64_t ticks;
    _Atomic uint64_t stop;
    _Atomic uint64_t reset_seq;
    _Atomic uint64_t hog_stop;
};

/* CPU competitor: keeps the single core busy so that the fair phase has to
 * compete for the CPU, while the managed phase has a reservation. */
static void hog_main(struct loop_shared *sh)
{
    volatile double acc = 0.0;
    while (!atomic_load(&sh->hog_stop)) {
        for (int i = 0; i < 20000; i++) {
            acc += (double)i * 0.5;
        }
        if (acc > 1e18) {
            acc = 0.0;
        }
    }
    _exit(0);
}

static int64_t now_ns(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (int64_t)ts.tv_sec * 1000000000ll + ts.tv_nsec;
}

static void sleep_until_ns(int64_t deadline)
{
    struct timespec ts = {.tv_sec = (time_t)(deadline / 1000000000ll),
                          .tv_nsec = (long)(deadline % 1000000000ll)};
    while (clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &ts, NULL) == EINTR) {
    }
}

static double target_at(int cycle)
{
    int seg = (cycle / TARGET_CHANGE_CYCLES) % 4;
    switch (seg) {
    case 0:
        return 0.0;
    case 1:
        return TARGET_M;
    case 2:
        return -TARGET_M;
    default:
        return 0.0;
    }
}

static int cmp_i64(const void *a, const void *b)
{
    int64_t x = *(const int64_t *)a, y = *(const int64_t *)b;
    return (x > y) - (x < y);
}

static int64_t pct(const int64_t *sorted, int n, double p)
{
    if (n <= 0) {
        return 0;
    }
    int idx = (int)(p * (double)(n - 1) + 0.5);
    if (idx < 0) {
        idx = 0;
    }
    if (idx >= n) {
        idx = n - 1;
    }
    return sorted[idx];
}

/* Plant process: fixed 1 ms step, first-order integration of a PD-driven mass. */
static void plant_main(struct loop_shared *sh)
{
    int64_t epoch = now_ns() + 20000000ll;
    double x = 0.0, v = 0.0;
    uint64_t applied = 0;
    uint64_t seen_reset = 0;
    for (uint64_t k = 0;; k++) {
        if (atomic_load(&sh->stop)) {
            break;
        }
        uint64_t reset = atomic_load(&sh->reset_seq);
        if (reset != seen_reset) {
            seen_reset = reset;
            x = 0.0;
            v = 0.0;
            applied = 0;
            atomic_store(&sh->pos_um, 0);
            atomic_store(&sh->vel_um_s, 0);
        }
        sleep_until_ns(epoch + (int64_t)k * (int64_t)PLANT_TICK_NS);
        int64_t tick_ns = now_ns();
        int64_t lag = tick_ns - (epoch + (int64_t)k * (int64_t)PLANT_TICK_NS);
        if (lag > atomic_load(&sh->plant_lag_max_ns)) {
            atomic_store(&sh->plant_lag_max_ns, lag);
        }
        uint64_t seq = atomic_load(&sh->cmd_seq);
        if (seq != applied) {
            applied = seq;
            atomic_store(&sh->applied_seq, seq);
            atomic_store(&sh->applied_at_ns, (uint64_t)tick_ns);
            int64_t written = (int64_t)atomic_load(&sh->cmd_write_ns);
            if (written > 0) {
                atomic_store(&sh->act_lat_ns, tick_ns - written);
            }
        }
        double u = (double)atomic_load(&sh->force_mn) / 1000.0;
        double acc = (u - PLANT_DAMP * v) / PLANT_MASS;
        v += acc * 1e-3;
        x += v * 1e-3;
        atomic_store(&sh->pos_um, (int64_t)llround(x * 1e6));
        atomic_store(&sh->vel_um_s, (int64_t)llround(v * 1e6));
        atomic_store(&sh->ticks, k + 1);
    }
    _exit(0);
}

struct phase_stats {
    int64_t release_lag[LOOP_CYCLES];
    int64_t finish_lag[LOOP_CYCLES];
    int64_t calc_ns[LOOP_CYCLES];
    int64_t err_um[LOOP_CYCLES];
    int64_t lat_ns[LOOP_CYCLES];
    int misses;
    int cycles;
    double settled_rms;
    int64_t lag_p99;
    int64_t lag_max;
    int64_t lat_p99;
};

static void control_phase(struct loop_shared *sh, const char *name, int managed,
                          struct phase_stats *st)
{
    int64_t epoch = now_ns() + 100000000ll;
    st->cycles = 0;
    st->misses = 0;
    double settled_sum2 = 0.0;
    int settled_n = 0;
    for (int k = 0; k < LOOP_CYCLES; k++) {
        int64_t release = epoch + (int64_t)k * (int64_t)LOOP_PERIOD_NS;
        sleep_until_ns(release);
        int64_t t0 = now_ns();
        int64_t pos = atomic_load(&sh->pos_um);
        int64_t vel = atomic_load(&sh->vel_um_s);
        double target = target_at(k);
        double err = target - (double)pos / 1e6;
        double force = CTRL_KP * err - CTRL_KD * (double)vel / 1e6;
        if (force > FORCE_LIMIT) {
            force = FORCE_LIMIT;
        }
        if (force < -FORCE_LIMIT) {
            force = -FORCE_LIMIT;
        }
        int64_t t1 = now_ns();
        atomic_store(&sh->target_um, (int64_t)llround(target * 1e6));
        atomic_store(&sh->force_mn, (int64_t)llround(force * 1000.0));
        atomic_store(&sh->cmd_write_ns, (uint64_t)t1);
        atomic_fetch_add(&sh->cmd_seq, 1);
        int64_t t2 = now_ns();

        uint64_t applied_seq = atomic_load(&sh->applied_seq);
        int64_t lat = (applied_seq == 0) ? -1 : atomic_load(&sh->act_lat_ns);

        st->release_lag[k] = t0 - release;
        st->finish_lag[k] = t2 - release;
        st->calc_ns[k] = t1 - t0;
        st->err_um[k] = (int64_t)llround(err * 1e6);
        st->lat_ns[k] = lat;
        if ((k % TARGET_CHANGE_CYCLES) >= 20) {
            settled_sum2 += err * err * 1e12; /* err is in metres -> square in um^2 */
            settled_n++;
        }
        if (t0 - release > (int64_t)LOOP_PERIOD_NS ||
            t2 - release > (int64_t)LOOP_PERIOD_NS) {
            st->misses++;
        }
        st->cycles++;
    }

    int64_t rl[LOOP_CYCLES], fl[LOOP_CYCLES], cn[LOOP_CYCLES], er[LOOP_CYCLES];
    int nlat = 0;
    static int64_t lat[LOOP_CYCLES];
    memcpy(rl, st->release_lag, sizeof(rl));
    memcpy(fl, st->finish_lag, sizeof(fl));
    memcpy(cn, st->calc_ns, sizeof(cn));
    memcpy(er, st->err_um, sizeof(er));
    for (int i = 0; i < st->cycles; i++) {
        if (st->lat_ns[i] >= 0) {
            lat[nlat++] = st->lat_ns[i];
        }
    }
    qsort(rl, (size_t)st->cycles, sizeof(int64_t), cmp_i64);
    qsort(fl, (size_t)st->cycles, sizeof(int64_t), cmp_i64);
    qsort(cn, (size_t)st->cycles, sizeof(int64_t), cmp_i64);
    qsort(er, (size_t)st->cycles, sizeof(int64_t), cmp_i64);
    if (nlat > 0) {
        qsort(lat, (size_t)nlat, sizeof(int64_t), cmp_i64);
    }

    /* Tracking quality is measured on the |error| distribution. */
    int64_t abs_err[LOOP_CYCLES];
    for (int i = 0; i < st->cycles; i++) {
        abs_err[i] = er[i] < 0 ? -er[i] : er[i];
    }
    qsort(abs_err, (size_t)st->cycles, sizeof(int64_t), cmp_i64);
    double sum2 = 0.0;
    for (int i = 0; i < st->cycles; i++) {
        sum2 += (double)er[i] * (double)er[i];
    }
    double rms = sqrt(sum2 / (double)st->cycles);
    st->settled_rms = settled_n ? sqrt(settled_sum2 / (double)settled_n) : rms;
    st->lag_p99 = pct(rl, st->cycles, 0.99);
    st->lag_max = rl[st->cycles - 1];
    st->lat_p99 = nlat ? pct(lat, nlat, 0.99) : -1;

    printf("LOOP_PHASE phase=%s managed=%d cycles=%d misses=%d "
           "release_lag_ns_p50=%lld p99=%lld max=%lld "
           "finish_lag_ns_p99=%lld calc_ns_p50=%lld p99=%lld "
           "err_rms_um=%.1f err_rms_settled_um=%.1f err_abs_p50_um=%lld err_abs_p99_um=%lld "
           "err_abs_max_um=%lld lat_ns_p50=%lld lat_ns_p99=%lld\n",
           name, managed, st->cycles, st->misses,
           (long long)pct(rl, st->cycles, 0.50), (long long)pct(rl, st->cycles, 0.99),
           (long long)rl[st->cycles - 1], (long long)pct(fl, st->cycles, 0.99),
           (long long)pct(cn, st->cycles, 0.50), (long long)pct(cn, st->cycles, 0.99),
           rms, st->settled_rms, (long long)pct(abs_err, st->cycles, 0.50),
           (long long)pct(abs_err, st->cycles, 0.99),
           (long long)abs_err[st->cycles - 1],
           nlat ? (long long)pct(lat, nlat, 0.50) : -1ll,
           nlat ? (long long)pct(lat, nlat, 0.99) : -1ll);
    fflush(stdout);
}

static void reset_plant(struct loop_shared *sh)
{
    atomic_store(&sh->force_mn, 0);
    atomic_store(&sh->cmd_seq, 0);
    atomic_store(&sh->applied_seq, 0);
    atomic_store(&sh->target_um, 0);
    atomic_store(&sh->plant_lag_max_ns, 0);
    atomic_fetch_add(&sh->reset_seq, 1);
    /* let the plant restart from rest before the next phase */
    for (int i = 0; i < 200; i++) {
        struct timespec ts = {.tv_sec = 0, .tv_nsec = 1000000};
        nanosleep(&ts, NULL);
    }
}

#define HOG_PROCS 4
static pid_t g_hogs[HOG_PROCS];

static void stop_children(struct loop_shared *sh, pid_t plant)
{
    int st = 0;
    atomic_store(&sh->hog_stop, 1);
    for (int i = 0; i < HOG_PROCS; i++) {
        waitpid(g_hogs[i], &st, 0);
    }
    atomic_store(&sh->stop, 1);
    waitpid(plant, &st, 0);
}

int main(void)
{
    printf("LOOP_BEGIN euid=%u period_ns=%llu cycles=%d plant_tick_ns=%llu\n",
           (unsigned)geteuid(), (unsigned long long)LOOP_PERIOD_NS, LOOP_CYCLES,
           (unsigned long long)PLANT_TICK_NS);
    fflush(stdout);

    size_t size = (sizeof(struct loop_shared) + 4095ull) & ~4095ull;
    int fd = memfd_create("embodied-loop", MFD_CLOEXEC);
    if (fd < 0) {
        printf("LOOP_SETUP_FAILED step=memfd errno=%d\n", errno);
        return 1;
    }
    if (ftruncate(fd, (off_t)size) != 0) {
        printf("LOOP_SETUP_FAILED step=ftruncate errno=%d\n", errno);
        return 1;
    }
    struct loop_shared *sh = mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    if (sh == MAP_FAILED) {
        printf("LOOP_SETUP_FAILED step=mmap errno=%d\n", errno);
        return 1;
    }
    memset(sh, 0, size);
    printf("LOOP_SHARED_OK bytes=%zu\n", size);
    fflush(stdout);

    pid_t plant = fork();
    if (plant < 0) {
        printf("LOOP_SETUP_FAILED step=fork errno=%d\n", errno);
        return 1;
    }
    if (plant == 0) {
        plant_main(sh);
    }
    printf("LOOP_PLANT_STARTED pid=%d\n", (int)plant);
    fflush(stdout);

    for (int i = 0; i < HOG_PROCS; i++) {
        pid_t hog = fork();
        if (hog < 0) {
            printf("LOOP_SETUP_FAILED step=hog_fork errno=%d\n", errno);
            stop_children(sh, plant);
            return 1;
        }
        if (hog == 0) {
            hog_main(sh);
        }
        g_hogs[i] = hog;
    }
    printf("LOOP_HOGS_STARTED n=%d first_pid=%d\n", HOG_PROCS, (int)g_hogs[0]);
    fflush(stdout);
    struct timespec warm = {.tv_sec = 0, .tv_nsec = 300000000};
    nanosleep(&warm, NULL);

    static struct phase_stats fair, managed;
    control_phase(sh, "fair", 0, &fair);
    reset_plant(sh);

    int dev = emb_open();
    if (dev < 0) {
        printf("LOOP_DEVICE_MISSING errno=%d\n", errno);
        stop_children(sh, plant);
        return 1;
    }
    uint32_t kv = 0;
    if (emb_negotiate(&kv) != 0) {
        printf("LOOP_NEGOTIATE_FAILED errno=%d\n", errno);
        stop_children(sh, plant);
        return 1;
    }
    printf("LOOP_NEGOTIATE kernel=%u\n", kv);
    if (emb_register(EMB_CLASS_HC, 2000000ull, 2000000ull, LOOP_PERIOD_NS,
                     LOOP_PERIOD_NS) != 0) {
        printf("LOOP_REGISTER_FAILED errno=%d\n", errno);
        stop_children(sh, plant);
        return 1;
    }
    printf("LOOP_REGISTER_OK class=HC runtime_hi_ns=2000000 deadline_ns=%llu\n",
           (unsigned long long)LOOP_PERIOD_NS);
    fflush(stdout);
    control_phase(sh, "managed", 1, &managed);

    if (emb_unregister() != 0) {
        printf("LOOP_UNREGISTER_FAILED errno=%d\n", errno);
    }
    atomic_store(&sh->hog_stop, 1);
    for (int i = 0; i < HOG_PROCS; i++) {
        int hog_status = 0;
        waitpid(g_hogs[i], &hog_status, 0);
        printf("LOOP_HOG_EXIT n=%d rc=%d\n", i,
               WIFEXITED(hog_status) ? WEXITSTATUS(hog_status) : -1);
    }
    atomic_store(&sh->stop, 1);
    int status = 0;
    waitpid(plant, &status, 0);
    printf("LOOP_PLANT_EXIT rc=%d ticks=%llu lag_max_ns=%lld\n",
           WIFEXITED(status) ? WEXITSTATUS(status) : -1,
           (unsigned long long)atomic_load(&sh->ticks),
           (long long)atomic_load(&sh->plant_lag_max_ns));

    double fair_rms = fair.settled_rms;
    double managed_rms = managed.settled_rms;
    printf("LOOP_COMPARE err_rms_settled_um_fair=%.1f err_rms_settled_um_managed=%.1f "
           "misses_fair=%d misses_managed=%d lag_p99_ns_fair=%lld lag_p99_ns_managed=%lld "
           "lat_p99_ns_fair=%lld lat_p99_ns_managed=%lld\n",
           fair_rms, managed_rms, fair.misses, managed.misses,
           (long long)fair.lag_p99, (long long)managed.lag_p99,
           (long long)fair.lat_p99, (long long)managed.lat_p99);

    /* Assertions: the loop must actually close and the managed phase must not
     * be worse than the fair one on deadline misses. */
    int ok = 1;
    if (managed.misses > 0) {
        printf("LOOP_ASSERT deadline_misses=%d expected=0\n", managed.misses);
        ok = 0;
    }
    if (managed_rms > 2000.0) {
        printf("LOOP_ASSERT err_rms_settled_um=%.1f limit=2000\n", managed_rms);
        ok = 0;
    }
    /* 跟踪误差是「观测指标」而不是「机制判据」：被控对象本身是普通 CFS 线程，
     * 在 4 个 CPU 竞争者下它的 1 ms 定步长抖动可达 28 ms，主导了 RMS 的差异，
     * 因此这里只给 15% 容差，避免把「对象自己被饿到」误判成「控制器变差」。 */
    if (managed_rms > fair_rms * 1.15) {
        printf("LOOP_ASSERT managed_worse_than_fair managed=%.1f fair=%.1f\n",
               managed_rms, fair_rms);
        ok = 0;
    }
    if (managed.misses > fair.misses) {
        printf("LOOP_ASSERT managed_more_misses managed=%d fair=%d\n",
               managed.misses, fair.misses);
        ok = 0;
    }
    if (fair.lag_p99 > 0 && managed.lag_p99 > fair.lag_p99 + 2000000) {
        printf("LOOP_ASSERT managed_lag_worse managed=%lld fair=%lld\n",
               (long long)managed.lag_p99, (long long)fair.lag_p99);
        ok = 0;
    }
    /* 正向判据：一旦基准相位真的出现截止期违约（说明竞争足够强），
     * 受管相位必须同时做到 0 违约且唤醒 p99 更小，否则不算机制生效。 */
    if (fair.misses > 0 && (managed.misses != 0 || managed.lag_p99 > fair.lag_p99)) {
        printf("LOOP_ASSERT managed_not_better misses_managed=%d lag_p99_managed=%lld "
               "lag_p99_fair=%lld\n",
               managed.misses, (long long)managed.lag_p99, (long long)fair.lag_p99);
        ok = 0;
    }
    if (!ok) {
        printf("LOOP_FAILED\n");
        return 1;
    }
    printf("LOOP_PASSED fair_rms_um=%.1f managed_rms_um=%.1f\n", fair_rms,
           managed_rms);
    return 0;
}
