#define _GNU_SOURCE

#include "mission.h"
#include "ring.h"
#include "vision.h"

#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <poll.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <sys/syscall.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#define MAX_FRAME 512
#define IMAGE_MAGIC UINT32_C(0x45475631)
#define IO_TIMEOUT_MS 25000
#define STEP_LIMIT_MM 125
#define POSITION_LIMIT_MM 1000000
#define EMB_IOC_GET_VERSION 1u
#define EMB_IOC_REGISTER 3u
#define EMB_IOC_UNREGISTER 4u
#define EMB_IOC_JOB_BEGIN 6u
#define EMB_IOC_JOB_END 7u
#define EMB_IOC_GET_MODE 8u
#define EMB_IOC_VISION_CHECK 48u
#define EMB_ABI_VERSION 1u
#define EMB_TASK_CLASS_HC 0u

#ifndef EDGE_SHA
#define EDGE_SHA "host-test"
#endif

struct request {
    int version;
    char id[33];
    int seq;
    char action[17];
    int x, y, target_x, target_y, blocked, ttl_ms, tolerance;
    char subject[81], destination[81], operation[81], digest[65];
};

struct emb_profile_v1 {
    uint32_t abi_version;
    uint32_t struct_size;
    uint32_t task_class;
    uint32_t flags;
    uint64_t runtime_lo_ns;
    uint64_t runtime_hi_ns;
    uint64_t deadline_ns;
    uint64_t period_ns;
    uint32_t cpu;
    uint32_t reserved0;
};

_Static_assert(sizeof(struct emb_profile_v1) == 56, "profile ABI mismatch");

static uint32_t managed_mode(int device)
{
    uint32_t mode = UINT32_MAX;
    return ioctl(device, EMB_IOC_GET_MODE, &mode) < 0 ? UINT32_MAX : mode;
}

struct vision_check {
    uint64_t captured_ns, checked_ns, allowed;
};
_Static_assert(sizeof(struct vision_check) == 24, "vision check ABI mismatch");

static uint64_t now_ns(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0) {
        perror("clock_gettime");
        exit(EXIT_FAILURE);
    }
    return (uint64_t)ts.tv_sec * UINT64_C(1000000000) + (uint64_t)ts.tv_nsec;
}

static int64_t now_ms(void)
{
    return (int64_t)(now_ns() / 1000000);
}

static bool ready(int fd, short events, int64_t deadline)
{
    struct pollfd item = {.fd = fd, .events = events};
    for (;;) {
        int64_t remaining = deadline - now_ms();
        if (remaining <= 0)
            return false;
        int rc = poll(&item, 1, (int)remaining);
        if (rc >= 0)
            return rc > 0 && (item.revents & events) != 0;
        if (errno != EINTR)
            return false;
    }
}

static bool transfer(int fd, void *buffer, size_t bytes, bool writing, int64_t deadline)
{
    char *p = buffer;
    while (bytes && now_ms() < deadline) {
        ssize_t count = writing ? send(fd, p, bytes, 0) : recv(fd, p, bytes, 0);
        if (count > 0) {
            p += count;
            bytes -= (size_t)count;
        } else if (count == 0) {
            return false;
        } else if (errno != EINTR &&
                   ((errno != EAGAIN && errno != EWOULDBLOCK) ||
                    !ready(fd, writing ? POLLOUT : POLLIN, deadline))) {
            return false;
        }
    }
    return bytes == 0;
}

static bool read_frame(int fd, char data[MAX_FRAME + 1], int64_t deadline)
{
    uint32_t wire = 0;
    if (!transfer(fd, &wire, sizeof(wire), false, deadline))
        return false;
    uint32_t count = ntohl(wire);
    if (count == 0 || count > MAX_FRAME || !transfer(fd, data, count, false, deadline)
        || memchr(data, '\0', count))
        return false;
    data[count] = '\0';
    return true;
}

