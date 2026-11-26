#define _GNU_SOURCE
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/syscall.h>
#include <unistd.h>

int device_contract_tests(void)
{
    const char *programs[] = {
        "wl-runner", "wl-sensor", "wl-perception", "wl-controller", "wl-background",
    };
    char path[128];
    for (unsigned i = 0; i < sizeof(programs) / sizeof(programs[0]); ++i) {
        snprintf(path, sizeof(path), "/usr/bin/%s", programs[i]);
        if (access(path, X_OK)) {
            perror(path);
            return 1;
        }
    }

    int fd = open("/dev/embodied", O_RDONLY | O_CLOEXEC);
    if (fd < 0) {
        perror("/dev/embodied");
        return 1;
    }
    uint64_t version = 0;
    struct {
        uint64_t version, submissions, bytes, completions;
    } info = {0};
    long version_bytes = syscall(SYS_ioctl, fd, 1, &version);
    long info_bytes = syscall(SYS_ioctl, fd, 2, &info);
    int failed = version_bytes != 8 || info_bytes != 32 || version != 1 || info.version != version;
    if (close(fd))
        failed = 1;
    if (failed) {
        puts("DEVICE_CONTRACT_FAILED ioctl_or_abi_invalid=1");
        return 1;
    }
    puts("DEVICE_CONTRACT_PASSED programs=5 abi_version=1 version_bytes=8 info_bytes=32");
    return 0;
}
