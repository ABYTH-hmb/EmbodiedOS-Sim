/*
 * Case driver for the guest Edge Agent (P3 12/7 / 12/8 / 12/9).
 *
 * The agent binary installed by apps/starry/embodied-runtime (wl-agent) runs
 * its own bridge-simulator selftest: a forked child acts as the host side of
 * the loopback connection, the parent is the guest agent. This driver only
 * execs it and lets the exit status decide the case result.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <unistd.h>

int main(void)
{
	printf("AGENT_CASE_BEGIN\n");
	fflush(stdout);
	execl("/usr/bin/wl-agent", "wl-agent", "--selftest", "/usr/bin/wl-agent", (char *)NULL);
	printf("AGENT_CASE_EXEC_FAILED path=/usr/bin/wl-agent errno=%d\n", errno);
	return 1;
}