static bool write_frame(int fd, char *data, int64_t deadline)
{
    size_t size = strlen(data);
    uint32_t wire = htonl((uint32_t)size);
    return transfer(fd, &wire, sizeof(wire), true, deadline)
        && transfer(fd, data, size, true, deadline);
}

static int connect_host(const struct sockaddr_in *addr, int64_t deadline)
{
    int fd = socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0)
        return -1;
    if (fcntl(fd, F_SETFL, O_NONBLOCK) != 0) {
        close(fd);
        return -1;
    }
    if (connect(fd, (const struct sockaddr *)addr, sizeof(*addr)) == 0)
        return fd;

    int error = 0;
    socklen_t size = sizeof(error);
    if (errno == EINPROGRESS && ready(fd, POLLOUT, deadline)
        && getsockopt(fd, SOL_SOCKET, SO_ERROR, &error, &size) == 0 && error == 0)
        return fd;
    close(fd);
    return -1;
}

static const char *read_vision(const struct sockaddr_in *addr, const struct request *r,
                               int64_t start, struct edge_vision *result, uint64_t *captured_ns)
{
    if (r->x || r->y || r->target_x || r->target_y || r->blocked)
        return "rejected_arguments";
    if (addr->sin_port == 0)
        return "vision_unavailable";

    int64_t deadline = start + r->ttl_ms - 100;
    if (deadline > start + 1800)
        deadline = start + 1800;
    int fd = connect_host(addr, deadline);
    if (fd < 0)
        return "vision_unavailable";

    uint32_t request = htonl((uint32_t)r->seq);
    uint32_t hdr[8];
    const char *status = "vision_unavailable";
    if (transfer(fd, &request, sizeof(request), true, deadline) &&
        transfer(fd, hdr, sizeof(hdr), false, deadline)) {
        for (size_t i = 0; i < sizeof(hdr) / sizeof(hdr[0]); i++)
            hdr[i] = ntohl(hdr[i]);
        status = "vision_invalid";
        if (hdr[0] == IMAGE_MAGIC && hdr[1] == (uint32_t)r->seq &&
            hdr[2] == EDGE_IMAGE_WIDTH && hdr[3] == EDGE_IMAGE_HEIGHT && hdr[4] == 1 &&
            hdr[5] == EDGE_IMAGE_BYTES) {
            static uint8_t pixels[EDGE_IMAGE_BYTES];
            if (hdr[6] > EDGE_IMAGE_MAX_AGE_MS) {
                status = "vision_stale";
            } else if (transfer(fd, pixels, sizeof(pixels), false, deadline)) {
                uint32_t crc = wl_crc32(pixels, sizeof(pixels));
                if (crc == hdr[7]) {
                    if (hdr[6] + now_ms() - start > EDGE_IMAGE_MAX_AGE_MS) {
                        status = "vision_stale";
                    } else {
                        *result = edge_find_target(pixels);
                        if (captured_ns != NULL) {
                            uint64_t age_ns = (uint64_t)(hdr[6] + now_ms() - start) * 1000000;
                            uint64_t now = now_ns();
                            *captured_ns = now > age_ns ? now - age_ns : 0;
                        }
                        result->crc32 = crc;
                        status = result->x < 0 ? "vision_missing" :
                            (result->turn_mrad == 0 ? "vision_aligned" : "vision_turn");
                    }
                }
            }
        }
    }
    close(fd);
    return status;
}

struct vision_snapshot {
    struct edge_vision result;
    uint64_t captured_ns;
    int sequence;
    char task_id[33];
};

struct vision_worker {
    pthread_mutex_t lock;
    pthread_cond_t changed;
    struct sockaddr_in address;
    struct request request;
    struct vision_snapshot latest;
    unsigned cpu;
    bool pending, running, stop;
    int ready;
};

static bool pin_cpu(unsigned cpu)
{
    cpu_set_t mask;
    CPU_ZERO(&mask);
    CPU_SET(cpu, &mask);
    return sched_setaffinity(0, sizeof(mask), &mask) == 0 && sched_getcpu() == (int)cpu;
}

