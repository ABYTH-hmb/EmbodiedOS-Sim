#define _GNU_SOURCE
#include "transport.h"
#include "cpu_work.h"
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "loads contract line %d: %s\n", __LINE__, #x); return 1; } } while (0)

int loads_contract_tests(void)
{
    struct wl_shared *s = mmap(NULL, sizeof(*s), PROT_READ | PROT_WRITE,
                               MAP_SHARED | MAP_ANONYMOUS, -1, 0);
    CHECK(s != MAP_FAILED);
    struct wl_config cfg = {.frames=1, .slots=2, .period_ns=1000000};
    CHECK(wl_shared_init(s, &cfg, wl_now() + UINT64_C(1000000000)) == 0);
    int data[2];
    CHECK(pipe2(data, O_NONBLOCK | O_CLOEXEC) == 0);
    struct wl_packet packet = {.frame_seq=123, .payload_bytes=WL_PAYLOAD_BYTES};
    memset(packet.payload, 0x5a, sizeof(packet.payload));
    pid_t child = fork();
    CHECK(child >= 0);
    if (!child) {
        close(data[0]);
        if (write(data[1], &packet, 64) != 64)
            _exit(1);
        while (atomic_load(&s->pipe_read_bytes) != 64)
            if (wl_pause(s->deadline_ns)) _exit(2);
        if (write(data[1], (unsigned char *)&packet + 64, sizeof(packet) - 64) != (ssize_t)(sizeof(packet) - 64))
            _exit(3);
        close(data[1]);
        _exit(0);
    }
    close(data[1]);
    struct wl_peer peer = {.shared=s, .data_fd=data[0]};
    struct wl_packet received;
    CHECK(wl_pipe_transfer(&peer, &received, 0) == 0);
    CHECK(received.frame_seq == packet.frame_seq && received.payload_bytes == WL_PAYLOAD_BYTES &&
          memcmp(received.payload, packet.payload, WL_PAYLOAD_BYTES) == 0);
    int status;
    CHECK(waitpid(child, &status, 0) == child && WIFEXITED(status) && WEXITSTATUS(status) == 0);
    CHECK(wl_pipe_transfer(&peer, &received, 0) == -1 && errno == EPIPE);
    close(data[0]);
    CHECK(pipe2(data, O_NONBLOCK | O_CLOEXEC) == 0);
    peer.data_fd = data[0]; s->deadline_ns = wl_now() + UINT64_C(2000000);
    CHECK(wl_pipe_transfer(&peer, &received, 0) == -1 && errno == ETIMEDOUT);
    close(data[0]); close(data[1]);
    _Atomic unsigned stop;
    atomic_init(&stop, 1);
    struct wl_cpu_budget budget = {.target_ns=100000, .stop=&stop};
    struct wl_cpu_result cpu = {0, 1};
    CHECK(wl_run_cpu(&budget, &cpu) == 1);
    CHECK(munmap(s, sizeof(*s)) == 0);
    puts("LOADS_IO_CONTRACT_PASSED");
    return 0;
}
int background_guest_contract(void)
{
    int output[2];
    CHECK(pipe(output) == 0);
    pid_t child = fork();
    CHECK(child >= 0);
    if (!child) {
        close(output[0]);
        if (dup2(output[1], STDOUT_FILENO) < 0)
            _exit(126);
        close(output[1]);
        char *args[] = {"/usr/bin/wl-background", "--cycles", "8", "--work-ns", "100000",
                        "--period-ns", "1000000", "--memory-bytes", "1048576", NULL};
        execv(args[0], args); _exit(127);
    }
    close(output[1]);
    FILE *stream = fdopen(output[0], "r");
    CHECK(stream != NULL);
    char line[512]; int have_summary = 0;
    while (fgets(line, sizeof(line), stream)) {
        fputs(line, stdout);
        unsigned cycles, partial;
        uint64_t memory, cpu;
        int stopped;
        char outcome[16];
        if (sscanf(line, "BACKGROUND_SUMMARY result=%15s cycles=%u partial_cycles=%u memory_bytes=%" SCNu64
                   " cpu_total_ns=%" SCNu64 " stop_requested=%d", outcome, &cycles, &partial,
                   &memory, &cpu, &stopped) == 6) {
            CHECK(!strcmp(outcome, "ok") && cycles == 8 && partial == 0 &&
                  memory == 1048576 && cpu >= UINT64_C(800000) && stopped == 0);
            have_summary = 1;
        }
    }
    CHECK(!ferror(stream)); fclose(stream);
    int status;
    CHECK(waitpid(child, &status, 0) == child && WIFEXITED(status) && WEXITSTATUS(status) == 0);
    CHECK(have_summary);
    puts("BACKGROUND_GUEST_CONTRACT_PASSED");
    return 0;
}

#ifdef WL_CONTRACT_MAIN
int main(void) { return loads_contract_tests(); }
#endif
