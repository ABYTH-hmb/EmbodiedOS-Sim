/* Optional TCP MSS for a single unprivileged, private QEMU benchmark.
 * libslirp creates a separate host socket, so setting the guest MTU alone
 * does not control segmentation on the failing host leg. No payload access.
 */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <dlfcn.h>
#include <errno.h>
#include <netinet/tcp.h>
#include <stdio.h>
#include <sys/socket.h>
#include <unistd.h>

typedef int (*connect_fn)(int, const struct sockaddr *, socklen_t);

int connect(int fd, const struct sockaddr *addr, socklen_t len)
{
    connect_fn original = (connect_fn)dlsym(RTLD_NEXT, "connect");
    if (!original) {
        errno = ENOSYS;
        return -1;
    }
    if (addr && len >= sizeof(struct sockaddr_in) && addr->sa_family == AF_INET &&
        ((const struct sockaddr_in *)addr)->sin_port == htons(443) &&
        ((const struct sockaddr_in *)addr)->sin_addr.s_addr != htonl(INADDR_LOOPBACK)) {
        int type = 0;
        socklen_t size = sizeof(type);
        if (!getsockopt(fd, SOL_SOCKET, SO_TYPE, &type, &size) && type == SOCK_STREAM) {
            const int limit = 1200;
            int rc = setsockopt(fd, IPPROTO_TCP, TCP_MAXSEG, &limit, sizeof(limit));
            int error = rc ? errno : 0;
            dprintf(STDERR_FILENO, "D2_HTTPS_MSS pid=%ld requested=%d errno=%d\n",
                    (long)getpid(), limit, error);
            if (rc) {
                errno = error;
                return -1;
            }
        }
    }
    return original(fd, addr, len);
}