static void *run_vision(void *opaque)
{
    struct vision_worker *worker = opaque;
    bool pinned = pin_cpu(worker->cpu);
    pthread_mutex_lock(&worker->lock);
    worker->ready = pinned ? 1 : -1;
    pthread_cond_signal(&worker->changed);
    while (pinned && !worker->stop) {
        if (!worker->pending) {
            pthread_cond_wait(&worker->changed, &worker->lock);
            continue;
        }
        struct request request = worker->request;
        worker->pending = false;
        worker->running = true;
        pthread_mutex_unlock(&worker->lock);

        struct vision_snapshot next = {.result = {.x = -1, .y = -1}, .sequence = request.seq};
        memcpy(next.task_id, request.id, sizeof(next.task_id));
        const char *status = read_vision(&worker->address, &request, now_ms(),
                                         &next.result, &next.captured_ns);
        printf("EDGE_VISION_WORK cpu=%d sequence=%d status=%s\n", sched_getcpu(), request.seq, status);

        pthread_mutex_lock(&worker->lock);
        if (next.captured_ns)
            worker->latest = next;
        worker->running = false;
    }
    pthread_mutex_unlock(&worker->lock);
    return NULL;
}

static bool queue_vision(struct vision_worker *worker, const struct request *request)
{
    pthread_mutex_lock(&worker->lock);
    bool idle = !worker->pending && !worker->running;
    if (idle) {
        worker->request = *request;
        worker->pending = true;
        pthread_cond_signal(&worker->changed);
    }
    pthread_mutex_unlock(&worker->lock);
    return idle;
}

struct vision_decision {
    struct edge_vision vision;
    const char *status;
    int source, allowed, turn;
    int64_t age;
    uint64_t snapshot_ns, ioctl_ns, ioctl_before_ns, ioctl_after_ns;
    bool ioctl_called, cached_denial;
};

static struct vision_decision check_vision(struct vision_worker *worker, const char *task,
                                           int device, bool gated, struct edge_vision_expiry *expiry,
                                           bool *camera_running)
{
    uint64_t snap_start = now_ns();
    pthread_mutex_lock(&worker->lock);
    struct vision_snapshot snapshot = worker->latest;
    if (camera_running)
        *camera_running = worker->running;
    pthread_mutex_unlock(&worker->lock);
    struct vision_decision d = {.vision = snapshot.result, .source = snapshot.sequence,
                                .status = "vision_unavailable", .age = -1, .allowed = -1,
                                .snapshot_ns = now_ns() - snap_start};
    if (!snapshot.captured_ns || strcmp(snapshot.task_id, task) != 0)
        return d;
    uint64_t checked = now_ns();
    d.status = d.vision.x < 0 ? "vision_missing" :
               (d.vision.turn_mrad == 0 ? "vision_aligned" : "vision_turn");
    if (gated && expiry && edge_vision_expiry_matches(expiry, snapshot.captured_ns, snapshot.sequence)) {
        d.allowed = 0;
        d.status = "vision_stale";
        d.cached_denial = true;
    } else if (gated) {
        _Alignas(8) struct vision_check check = {.captured_ns = snapshot.captured_ns};
        uint64_t gate_start = now_ns();
        int rc = ioctl(device, EMB_IOC_VISION_CHECK, &check);
        uint64_t gate_finish = now_ns();
        d.ioctl_called = true;
        d.ioctl_ns = gate_finish - gate_start;
        if (rc != sizeof(check)) {
            d.status = "vision_gate_error";
        } else {
            checked = check.checked_ns;
            if (gate_start <= checked && checked <= gate_finish) {
                d.ioctl_before_ns = checked - gate_start;
                d.ioctl_after_ns = gate_finish - checked;
            }
            d.allowed = check.allowed != 0;
            if (!d.allowed) {
                d.status = "vision_stale";
                if (expiry)
                    edge_vision_remember_denial(expiry, snapshot.captured_ns, snapshot.sequence, checked);
            }
        }
    }
    if (checked >= snapshot.captured_ns)
        d.age = (int64_t)((checked - snapshot.captured_ns) / 1000000);
    if (strcmp(d.status, "vision_turn") == 0)
        d.turn = d.vision.turn_mrad;
    return d;
}

