#define _POSIX_C_SOURCE 200809L

#include "mission.h"
#include "ring.h"
#include "vision.h"

#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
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

static int64_t now_ms(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0) {
        perror("clock_gettime");
        exit(EXIT_FAILURE);
    }
    return ts.tv_sec * INT64_C(1000) + ts.tv_nsec / 1000000;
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
                               int64_t start, struct edge_vision *result)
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
    bool serving = argc == 5 && strcmp(argv[4], "--serve") == 0;
    long port = argc == 3 || argc == 4 || serving ? strtol(argv[2], &end, 10) : 0;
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

    uint64_t abi = 0;
    int device = open("/dev/embodied", O_RDONLY);
    if (device < 0 || ioctl(device, EMB_IOC_GET_VERSION, &abi) != 8 || abi != EMB_ABI_VERSION) {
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
    if (ioctl(device, EMB_IOC_REGISTER, &profile) < 0) {
        perror("EDGE_AGENT_FAILED register HC profile");
        close(device);
        return 1;
    }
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
            bool managed_job = fresh && !image_action;
            struct edge_vision vision = {.x = -1, .y = -1};
            const char *status = "rejected_sequence";
            if (managed_job && ioctl(device, EMB_IOC_JOB_BEGIN, 0) < 0) {
                perror("EDGE_AGENT_FAILED JOB_BEGIN");
                break;
            }
            if (fresh && image_action) {
                status = read_vision(&image_addr, &r, start, &vision);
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
            uint32_t mode = managed_mode(device);
            if (mode == UINT32_MAX) {
                puts("EDGE_AGENT_FAILED GET_MODE");
                break;
            }
            if (fresh && strncmp(status, "rejected_", 9) != 0)
                decisions++;
            char result_fields[128] = {0};
            if (image_action)
                snprintf(result_fields, sizeof(result_fields),
                         ",\"vision\":{\"crc32\":%" PRIu32 ",\"matches\":%d,\"center\":[%d,%d]}",
                         vision.crc32, vision.matches, vision.x, vision.y);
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
                if (ioctl(device, EMB_IOC_UNREGISTER, 0) < 0)
                    perror("EDGE_AGENT_FAILED unregister");
                close(device);
                puts("EDGE_AGENT_PASSED");
                return 0;
            }
        }
        close(fd);
        puts("EDGE_DISCONNECTED holding");
    }
    if (ioctl(device, EMB_IOC_UNREGISTER, 0) < 0)
        perror("EDGE_AGENT_FAILED unregister");
    close(device);
    puts("EDGE_AGENT_FAILED session timeout");
    return 1;
}
