#define _GNU_SOURCE
#include "ring.h"
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>


#ifndef WL_SINGLE_CPU_BASELINE
#define WL_SINGLE_CPU_BASELINE 0
#endif

static uint64_t test_now(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts))
        return 0;
    return (uint64_t)ts.tv_sec * UINT64_C(1000000000) + (uint64_t)ts.tv_nsec;
}

static int check_runner(const char *mode, int success)
{
    int output[2];
    if (pipe(output))
        return 1;
    int sentinel = open("/dev/null", O_RDONLY);
    if (sentinel < 0) {
        close(output[0]); close(output[1]);
        return 1;
    }
    pid_t pid = fork();
    if (pid == 0) {
        close(output[0]);
        if (dup2(output[1], STDOUT_FILENO) < 0)
            _exit(120);
        close(output[1]);
        char fd_text[24];
        snprintf(fd_text, sizeof(fd_text), "%d", sentinel);
        if (setenv("WL_TEST_CLOSED_FD", fd_text, 1) ||
            setenv("WL_TEST_REAL_SENSOR", "/usr/bin/wl-sensor", 1) ||
            setenv("WL_TEST_PEER_MODE", mode && !strcmp(mode, "background-timeout") ? "go-stall" : mode ? mode : "", 1))
            _exit(121);
        int baseline = mode && !strncmp(mode, "baseline-", 9);
        int loaded = (mode && !strncmp(mode, "loaded-", 7)) || baseline;
        int pipe_mode = mode && (!strcmp(mode, "pipe") || !strcmp(mode, "pipe-slow") || !strcmp(mode, "loaded-pipe"));
        int stream_case = mode && (!strcmp(mode, "slow") || !strcmp(mode, "wrap") || loaded || pipe_mode);
        const char *sensor = mode && !stream_case ? "/usr/bin/runner-peer-fixture" : "/usr/bin/wl-sensor";
        if (mode && !strcmp(mode, "missing-exec"))
            sensor = "/usr/bin/wl-intentionally-absent";
        char *args[32] = {"/usr/bin/wl-runner", "--sensor", (char *)sensor,
                        "--perception", "/usr/bin/wl-perception", "--timeout-ms", "1000"};
        unsigned count = 7;
        if (mode && (!strcmp(mode, "slow") || !strcmp(mode, "pipe-slow"))) {
            args[count++] = "--consumer-delay-ns"; args[count++] = "10000000";
        }
        if (mode && !strcmp(mode, "wrap")) {
            args[count++] = "--cursor-start"; args[count++] = "18446744073709551612";
        }
        if (pipe_mode) {
            args[count++] = "--transport"; args[count++] = "pipe";
        }
        if (loaded) {
            args[6] = "3000";
            args[count++] = "--controller"; args[count++] = "/usr/bin/wl-controller";
            args[count++] = "--background"; args[count++] = "/usr/bin/wl-background";
        }
        if (baseline) {
            args[count++] = "--baseline"; args[count++] = (char *)(mode + 9);
            args[count++] = "--cpu"; args[count++] = "0";
            args[count++] = "--runtime-hi-ns"; args[count++] = "2000000";
        }
        if (mode && !strcmp(mode, "background-timeout")) {
            args[6] = "300";
            args[count++] = "--background"; args[count++] = "/usr/bin/wl-background";
        }
        if (mode && !strcmp(mode, "invalid"))
            args[6] = "0";
        args[count] = NULL;
        execv(args[0], args);
        _exit(127);
    }
    close(sentinel);
    close(output[1]);
    if (pid < 0) {
        close(output[0]);
        return 1;
    }
    char text[65536];
    size_t used = 0;
    uint64_t deadline = test_now() + UINT64_C(5000000000);
    int failed = 0, eof = 0, status = 0, reaped = 0;
    while (!eof || !reaped) {
        struct pollfd pfd = {eof ? -1 : output[0], POLLIN, 0};
        int result = poll(&pfd, 1, 10);
        if (result < 0 && errno != EINTR) {
            failed = 1;
            break;
        }
        if (result > 0) {
            if (used == sizeof(text) - 1) {
                failed = 1;
                break;
            }
            ssize_t n = read(output[0], text + used, sizeof(text) - 1 - used);
            if (n > 0)
                used += (size_t)n;
            else if (n == 0)
                eof = 1;
            else if (errno != EINTR) {
                failed = 1;
                break;
            }
        }
        if (!reaped) {
            pid_t waited = waitpid(pid, &status, WNOHANG);
            if (waited < 0 && errno != EINTR) {
                failed = 1;
                break;
            }
            reaped = waited == pid;
        }
        uint64_t now = test_now();
        if (!now || now >= deadline) {
            failed = 1;
            break;
        }
    }
    close(output[0]);
    if (!reaped) {
        (void)kill(pid, SIGKILL);
        /* The surrounding system namespace runner is the final timeout guard. */
        while (waitpid(pid, &status, 0) < 0 && errno == EINTR) {}
        failed = 1;
    }
    text[used] = '\0';
    fputs(text, stdout);
    if (!WIFEXITED(status) || (success ? WEXITSTATUS(status) != 0 : WEXITSTATUS(status) == 0))
        failed = 1;
    if (mode && !strcmp(mode, "invalid"))
        return failed || WEXITSTATUS(status) != 2 || strstr(text, "RUNNER_CHILD") || strstr(text, "RUNNER_OK");
    if ((strstr(text, "RUNNER_OK\n") != NULL) != success)
        failed = 1;
    unsigned spawned = 0, reaped_count = 0, planned = 0, dropped = 0;
    uint64_t published = 0, ack = 0, deadline_ns = 0;
    uint64_t epoch = 0;
    char outcome[16] = {0};
    unsigned summaries = 0, child_count = 0, native_count = 0, native_seen = 0;
    long child_pids[WL_MAX_PEERS] = {0};
    uint64_t ready[WL_MAX_PEERS] = {0}, start[WL_MAX_PEERS] = {0};
    const char *summary = strstr(text, "RUNNER_SUMMARY ");
    if (!summary || sscanf(summary, "RUNNER_SUMMARY result=%15s spawned=%u reaped=%u published=%" SCNu64
        " ack=%" SCNu64 " epoch_ns=%" SCNu64 " planned=%u dropped_full=%u deadline_ns=%" SCNu64,
        outcome, &spawned, &reaped_count, &published, &ack, &epoch, &planned, &dropped, &deadline_ns) != 9)
        return 1;
    unsigned frame_rows = 0, consumed_rows = 0, dropped_rows = 0;
    int in_csv = 0, have_header = 0, csv_blocks = 0, csv_ended = 0;
    char *save = NULL;
    for (char *line = strtok_r(text, "\n", &save); line; line = strtok_r(NULL, "\n", &save)) {
        if (!strncmp(line, "RUNNER_SUMMARY ", 15))
            ++summaries;
        if (!strcmp(line, "FRAME_CSV_V1_BEGIN")) {
            ++csv_blocks; in_csv = 1;
            continue;
        }
        if (!strcmp(line, "FRAME_CSV_V1_END")) {
            if (!in_csv || !have_header)
                failed = 1;
            in_csv = 0; ++csv_ended;
            continue;
        }
        if (in_csv) {
            if (!have_header) {
                if (strcmp(line, "frame_seq,release_ns,sample_ns,publish_ns,consume_start_ns,consume_finish_ns,payload_bytes,crc32,status,drop_reason"))
                    failed = 1;
                have_header = 1;
                continue;
            }
            unsigned seq, bytes;
            uint64_t release, sample, publish, consume_start, finish;
            uint32_t crc;
            int end = 0;
            if (sscanf(line, "%u,%" SCNu64 ",%" SCNu64 ",NA,NA,NA,%u,NA,dropped,full%n",
                       &seq, &release, &sample, &bytes, &end) == 4 && end && !line[end]) {
                ++dropped_rows;
            } else {
                end = 0;
                if (sscanf(line, "%u,%" SCNu64 ",%" SCNu64 ",%" SCNu64 ",%" SCNu64 ",%" SCNu64
                    ",%u,%" SCNu32 ",consumed,NA%n", &seq, &release, &sample, &publish,
                    &consume_start, &finish, &bytes, &crc, &end) != 8 || !end || line[end]) {
                    failed = 1;
                    continue;
                }
                if (publish < sample || consume_start < publish || finish < consume_start || finish >= deadline_ns)
                    failed = 1;
                unsigned char payload[WL_PAYLOAD_BYTES];
                for (unsigned i = 0; i < WL_PAYLOAD_BYTES; ++i)
                    payload[i] = wl_payload_byte(seq, i);
                if (crc != wl_crc32(payload, WL_PAYLOAD_BYTES))
                    failed = 1;
                ++consumed_rows;
            }
            if (seq != frame_rows || bytes != WL_PAYLOAD_BYTES || release != epoch + (uint64_t)seq * UINT64_C(1000000) ||
                sample < release || sample >= deadline_ns)
                failed = 1;
            ++frame_rows;
        }
        if (!strncmp(line, "RUNNER_SCHED ", 13)) {
            char role[24];
            unsigned policy, cpu, affinity_count;
            uint64_t runtime, native_deadline, period;
            if (sscanf(line, "RUNNER_SCHED role=%23s policy=%u cpu=%u affinity_count=%u runtime_ns=%" SCNu64
                       " deadline_ns=%" SCNu64 " period_ns=%" SCNu64,
                       role, &policy, &cpu, &affinity_count, &runtime, &native_deadline, &period) != 7)
                return 1;
            unsigned id = 4;
            for (unsigned i = 0; i < 4; ++i)
                if (!strcmp(role, (const char *[]) {"sensor", "perception", "controller", "background"}[i])) id = i;
            if (id >= 4 || (native_seen & (1u << id))) return 1;
            native_seen |= 1u << id;
            unsigned expected = mode && !strcmp(mode, "baseline-B") && (id == 1 || id == 2) ? 6 : 0;
            if (cpu || affinity_count != 1 || policy != expected ||
                (expected == 6 && (runtime != 2000000 || native_deadline != 10000000 || period != 10000000)))
                failed = 1;
            ++native_count;
        }
        if (!strncmp(line, "RUNNER_CHILD ", 13)) {
            char role[24];
            long child_pid;
            int child_reaped, exit_code, sig;
            uint64_t ready_ns, start_ns;
            if (sscanf(line, "RUNNER_CHILD role=%23s pid=%ld reaped=%d exit=%d signal=%d ready_ns=%" SCNu64
                       " start_ns=%" SCNu64, role, &child_pid, &child_reaped, &exit_code, &sig,
                       &ready_ns, &start_ns) != 7 || child_count >= WL_MAX_PEERS) {
                failed = 1;
                continue;
            }
            if (child_pid <= 0 || child_reaped != 1 ||
                (success && (exit_code != 0 || sig != 0)))
                failed = 1;
            if (mode && !strcmp(mode, "bad-payload") && !strcmp(role, "perception") &&
                (exit_code != 1 || sig != 0))
                failed = 1;
            if (mode && (!strcmp(mode, "no-ready") || !strcmp(mode, "go-stall") || !strcmp(mode, "background-timeout")) &&
                !strcmp(role, "sensor") && sig != SIGKILL)
                failed = 1;
            if (kill((pid_t)child_pid, 0) == 0 || errno != ESRCH)
                failed = 1;
            child_pids[child_count] = child_pid;
            ready[child_count] = ready_ns;
            start[child_count] = start_ns;
            ++child_count;
        }
    }
    unsigned expected_children = mode && (!strncmp(mode, "loaded-", 7) || !strncmp(mode, "baseline-", 9)) ? 4 :
                                 mode && !strcmp(mode, "background-timeout") ? 3 : 2;
    if (summaries != 1 || spawned != expected_children || reaped_count != expected_children || child_count != expected_children)
        failed = 1;
    if (success && mode && !strncmp(mode, "baseline-", 9) && (native_count != 4 || native_seen != 15))
        failed = 1;
    if (success) {
        if (strcmp(outcome, "ok") || !published || published != ack || planned != WL_FRAMES ||
            published + dropped != planned || frame_rows != planned || consumed_rows != published ||
            dropped_rows != dropped || csv_blocks != 1 || csv_ended != 1 || in_csv)
            failed = 1;
        for (unsigned i = 0; i < expected_children; ++i)
            if (!ready[i] || ready[i] >= epoch || epoch - ready[i] < WL_START_MARGIN_NS || start[i] < epoch)
                failed = 1;
    } else if (mode && !strcmp(mode, "baseline-B") && !WL_SINGLE_CPU_BASELINE) {
        if (strcmp(outcome, "failed") || epoch || native_count || frame_rows || csv_blocks)
            failed = 1;
        for (unsigned i = 0; i < child_count; ++i)
            if (start[i]) failed = 1;
        if (!failed) puts("NATIVE_ADMISSION_REJECTION_PASSED before_go=1 reaped=4");
    } else if (strcmp(outcome, "failed")) {
        failed = 1;
    }
    if (mode && !strcmp(mode, "bad-payload") && (published < 1 || ack != 0))
        failed = 1;
    for (unsigned i = 0; i < child_count; ++i)
        for (unsigned j = 0; j < i; ++j)
            if (child_pids[i] == child_pids[j])
                failed = 1;
    return failed;
}