#include "tuned-periodic.inc"

static void stop_vision(struct vision_worker *worker, pthread_t thread)
{
    pthread_mutex_lock(&worker->lock);
    worker->stop = true;
    pthread_cond_signal(&worker->changed);
    pthread_mutex_unlock(&worker->lock);
    pthread_join(thread, NULL);
}

static bool parse(const char *text, struct request *r)
{
    int end = -1;
    int fields = sscanf(text,
        "{\"version\":%1d,\"task_id\":\"%32[a-zA-Z0-9_-]\",\"sequence\":%8d,"
        "\"action\":\"%16[a-z_]\",\"arguments\":[%8d,%8d,%8d,%8d,%1d],\"ttl_ms\":%4d%n",
        &r->version, r->id, &r->seq, r->action, &r->x, &r->y, &r->target_x, &r->target_y,
        &r->blocked, &r->ttl_ms, &end);
    if (fields != 10 || end < 0)
        return false;
    r->tolerance = -1;
    if (strcmp(r->action, "mission") == 0) {
        int tail = -1;
        if (sscanf(text + end,
                ",\"subject\":\"%80[-a-zA-Z0-9_.:/@]\",\"destination\":\"%80[-a-zA-Z0-9_.:/@]\","
                "\"operation\":\"%80[-a-zA-Z0-9_.:/@]\",\"digest\":\"%64[0-9a-f]\"}%n",
                r->subject, r->destination, r->operation, r->digest, &tail) != 4
            || tail < 0 || text[end + tail] || strlen(r->digest) != 64)
            return false;
    } else if (strcmp(text + end, "}") != 0) {
        int tail = -1;
        if (sscanf(text + end, ",\"tolerance\":%2d}%n", &r->tolerance, &tail) != 1 ||
            tail < 0 || text[end + tail] || r->tolerance < 0 || r->tolerance > 20)
            return false;
    }
    return r->version == 1 && r->seq > 0
        && r->ttl_ms > 0 && r->ttl_ms <= 5000 && (r->blocked == 0 || r->blocked == 1)
        && abs(r->x) <= POSITION_LIMIT_MM && abs(r->y) <= POSITION_LIMIT_MM
        && abs(r->target_x) <= POSITION_LIMIT_MM && abs(r->target_y) <= POSITION_LIMIT_MM;
}

static const char *plan(const struct request *r, int *x, int *y)
{
    *x = r->x;
    *y = r->y;
    if (strcmp(r->action, "hold") == 0)
        return "holding";
    if (strcmp(r->action, "finish") == 0)
        return "finished";
    int limit, tolerance;
    if (strcmp(r->action, "move_target") == 0) {
        limit = STEP_LIMIT_MM;
        tolerance = 20;
    } else if (strcmp(r->action, "turn_yaw") == 0) {
        if (r->y || r->target_y)
            return "rejected_arguments";
        limit = 160;
        tolerance = 15;
    } else if (strcmp(r->action, "move_joint") == 0) {
        if (r->y || r->target_y)
            return "rejected_arguments";
        limit = 75;
        tolerance = 8;
    } else if (strcmp(r->action, "move_gripper") == 0) {
        if (r->y || r->target_y || r->x < 0 || r->x > 39 || r->target_x < 0 || r->target_x > 39)
            return "rejected_arguments";
        limit = 15;
        tolerance = 2;
    } else {
        return "rejected_action";
    }
    if (r->blocked)
        return "holding";

    if (r->tolerance >= 0 && r->tolerance < tolerance)
        tolerance = r->tolerance;
    int dx = r->target_x - r->x, dy = r->target_y - r->y;
    int distance = abs(dx) + abs(dy);
    if (distance <= tolerance)
        return "reached";
    if (distance > limit) {
        dx = dx * limit / distance;
        dy = dy * limit / distance;
    }
    *x += dx;
    *y += dy;
    return "step";
}

