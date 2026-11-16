#define _GNU_SOURCE
#include "shared.h"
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
            setenv("WL_TEST_PEER_MODE", mode ? mode : "", 1))
            _exit(121);
        const char *sensor = mode ? "/usr/bin/runner-peer-fixture" : "/usr/bin/wl-sensor";
        if (mode && !strcmp(mode, "missing-exec"))
            sensor = "/usr/bin/wl-intentionally-absent";
        char *args[] = {"/usr/bin/wl-runner", "--sensor", (char *)sensor,
                        "--perception", "/usr/bin/wl-perception", "--timeout-ms", "1000", NULL};
        if (mode && !strcmp(mode, "invalid")) {
            args[6] = "0";
        }
        execv(args[0], args);
        _exit(127);
    }
    close(sentinel);
    close(output[1]);
    if (pid < 0) {
        close(output[0]);
        return 1;
    }
    char text[8192];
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
    unsigned spawned = 0, reaped_count = 0, published = 0, ack = 0;
    uint64_t epoch = 0;
    char outcome[16] = {0};
    unsigned summaries = 0, child_count = 0;
    long child_pids[2] = {0};
    uint64_t ready[2] = {0}, start[2] = {0};
    char *save = NULL;
    for (char *line = strtok_r(text, "\n", &save); line; line = strtok_r(NULL, "\n", &save)) {
        if (!strncmp(line, "RUNNER_SUMMARY ", 15)) {
            ++summaries;
            if (sscanf(line, "RUNNER_SUMMARY result=%15s spawned=%u reaped=%u published=%u ack=%u epoch_ns=%" SCNu64,
                       outcome, &spawned, &reaped_count, &published, &ack, &epoch) != 6)
                failed = 1;
        }
        if (!strncmp(line, "RUNNER_CHILD ", 13)) {
            char role[24];
            long child_pid;
            int child_reaped, exit_code, sig;
            uint64_t ready_ns, start_ns;
            if (sscanf(line, "RUNNER_CHILD role=%23s pid=%ld reaped=%d exit=%d signal=%d ready_ns=%" SCNu64
                       " start_ns=%" SCNu64, role, &child_pid, &child_reaped, &exit_code, &sig,
                       &ready_ns, &start_ns) != 7 || child_count >= 2) {
                failed = 1;
                continue;
            }
            if (child_pid <= 0 || child_reaped != 1 ||
                (success && (exit_code != 0 || sig != 0)))
                failed = 1;
            if (mode && !strcmp(mode, "bad-payload") && !strcmp(role, "perception") &&
                (exit_code != 1 || sig != 0))
                failed = 1;
            if (mode && (!strcmp(mode, "no-ready") || !strcmp(mode, "go-stall")) &&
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
    if (summaries != 1 || spawned != 2 || reaped_count != 2 || child_count != 2 ||
        child_pids[0] == child_pids[1])
        failed = 1;
    if (success) {
        if (strcmp(outcome, "ok") || published != WL_FRAMES || ack != WL_FRAMES)
            failed = 1;
        for (unsigned i = 0; i < 2; ++i)
            if (!ready[i] || ready[i] >= epoch || epoch - ready[i] < WL_START_MARGIN_NS || start[i] < epoch)
                failed = 1;
    } else if (strcmp(outcome, "failed")) {
        failed = 1;
    }
    if (mode && !strcmp(mode, "bad-payload") && (published != 1 || ack != 0))
        failed = 1;
    return failed;
}

int runner_contract_tests(void)
{
    const char *modes[] = {NULL, "delayed-ready", "missing-exec", "early-exit",
                           "go-closed", "no-ready", "go-stall", "bad-payload", "invalid"};
    for (unsigned i = 0; i < sizeof(modes) / sizeof(modes[0]); ++i) {
        const char *name = modes[i] ? modes[i] : "normal";
        printf("RUNNER_CASE_BEGIN %s\n", name);
        fflush(stdout);
        if (check_runner(modes[i], i < 2)) {
            printf("CONTROLLER_TEST_FAILED: runner contract %s\n", name);
            return 1;
        }
        printf("RUNNER_CASE_PASSED %s\n", name);
    }
    puts("RUNNER_TEST_PASSED");
    return 0;
}