int loads_contract_tests(void);
int background_guest_contract(void);
int ring_contract_tests(void);

int runner_contract_tests(void)
{
    if (ring_contract_tests()) {
        puts("CONTROLLER_TEST_FAILED: ring contract");
        return 1;
    }
    if (loads_contract_tests() || background_guest_contract()) {
        puts("CONTROLLER_TEST_FAILED: load boundaries");
        return 1;
    }
    const char *modes[] = {NULL, "delayed-ready", "missing-exec", "early-exit",
                           "go-closed", "no-ready", "go-stall", "bad-payload", "invalid", "slow", "wrap", "pipe", "pipe-slow", "loaded-shm", "loaded-pipe", "background-timeout", "baseline-A", "baseline-B"};
    for (unsigned i = 0; i < sizeof(modes) / sizeof(modes[0]); ++i) {
        const char *name = modes[i] ? modes[i] : "normal";
        printf("RUNNER_CASE_BEGIN %s\n", name);
        fflush(stdout);
        int success = i < 2 || (i >= 9 && strcmp(name, "background-timeout"));
        if (!strcmp(name, "baseline-B") && !WL_SINGLE_CPU_BASELINE)
            success = 0;
        if (check_runner(modes[i], success)) {
            printf("CONTROLLER_TEST_FAILED: runner contract %s\n", name);
            return 1;
        }
        printf("RUNNER_CASE_PASSED %s\n", name);
    }
    puts("RUNNER_TEST_PASSED");
    return 0;
}