int main(int argc, char **argv)
{
    struct sockaddr_in addr = {.sin_family = AF_INET};
    char *end = NULL;
    bool gated = argc >= 5 && strcmp(argv[4], "--vision-gated") == 0;
    bool linux_native = argc == 5 && strcmp(argv[4], "--vision-linux") == 0;
    bool split = gated || linux_native || (argc >= 5 && strcmp(argv[4], "--vision-dual") == 0);
    bool serving = argc == 5 && strcmp(argv[4], "--serve") == 0;
    long port = argc == 3 || argc == 4 || serving || split ? strtol(argv[2], &end, 10) : 0;
    if (port < 1 || port > 65535 || *end || inet_pton(AF_INET, argv[1], &addr.sin_addr) != 1)
        return 2;
    addr.sin_port = htons((uint16_t)port);
    struct sockaddr_in image_addr = addr;
    long image_port = argc >= 4 ? strtol(argv[3], &end, 10) : 0;
    if (argc >= 4 && (image_port < 1 || image_port > 65535 || *end || image_port == port))
        return 2;
    image_addr.sin_port = htons((uint16_t)image_port);
    signal(SIGPIPE, SIG_IGN);
    setvbuf(stdout, NULL, _IOLBF, 0);

    uint64_t abi = EMB_ABI_VERSION;
    int device = linux_native ? -1 : open("/dev/embodied", O_RDONLY);
    if (!linux_native &&
        (device < 0 || ioctl(device, EMB_IOC_GET_VERSION, &abi) != 8 || abi != EMB_ABI_VERSION)) {
        puts("EDGE_AGENT_FAILED embodied ABI");
        if (device >= 0)
            close(device);
        return 1;
    }
    _Alignas(8) struct emb_profile_v1 profile = {
        .abi_version = EMB_ABI_VERSION,
        .struct_size = sizeof(struct emb_profile_v1),
        .task_class = EMB_TASK_CLASS_HC,
        .flags = 0,
        .runtime_lo_ns = UINT64_C(2000000),
        .runtime_hi_ns = UINT64_C(10000000),
        .deadline_ns = UINT64_C(20000000),
        .period_ns = UINT64_C(20000000),
        .cpu = 0,
        .reserved0 = 0,
    };
    struct vision_worker worker = {.lock = PTHREAD_MUTEX_INITIALIZER,
        .changed = PTHREAD_COND_INITIALIZER, .address = image_addr, .cpu = 1};
    struct periodic bench = {.vision = &worker, .device = device, .gated = gated,
        .absolute = argc >= 6 && strcmp(argv[5], "absolute") == 0,
        .fifo = argc >= 7 && strcmp(argv[6], "fifo") == 0,
        .cache = argc >= 8 && strcmp(argv[7], "cache") == 0};
    struct edge_vision_expiry network_expiry = {0};
    const bool benchmark = argc == 8 && split;
    bool periodic_started = false;
    pthread_t vision_thread;
    if (split) {
        if (!pin_cpu(0) || pthread_create(&vision_thread, NULL, run_vision, &worker) != 0) {
            puts("EDGE_AGENT_FAILED start vision worker");
            return 1;
        }
        pthread_mutex_lock(&worker.lock);
        while (!worker.ready)
            pthread_cond_wait(&worker.changed, &worker.lock);
        bool pinned = worker.ready > 0;
        pthread_mutex_unlock(&worker.lock);
        if (!pinned) {
            stop_vision(&worker, vision_thread);
            puts("EDGE_AGENT_FAILED pin vision worker");
            return 1;
        }
        printf("EDGE_VISION_CONTROL cpu=%d gated=%d linux=%d\n", sched_getcpu(), gated, linux_native);
    } else if (ioctl(device, EMB_IOC_REGISTER, &profile) < 0) {
        perror("EDGE_AGENT_FAILED register HC profile");
        close(device);
        return 1;
    }
    if (!split)
        puts("EDGE_MANAGED class=HC runtime_lo_ns=2000000 runtime_hi_ns=10000000 deadline_ns=20000000 period_ns=20000000");

    char hello[MAX_FRAME];
    snprintf(hello, sizeof(hello),
             "{\"type\":\"hello\",\"version\":1,\"abi\":%" PRIu64 ",\"source\":\"%s\"}", abi, EDGE_SHA);
    int64_t stop = now_ms() + (serving ? INT64_C(43200000) : 140000);
    int last_seq = 0, decisions = 0;
    struct edge_mission mission = {0};
    char last_frame[MAX_FRAME + 1] = {0}, last_result[MAX_FRAME] = {0};
    while (now_ms() < stop) {
        int fd = connect_host(&addr, now_ms() + 2000);
        if (fd < 0) {
            nanosleep(&(struct timespec){.tv_nsec = 200000000}, NULL);
            continue;
        }
        if (!write_frame(fd, hello, now_ms() + 2000)) {
            close(fd);
            continue;
        }
        puts("EDGE_CONNECTED abi=1");
        char frame[MAX_FRAME + 1];
        while (now_ms() < stop && read_frame(fd, frame, serving ? stop : now_ms() + IO_TIMEOUT_MS)) {
            int64_t start = now_ms();
            struct request r = {0};
            if (!parse(frame, &r)) {
                puts("EDGE_INVALID_FRAME");
                break;
            }

            if (r.seq == last_seq && strcmp(last_frame, frame) == 0) {
                if (!write_frame(fd, last_result, start + r.ttl_ms))
                    break;
                puts("EDGE_DUPLICATE_REPLAY");
                continue;
            }

            char result[MAX_FRAME];
            int x = r.x, y = r.y;
            bool fresh = r.seq > last_seq;
            bool image_action = strcmp(r.action, "vision_align") == 0;
            bool submit = split && strcmp(r.action, "vision_start") == 0;
            bool poll_vision = split && strcmp(r.action, "vision_poll") == 0;
            bool bench_stale = benchmark && strcmp(r.action, "bench_stale") == 0;
            if (bench_stale)
                poll_vision = true;
            bool managed_job = fresh && !split && !image_action;
            int source_sequence = 0, kernel_allowed = -1;
            int64_t age_ms = -1;
            struct edge_vision vision = {.x = -1, .y = -1};
            const char *status = "rejected_sequence";
            if (managed_job && ioctl(device, EMB_IOC_JOB_BEGIN, 0) < 0) {
                perror("EDGE_AGENT_FAILED JOB_BEGIN");
                break;
            }
            if (fresh && (submit || poll_vision) &&
                (r.x || r.y || (!bench_stale && r.target_x) || r.target_y || r.blocked)) {
                status = "rejected_arguments";
            } else if (fresh && submit) {
                status = queue_vision(&worker, &r) ? "vision_queued" : "vision_busy";
            } else if (fresh && benchmark && strcmp(r.action, "bench_warm") == 0) {
                if (!periodic_started)
                    periodic_started = start_periodic(&bench, r.id);
                status = periodic_started ? "bench_warming" : "bench_failed";
            } else if (fresh && benchmark && strcmp(r.action, "bench_state") == 0) {
                status = atomic_load(&bench.failed) ? "bench_failed" :
                    (atomic_load(&bench.done) == HMB_JOBS ? "bench_done" :
                     (atomic_load(&bench.ready) ? "bench_ready" : "bench_warming"));
            } else if (fresh && benchmark && strcmp(r.action, "bench_record") == 0) {
                status = atomic_load(&bench.ready) && !atomic_load(&bench.failed) ?
                         "bench_recording" : "bench_failed";
                if (strcmp(status, "bench_recording") == 0)
                    atomic_store(&bench.record, true);
            } else if (fresh && poll_vision) {
                struct vision_decision d = {.status = "vision_unavailable", .age = -1, .allowed = -1};
                if (!bench_stale) {
                    d = check_vision(&worker, r.id, device, gated, bench.cache ? &network_expiry : NULL, NULL);
                } else if (atomic_load(&bench.done) == HMB_JOBS && strcmp(bench.task, r.id) == 0) {
                    for (unsigned i = 0; i < HMB_JOBS; ++i) {
                        const struct periodic_sample *sample = &bench.samples[i];
                        if (sample->camera_running && sample->decision.source == r.target_x &&
                            sample->decision.age > 1500) {
                            d = sample->decision;
                            break;
                        }
                    }
                }
                vision = d.vision;
                source_sequence = d.source;
                kernel_allowed = d.allowed;
                age_ms = d.age;
                status = d.status;
                x = d.turn;
                y = 0;
            } else if (fresh && image_action && !split) {
                status = read_vision(&image_addr, &r, start, &vision, NULL);
                x = vision.turn_mrad;
                y = 0;
            } else if (fresh && strcmp(r.action, "mission") == 0) {
                status = mission_step(&mission, r.id, r.x, r.y, r.target_x, r.blocked != 0,
                                      r.subject, r.destination, r.operation);
            } else if (fresh) {
                status = plan(&r, &x, &y);
            }
            if (managed_job && ioctl(device, EMB_IOC_JOB_END, 0) < 0) {
                perror("EDGE_AGENT_FAILED JOB_END");
                break;
            }
            uint32_t mode = split ? 0 : managed_mode(device);
            if (mode == UINT32_MAX) {
                puts("EDGE_AGENT_FAILED GET_MODE");
                break;
            }
            if (fresh && strncmp(status, "rejected_", 9) != 0)
                decisions++;
            char result_fields[192] = {0};
            if (image_action)
                snprintf(result_fields, sizeof(result_fields),
                         ",\"vision\":{\"crc32\":%" PRIu32 ",\"matches\":%d,\"center\":[%d,%d]}",
                         vision.crc32, vision.matches, vision.x, vision.y);
            if (poll_vision)
                snprintf(result_fields, sizeof(result_fields),
                         ",\"vision_source\":%d,\"vision_age_ms\":%" PRId64
                         ",\"kernel_allowed\":%d,\"control_cpu\":%d",
                         source_sequence, age_ms, kernel_allowed, sched_getcpu());
            if (strcmp(r.action, "mission") == 0)
                snprintf(result_fields, sizeof(result_fields), ",\"digest\":\"%s\"", r.digest);
            snprintf(result, sizeof(result),
                     "{\"type\":\"result\",\"version\":1,\"task_id\":\"%s\",\"sequence\":%d,"
                     "\"status\":\"%s\",\"next\":[%d,%d],\"decisions\":%d,\"mode\":%" PRIu32 "%s}",
                     r.id, r.seq, status, x, y, decisions, mode, result_fields);
            if (fresh) {
                last_seq = r.seq;
                strcpy(last_frame, frame);
                strcpy(last_result, result);
            }
            if (!write_frame(fd, result, start + r.ttl_ms))
                break;
            printf("EDGE_RESULT task_id=%s sequence=%d status=%s decisions=%d\n",
                   r.id, r.seq, status, decisions);
            if (strcmp(status, "finished") == 0) {
                close(fd);
                if (periodic_started)
                    finish_periodic(&bench);
                if (split)
                    stop_vision(&worker, vision_thread);
                if (!split && ioctl(device, EMB_IOC_UNREGISTER, 0) < 0)
                    perror("EDGE_AGENT_FAILED unregister");
                close(device);
                puts("EDGE_AGENT_PASSED");
                return 0;
            }
        }
        close(fd);
        puts("EDGE_DISCONNECTED holding");
    }
    if (periodic_started)
        finish_periodic(&bench);
    if (split)
        stop_vision(&worker, vision_thread);
    if (!split && ioctl(device, EMB_IOC_UNREGISTER, 0) < 0)
        perror("EDGE_AGENT_FAILED unregister");
    close(device);
    puts("EDGE_AGENT_FAILED session timeout");
    return 1;
}
