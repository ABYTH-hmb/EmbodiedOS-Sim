#define _GNU_SOURCE
#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

struct expectation {
    uint64_t planned;
    uint64_t period;
    uint64_t work;
    int overloaded;
};

static int check_run(char *const argv[], const struct expectation *expected)
{
    int pipes[2];
    if (pipe(pipes) != 0) {
        perror("controller test pipe");
        return 1;
    }
    pid_t child = fork();
    if (child < 0) {
        perror("controller test fork");
        close(pipes[0]);
        close(pipes[1]);
        return 1;
    }
    if (child == 0) {
        close(pipes[0]);
        if (dup2(pipes[1], STDOUT_FILENO) < 0)
            _exit(126);
        close(pipes[1]);
        execv(argv[0], argv);
        perror("controller test exec");
        _exit(127);
    }
    close(pipes[1]);
    FILE *stream = fdopen(pipes[0], "r");
    if (!stream) {
        perror("controller test fdopen");
        close(pipes[0]);
        (void)waitpid(child, NULL, 0);
        return 1;
    }
    char line[512];
    uint64_t rows = 0, epoch = 0, previous_seq = 0, previous_finish = 0;
    uint64_t cpu_sum = 0, late = 0;
    int have_config = 0, have_header = 0, have_summary = 0, failed = 0, output = 0;
    while (fgets(line, sizeof(line), stream)) {
        ++output;
        fputs(line, stdout);
        line[strcspn(line, "\r\n")] = '\0';
        if (!expected) {
            failed = 1;
            continue;
        }
        if (strncmp(line, "CONTROLLER_CONFIG ", 18) == 0) {
            uint64_t planned, period, deadline, work, mono_resolution, cpu_resolution;
            int policy;
            int n = sscanf(line, "CONTROLLER_CONFIG planned=%" SCNu64
                           " period_ns=%" SCNu64 " deadline_ns=%" SCNu64
                           " work_ns=%" SCNu64 " policy=%d mono_resolution_ns=%" SCNu64
                           " cpu_resolution_ns=%" SCNu64,
                           &planned, &period, &deadline, &work, &policy,
                           &mono_resolution, &cpu_resolution);
            if (have_config || have_header || n != 7 || planned != expected->planned ||
                period != expected->period || deadline != expected->period ||
                work != expected->work || policy != 0)
                failed = 1;
            have_config = 1;
        } else if (strcmp(line, "release_ns,start_ns,finish_ns,exec_ns,job_seq,task_class,mode,drop_flag") == 0) {
            if (!have_config || have_header || have_summary)
                failed = 1;
            have_header = 1;
        } else if (strncmp(line, "CONTROLLER_SUMMARY ", 19) == 0) {
            uint64_t planned, executed, skipped, reported_late, cpu_total, checksum;
            int n = sscanf(line, "CONTROLLER_SUMMARY planned=%" SCNu64
                           " executed=%" SCNu64 " skipped=%" SCNu64 " late=%" SCNu64
                           " cpu_total_ns=%" SCNu64 " checksum=%" SCNu64,
                           &planned, &executed, &skipped, &reported_late, &cpu_total, &checksum);
            if (!have_header || have_summary || n != 6 || rows == 0 ||
                planned != expected->planned || executed != rows ||
                skipped != expected->planned - rows || reported_late != late ||
                cpu_total != cpu_sum)
                failed = 1;
            if (rows > 0 && previous_seq < expected->planned - 1 &&
                previous_finish < epoch + (expected->planned - 1) * expected->period)
                failed = 1;
            if (n == 6 && expected->overloaded && (skipped == 0 || reported_late == 0))
                failed = 1;
            have_summary = 1;
        } else {
            uint64_t release, start, finish, cpu, seq;
            int consumed = 0;
            int n = sscanf(line, "%" SCNu64 ",%" SCNu64 ",%" SCNu64 ",%" SCNu64
                           ",%" SCNu64 ",unmanaged,NA,NA%n",
                           &release, &start, &finish, &cpu, &seq, &consumed);
            if (!have_header || have_summary || n != 5 || consumed == 0 || line[consumed]) {
                failed = 1;
                continue;
            }
            if (rows == 0) {
                epoch = release;
                if (seq != 0)
                    failed = 1;
            } else if (seq <= previous_seq || release <= previous_finish ||
                       release - expected->period > previous_finish) {
                failed = 1;
            }
            if (seq >= expected->planned || release != epoch + seq * expected->period ||
                start < release || finish < start || cpu < expected->work || cpu > finish - start)
                failed = 1;
            late += finish > release + expected->period;
            cpu_sum += cpu;
            previous_seq = seq;
            previous_finish = finish;
            ++rows;
        }
    }
    if (ferror(stream))
        failed = 1;
    fclose(stream);
    int status;
    pid_t waited;
    do {
        waited = waitpid(child, &status, 0);
    } while (waited < 0 && errno == EINTR);
    if (waited != child || !WIFEXITED(status))
        failed = 1;
    else if (expected ? WEXITSTATUS(status) != 0 : WEXITSTATUS(status) != 2)
        failed = 1;
    if (expected && (!have_summary || !have_header || !have_config))
        failed = 1;
    if (!expected && output != 0)
        failed = 1;
    return failed;
}

