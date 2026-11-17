#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/syscall.h>
#include <unistd.h>
#ifndef WL_EXPECT_EMBODIED
#define WL_EXPECT_EMBODIED 0
#endif

int g0_contract_tests(void)
{
    const char *programs[] = {"wl-runner", "wl-sensor", "wl-perception", "wl-controller", "wl-background"};
    char path[128];
    for (unsigned i = 0; i < sizeof(programs) / sizeof(programs[0]); ++i) {
        snprintf(path, sizeof(path), "/usr/bin/%s", programs[i]);
        if (access(path, X_OK)) { perror(path); return 1; }
    }
    int fd = open("/dev/embodied", O_RDONLY | O_CLOEXEC);
    if (!WL_EXPECT_EMBODIED) {
        if (fd >= 0) { close(fd); puts("G0_FEATURE_FAILED expected=off device_present=1"); return 1; }
        if (errno != ENOENT) { perror("G0 feature off"); return 1; }
        puts("G0_FEATURE_PASSED state=off device_present=0");
    } else {
        if (fd < 0) { perror("G0 feature on"); return 1; }
        uint64_t version = 0;
        struct { uint64_t version, submissions, bytes, completions; } info = {0};
        long version_bytes = syscall(SYS_ioctl, fd, 1, &version);
        long info_bytes = syscall(SYS_ioctl, fd, 2, &info);
        int failed = version_bytes != 8 || info_bytes != 32 || version != 1 || info.version != version;
        if (close(fd)) failed = 1;
        if (failed) { puts("G0_FEATURE_FAILED expected=on ioctl_or_abi_invalid=1"); return 1; }
        puts("G0_FEATURE_PASSED state=on device_present=1 abi_version=1 version_bytes=8 info_bytes=32");
    }
    puts("G0_ROOTFS_CONTRACT_PASSED programs=5");
    return 0;
}
