#define _GNU_SOURCE

#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

struct thread_sync {
    pthread_mutex_t lock;
    pthread_cond_t ready;
    pthread_cond_t done;
    pid_t tid;
    int should_exit;
};

static int fail(const char *msg)
{
    printf("FAIL: %s: errno=%d (%s)\n", msg, errno, strerror(errno));
    return 1;
}

static pid_t raw_gettid(void)
{
    return (pid_t)syscall(SYS_gettid);
}

static void *worker_main(void *arg)
{
    struct thread_sync *sync = arg;
    pid_t tid = raw_gettid();

    pthread_mutex_lock(&sync->lock);
    sync->tid = tid;
    pthread_cond_signal(&sync->ready);
    while (!sync->should_exit) {
        pthread_cond_wait(&sync->done, &sync->lock);
    }
    pthread_mutex_unlock(&sync->lock);
    return NULL;
}

static int read_status_value(pid_t tid, const char *key)
{
    char path[128];
    snprintf(path, sizeof(path), "/proc/self/task/%ld/status", (long)tid);

    FILE *file = fopen(path, "r");
    if (file == NULL) {
        return -1;
    }

    char line[256];
    int value = -1;
    while (fgets(line, sizeof(line), file) != NULL) {
        if (sscanf(line, "Tgid:\t%d", &value) == 1 && strcmp(key, "Tgid") == 0) {
            fclose(file);
            return value;
        }
        if (sscanf(line, "Pid:\t%d", &value) == 1 && strcmp(key, "Pid") == 0) {
            fclose(file);
            return value;
        }
    }

    fclose(file);
    errno = ENOENT;
    return -1;
}

static int read_proc_diagnostic(const char *path, char *buffer, size_t size)
{
    int fd = (int)syscall(SYS_openat, AT_FDCWD, path, O_RDONLY, 0);
    if (fd < 0)
        return -1;
    ssize_t length = syscall(SYS_read, fd, buffer, size - 1);
    int saved_errno = errno;
    close(fd);
    if (length <= 0) {
        errno = length < 0 ? saved_errno : EIO;
        return -1;
    }
    buffer[length] = '\0';
    return 0;
}

static int check_current_diagnostics(void)
{
    char line[256];
    long number;
    unsigned long registers[8];
    if (read_proc_diagnostic("/proc/self/syscall", line, sizeof(line)) < 0)
        return fail("read /proc/self/syscall");
    if (sscanf(line, "%ld %lx %lx %lx %lx %lx %lx %lx %lx", &number,
               &registers[0], &registers[1], &registers[2], &registers[3], &registers[4],
               &registers[5], &registers[6], &registers[7]) != 9 ||
        number != SYS_read || registers[6] == 0 || registers[7] == 0) {
        printf("FAIL: self syscall does not report read and its register snapshot: %s", line);
        return 1;
    }

    if (read_proc_diagnostic("/proc/self/wchan", line, sizeof(line)) < 0)
        return fail("read /proc/self/wchan");
    if (strcmp(line, "0") != 0) {
        printf("FAIL: a running thread reported a wait channel: %s\n", line);
        return 1;
    }
    return 0;
}

static int check_sleeping_diagnostics(pid_t tid)
{
    char syscall_path[128], wchan_path[128], line[256];
    snprintf(syscall_path, sizeof(syscall_path), "/proc/self/task/%ld/syscall", (long)tid);
    snprintf(wchan_path, sizeof(wchan_path), "/proc/self/task/%ld/wchan", (long)tid);
    struct timespec start, now;
    if (clock_gettime(CLOCK_MONOTONIC, &start) != 0)
        return fail("clock_gettime");
    do {
        long number;
        unsigned long word;
        if (read_proc_diagnostic(syscall_path, line, sizeof(line)) < 0)
            return fail("read sleeping thread syscall");
        if (sscanf(line, "%ld %lx", &number, &word) == 2 && number == SYS_futex && word != 0) {
            if (read_proc_diagnostic(wchan_path, line, sizeof(line)) < 0)
                return fail("read sleeping thread wchan");
            if (strcmp(line, "0") != 0)
                return 0;
        }
        nanosleep(&(struct timespec){.tv_nsec = 1000000}, NULL);
        if (clock_gettime(CLOCK_MONOTONIC, &now) != 0)
            return fail("clock_gettime");
    } while (now.tv_sec - start.tv_sec < 5);
    printf("FAIL: worker never reported the futex syscall with a wait channel\n");
    return 1;
}

static void stop_worker(struct thread_sync *sync, pthread_t worker)
{
    pthread_mutex_lock(&sync->lock);
    sync->should_exit = 1;
    pthread_cond_signal(&sync->done);
    pthread_mutex_unlock(&sync->lock);
    pthread_join(worker, NULL);
}

int main(void)
{
    struct thread_sync sync = {
        .lock = PTHREAD_MUTEX_INITIALIZER,
        .ready = PTHREAD_COND_INITIALIZER,
        .done = PTHREAD_COND_INITIALIZER,
        .tid = 0,
        .should_exit = 0,
    };
    pthread_t worker;

    if (pthread_create(&worker, NULL, worker_main, &sync) != 0) {
        return fail("pthread_create");
    }

    pthread_mutex_lock(&sync.lock);
    while (sync.tid == 0) {
        pthread_cond_wait(&sync.ready, &sync.lock);
    }
    pid_t worker_tid = sync.tid;
    pthread_mutex_unlock(&sync.lock);

    int tgid = read_status_value(worker_tid, "Tgid");
    int pid = read_status_value(worker_tid, "Pid");
    if (tgid < 0 || pid < 0) {
        int saved_errno = errno;
        stop_worker(&sync, worker);
        errno = saved_errno;
        return fail("read /proc/self/task/<tid>/status");
    }

    pid_t process_pid = getpid();
    if (tgid != process_pid) {
        printf("FAIL: expected task status Tgid %ld, got %d\n", (long)process_pid, tgid);
        stop_worker(&sync, worker);
        return 1;
    }
    if (pid != worker_tid) {
        printf("FAIL: expected task status Pid %ld, got %d\n", (long)worker_tid, pid);
        stop_worker(&sync, worker);
        return 1;
    }

    int diagnostic_failure = check_current_diagnostics() || check_sleeping_diagnostics(worker_tid);
    stop_worker(&sync, worker);
    if (diagnostic_failure)
        return 1;

    printf("DONE: 1 pass, 0 fail\n");
    return 0;
}