int runner_contract_tests(void);
int device_contract_tests(void);

int main(void)
{
    char *normal[] = {"/usr/bin/wl-controller", NULL};
    char *overload[] = {"/usr/bin/wl-controller", "--jobs", "12", "--period-ns",
                        "1000000", "--work-ns", "3500000", NULL};
    char *invalid[] = {"/usr/bin/wl-controller", "--jobs", "0", NULL};
    const struct expectation normal_expected = {100, UINT64_C(10000000), UINT64_C(1000000), 0};
    const struct expectation overload_expected = {12, UINT64_C(1000000), UINT64_C(3500000), 1};
    puts("CONTROLLER_CASE_BEGIN normal");
    if (check_run(normal, &normal_expected)) {
        puts("CONTROLLER_TEST_FAILED: normal run contract");
        return 1;
    }
    puts("CONTROLLER_CASE_PASSED normal");
    puts("CONTROLLER_CASE_BEGIN overload");
    if (check_run(overload, &overload_expected)) {
        puts("CONTROLLER_TEST_FAILED: overload accounting contract");
        return 1;
    }
    puts("CONTROLLER_CASE_PASSED overload");
    char *calibration[] = {"/usr/bin/wl-controller", "--jobs", "32", "--period-ns", "20000000", "--work-ns", "5000000", NULL};
    const struct expectation calibration_expected = {32, UINT64_C(20000000), UINT64_C(5000000), 0};
    puts("CONTROLLER_CASE_BEGIN calibration-5ms");
    if (check_run(calibration, &calibration_expected)) {
        puts("CONTROLLER_TEST_FAILED: CPU calibration probe");
        return 1;
    }
    puts("CONTROLLER_CASE_PASSED calibration-5ms");
    char *coarse_calibration[] = {"/usr/bin/wl-controller", "--jobs", "32", "--period-ns", "50000000", "--work-ns", "20000000", NULL};
    const struct expectation coarse_expected = {32, UINT64_C(50000000), UINT64_C(20000000), 0};
    puts("CONTROLLER_CASE_BEGIN calibration-20ms");
    if (check_run(coarse_calibration, &coarse_expected)) {
        puts("CONTROLLER_TEST_FAILED: scaled CPU calibration probe");
        return 1;
    }
    puts("CONTROLLER_CASE_PASSED calibration-20ms");
    if (check_run(invalid, NULL)) {
        puts("CONTROLLER_TEST_FAILED: invalid arguments must fail before sampling");
        return 1;
    }
    puts("CONTROLLER_CASE_PASSED invalid_arguments");
    if (runner_contract_tests())
        return 1;
    if (device_contract_tests()) {
        puts("CONTROLLER_TEST_FAILED: runtime/device contract");
        return 1;
    }
    puts("CONTROLLER_TEST_PASSED");
    return 0;
}
