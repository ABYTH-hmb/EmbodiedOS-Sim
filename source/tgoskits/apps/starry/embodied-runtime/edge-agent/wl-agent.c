/*
 * wl-agent: guest Edge Agent (12/7) + bridge simulator (12/8) + fault state
 * machine (12/9) for the EmbodiedOS-Sim StarryOS test suite.
 *
 * Modes:
 *   wl-agent --selftest        fork a simulator child, run the agent in the
 *                              parent, exchange frames over 127.0.0.1, assert
 *                              whitelist / range / TTL / dedupe / hold /
 *                              reconnect semantics, print AGT_* lines.
 *   wl-agent --listen PORT     act as the host-side bridge simulator.
 *   wl-agent --connect PORT    act as the guest-side edge agent.
 *   wl-agent --script MODE     internal: the simulator script.
 *
 * Wire format (matches tools/bridge/PROTOCOL.md): big-endian u32 length
 * followed by 1..512 bytes of ASCII JSON.
 */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <netinet/in.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define AGT_VERSION 1u
#define AGT_MAX_FRAME 512u
#define AGT_MAX_TASKS 8
#define AGT_REPORT_CAP 192

enum agt_state {
	AGT_IDLE = 0,
	AGT_ACCEPTED = 1,
	AGT_RUNNING = 2,
	AGT_COMPLETED = 3,
	AGT_HELD = 4,
	AGT_REJECTED = 5,
};

static const char *state_name(int st)
{
	switch (st) {
	case AGT_ACCEPTED:
		return "accepted";
	case AGT_RUNNING:
		return "running";
	case AGT_COMPLETED:
		return "completed";
	case AGT_HELD:
		return "held";
	case AGT_REJECTED:
		return "rejected";
	default:
		return "idle";
	}
}

static int64_t now_ms(void)
{
	struct timespec ts;

	if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0)
		return 0;
	return (int64_t)ts.tv_sec * 1000 + (int64_t)(ts.tv_nsec / 1000000);
}

/* ---------------- tiny JSON helpers (subset, no allocation) ---------------- */

static const char *find_key(const char *json, const char *key)
{
	char pat[64];
	size_t n = strlen(key);
	const char *p;

	if (n + 4 > sizeof(pat))
		return NULL;
	pat[0] = '"';
	memcpy(pat + 1, key, n);
	pat[n + 1] = '"';
	pat[n + 2] = '\0';
	p = strstr(json, pat);
	if (p == NULL)
		return NULL;
	p += n + 2;
	while (*p == ' ')
		p++;
	if (*p != ':')
		return NULL;
	p++;
	while (*p == ' ')
		p++;
	return p;
}

static int json_str(const char *json, const char *key, char *out, size_t cap)
{
	const char *p = find_key(json, key);
	size_t i = 0;

	if (p == NULL || *p != '"' || cap == 0)
		return -1;
	p++;
	while (*p != '\0' && *p != '"' && i + 1 < cap)
		out[i++] = *p++;
	out[i] = '\0';
	return (*p == '"') ? 0 : -1;
}

static int json_i64(const char *json, const char *key, int64_t *out)
{
	const char *p = find_key(json, key);
	char *end = NULL;
	long long v;

	if (p == NULL)
		return -1;
	errno = 0;
	v = strtoll(p, &end, 10);
	if (end == p || errno != 0)
		return -1;
	*out = (int64_t)v;
	return 0;
}

/* ---------------- framing ---------------- */

static int send_all(int fd, const void *buf, size_t len)
{
	const unsigned char *p = buf;
	size_t done = 0;

	while (done < len) {
		ssize_t n = send(fd, p + done, len - done, 0);
		if (n < 0) {
			if (errno == EINTR)
				continue;
			return -1;
		}
		if (n == 0)
			return -1;
		done += (size_t)n;
	}
	return 0;
}

static int recv_all(int fd, void *buf, size_t len)
{
	unsigned char *p = buf;
	size_t done = 0;

	while (done < len) {
		ssize_t n = recv(fd, p + done, len - done, 0);
		if (n < 0) {
			if (errno == EINTR)
				continue;
			return -1;
		}
		if (n == 0)
			return -1;
		done += (size_t)n;
	}
	return 0;
}

static int send_frame(int fd, const char *json)
{
	unsigned char hdr[4];
	size_t len = strlen(json);
	uint32_t be;

	if (len == 0 || len > AGT_MAX_FRAME)
		return -1;
	be = htonl((uint32_t)len);
	memcpy(hdr, &be, 4);
	if (send_all(fd, hdr, 4) != 0)
		return -1;
	return send_all(fd, json, len);
}

static int recv_frame(int fd, char *out, size_t cap)
{
	unsigned char hdr[4];
	uint32_t be = 0;
	size_t len;

	if (recv_all(fd, hdr, 4) != 0)
		return -1;
	memcpy(&be, hdr, 4);
	len = ntohl(be);
	if (len == 0 || len > AGT_MAX_FRAME || len + 1 > cap)
		return -1;
	if (recv_all(fd, out, len) != 0)
		return -1;
	out[len] = '\0';
	return (int)len;
}

/* ---------------- agent state machine ---------------- */

struct agt_task {
	char task_id[40];
	int64_t last_seq;
	int state;
	char detail[48];
	char last_report[AGT_REPORT_CAP];
};

struct agt_agent {
	struct agt_task tasks[AGT_MAX_TASKS];
	uint64_t accepted;
	uint64_t rejected;
	uint64_t duplicates;
	uint64_t expired;
	uint64_t connects;
};

struct agt_action {
	const char *name;
	const char *arg;
	int64_t min;
	int64_t max;
};

static const struct agt_action agt_actions[] = {
	{ "move_target", "distance_mm", 0, 125 },
	{ "turn_yaw", "yaw_mrad", -160, 160 },
	{ "move_joint", "delta_mrad", -75, 75 },
	{ "move_gripper", "width_mm", 0, 15 },
	{ "hold", NULL, 0, 0 },
	{ "finish", NULL, 0, 0 },
	{ "cancel", NULL, 0, 0 },
};

static struct agt_task *task_lookup(struct agt_agent *a, const char *id)
{
	int i;

	for (i = 0; i < AGT_MAX_TASKS; i++) {
		if (a->tasks[i].state != AGT_IDLE && strcmp(a->tasks[i].task_id, id) == 0)
			return &a->tasks[i];
	}
	return NULL;
}

static struct agt_task *task_alloc(struct agt_agent *a, const char *id)
{
	int i;

	for (i = 0; i < AGT_MAX_TASKS; i++) {
		if (a->tasks[i].state == AGT_IDLE) {
			memset(&a->tasks[i], 0, sizeof(a->tasks[i]));
			snprintf(a->tasks[i].task_id, sizeof(a->tasks[i].task_id), "%s", id);
			a->tasks[i].last_seq = -1;
			a->tasks[i].state = AGT_ACCEPTED;
			return &a->tasks[i];
		}
	}
	return NULL;
}

/* Build the reply for one request. Returns 0 on success (a reply exists). */
static int agent_handle(struct agt_agent *a, const char *req, char *reply, size_t cap,
			const char **status_out)
{
	char action[32];
	char task_id[40];
	char detail[48] = "";
	int64_t seq = -1;
	int64_t ttl = -1;
	int64_t arg = 0;
	int64_t recv_ms = now_ms();
	int i;
	struct agt_task *t = NULL;
	int state = AGT_REJECTED;

	if (json_str(req, "version", detail, sizeof(detail)) == 0) {
		/* ignore: version is advisory in this protocol */
	}
	if (json_str(req, "action", action, sizeof(action)) != 0) {
		a->rejected++;
		snprintf(reply, cap,
			 "{\"version\":1,\"status\":\"rejected\",\"detail\":\"no-action\"}");
		*status_out = "rejected";
		return 0;
	}
	if (json_str(req, "task_id", task_id, sizeof(task_id)) != 0) {
		a->rejected++;
		snprintf(reply, cap,
			 "{\"version\":1,\"status\":\"rejected\",\"detail\":\"no-task-id\"}");
		*status_out = "rejected";
		return 0;
	}
	(void)json_i64(req, "sequence", &seq);
	(void)json_i64(req, "ttl_ms", &ttl);

	t = task_lookup(a, task_id);
	if (t != NULL && seq >= 0 && seq == t->last_seq) {
		/* idempotent replay: return the cached report, never re-execute */
		a->duplicates++;
		snprintf(reply, cap, "%s", t->last_report);
		*status_out = state_name(t->state);
		return 0;
	}

	/* whitelist */
	{
		int known = 0;
		int idx = -1;

		for (i = 0; i < (int)(sizeof(agt_actions) / sizeof(agt_actions[0])); i++) {
			if (strcmp(agt_actions[i].name, action) == 0) {
				known = 1;
				idx = i;
				break;
			}
		}
		if (!known) {
			a->rejected++;
			state = AGT_REJECTED;
			snprintf(detail, sizeof(detail), "unknown-action");
			goto reply;
		}
		/* range check */
		if (agt_actions[idx].arg != NULL) {
			if (json_i64(req, agt_actions[idx].arg, &arg) != 0) {
				a->rejected++;
				state = AGT_REJECTED;
				snprintf(detail, sizeof(detail), "missing-arg");
				goto reply;
			}
			if (arg < agt_actions[idx].min || arg > agt_actions[idx].max) {
				a->rejected++;
				state = AGT_REJECTED;
				snprintf(detail, sizeof(detail), "out-of-range");
				goto reply;
			}
		} else {
			arg = 0;
		}
	}

	/* TTL: the request carries a relative budget; work costs 2 ms. An
	 * expired request must not be executed (12/9 acceptance). */
	if (ttl >= 0 && ttl < 2 + (now_ms() - recv_ms)) {
		a->expired++;
		state = AGT_REJECTED;
		snprintf(detail, sizeof(detail), "ttl-expired");
		goto reply;
	}

	if (t == NULL) {
		t = task_alloc(a, task_id);
		if (t == NULL) {
			a->rejected++;
			state = AGT_REJECTED;
			snprintf(detail, sizeof(detail), "task-table-full");
			goto reply;
		}
	} else if (t->state == AGT_COMPLETED) {
		a->rejected++;
		state = AGT_REJECTED;
		snprintf(detail, sizeof(detail), "already-completed");
		goto reply;
	} else if (strcmp(action, "cancel") != 0 && t->state == AGT_HELD) {
		a->rejected++;
		state = AGT_REJECTED;
		snprintf(detail, sizeof(detail), "task-held");
		goto reply;
	}

	/* execute (the "work" is a short deterministic busy wait of 2 ms) */
	{
		int64_t deadline = now_ms() + 2;

		while (now_ms() < deadline)
			;
	}

	if (strcmp(action, "hold") == 0) {
		state = AGT_HELD;
		snprintf(detail, sizeof(detail), "held");
	} else if (strcmp(action, "cancel") == 0) {
		state = AGT_HELD;
		snprintf(detail, sizeof(detail), "cancelled");
	} else if (strcmp(action, "finish") == 0) {
		state = AGT_COMPLETED;
		snprintf(detail, sizeof(detail), "completed");
	} else {
		state = AGT_RUNNING;
		snprintf(detail, sizeof(detail), "executed");
		a->accepted++;
	}

reply:
	if (t != NULL) {
		t->state = state;
		t->last_seq = seq;
		snprintf(t->detail, sizeof(t->detail), "%s", detail);
		snprintf(t->last_report, sizeof(t->last_report),
			 "{\"version\":1,\"task_id\":\"%s\",\"sequence\":%lld,\"status\":\"%s\",\"detail\":\"%s\"}",
			 t->task_id, (long long)seq, state_name(state), detail);
		snprintf(reply, cap, "%s", t->last_report);
	} else {
		snprintf(reply, cap,
			 "{\"version\":1,\"task_id\":\"%s\",\"sequence\":%lld,\"status\":\"%s\",\"detail\":\"%s\"}",
			 task_id, (long long)seq, state_name(state), detail);
	}
	*status_out = state_name(state);
	return 0;
}

/* ---------------- sockets ---------------- */

static int listen_on(uint16_t port)
{
	int fd = socket(AF_INET, SOCK_STREAM, 0);
	int one = 1;
	struct sockaddr_in addr;

	if (fd < 0)
		return -1;
	(void)setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
	memset(&addr, 0, sizeof(addr));
	addr.sin_family = AF_INET;
	addr.sin_port = htons(port);
	addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
	if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) != 0 ||
	    listen(fd, 4) != 0) {
		close(fd);
		return -1;
	}
	return fd;
}

static int connect_to(uint16_t port, int attempts)
{
	struct sockaddr_in addr;
	int i;

	memset(&addr, 0, sizeof(addr));
	addr.sin_family = AF_INET;
	addr.sin_port = htons(port);
	addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
	for (i = 0; i < attempts; i++) {
		int fd = socket(AF_INET, SOCK_STREAM, 0);

		if (fd < 0)
			return -1;
		if (connect(fd, (struct sockaddr *)&addr, sizeof(addr)) == 0)
			return fd;
		close(fd);
		{
			struct timespec ts = { 0, 5 * 1000 * 1000 };

			nanosleep(&ts, NULL);
		}
	}
	return -1;
}

/* ---------------- agent loop ---------------- */

static int run_agent(uint16_t port, int max_frames)
{
	struct agt_agent agent;
	int handled = 0;
	int lfd = listen_on(port);
	int cfd;
	char req[AGT_MAX_FRAME + 1];
	char reply[AGT_MAX_FRAME + 1];

	if (lfd < 0) {
		printf("AGT_LISTEN_FAILED errno=%d\n", errno);
		return 1;
	}
	memset(&agent, 0, sizeof(agent));
	printf("AGT_LISTEN port=%u ok=1\n", (unsigned)port);
	fflush(stdout);
	while (handled < max_frames) {
		int n;

		cfd = accept(lfd, NULL, NULL);
		if (cfd < 0) {
			if (errno == EINTR)
				continue;
			printf("AGT_ACCEPT_FAILED errno=%d\n", errno);
			close(lfd);
			return 1;
		}
		agent.connects++;
		printf("AGT_CONNECT n=%llu\n", (unsigned long long)agent.connects);
		fflush(stdout);
		while ((n = recv_frame(cfd, req, sizeof(req))) > 0) {
			const char *status = "idle";

			handled++;
			agent_handle(&agent, req, reply, sizeof(reply), &status);
			printf("AGT_REQ n=%d status=%s\n", handled, status);
			fflush(stdout);
			if (send_frame(cfd, reply) != 0) {
				printf("AGT_SEND_FAILED errno=%d\n", errno);
				break;
			}
			if (handled >= max_frames)
				break;
		}
		close(cfd);
		printf("AGT_DISCONNECT handled=%d\n", handled);
		fflush(stdout);
	}
	close(lfd);
	printf("AGT_SUMMARY accepted=%llu rejected=%llu duplicates=%llu expired=%llu handled=%d connects=%llu\n",
	       (unsigned long long)agent.accepted, (unsigned long long)agent.rejected,
	       (unsigned long long)agent.duplicates, (unsigned long long)agent.expired,
	       handled, (unsigned long long)agent.connects);
	fflush(stdout);
	return 0;
}

/* ---------------- simulator (host side of the loop, 12/8) ---------------- */

static int sim_request(int fd, const char *json, char *reply, size_t cap)
{
	char buf[AGT_MAX_FRAME + 1];
	int n;

	if (send_frame(fd, json) != 0)
		return -1;
	n = recv_frame(fd, buf, sizeof(buf));
	if (n <= 0)
		return -1;
	snprintf(reply, cap, "%s", buf);
	return 0;
}

static int expect_status(const char *label, const char *reply, const char *want)
{
	char status[32] = "";

	if (json_str(reply, "status", status, sizeof(status)) != 0) {
		printf("AGT_FAIL label=%s reason=no-status reply=%s\n", label, reply);
		fflush(stdout);
		return -1;
	}
	if (strcmp(status, want) != 0) {
		printf("AGT_FAIL label=%s want=%s got=%s reply=%s\n", label, want, status, reply);
		fflush(stdout);
		return -1;
	}
	printf("AGT_OK label=%s status=%s\n", label, status);
	fflush(stdout);
	return 0;
}

static int sim_run(uint16_t port)
{
	int fd = -1;
	char reply[AGT_MAX_FRAME + 1];
	int fail = 0;

	fd = connect_to(port, 400);
	if (fd < 0) {
		printf("AGT_SIM_CONNECT_FAILED port=%u errno=%d\n", (unsigned)port, errno);
		return 1;
	}
	printf("AGT_SIM_CONNECTED port=%u\n", (unsigned)port);
	fflush(stdout);

	/* 1) accepted + executed */
	if (sim_request(fd,
			"{\"version\":1,\"task_id\":\"t1\",\"sequence\":1,\"action\":\"move_target\","
			"\"arguments\":{\"distance_mm\":100},\"ttl_ms\":500}",
			reply, sizeof(reply)) != 0 ||
	    expect_status("accept-move_target", reply, "running") != 0)
		fail++;
	/* 2) duplicate sequence must return the cached report, not execute again */
	if (sim_request(fd,
			"{\"version\":1,\"task_id\":\"t1\",\"sequence\":1,\"action\":\"move_target\","
			"\"arguments\":{\"distance_mm\":100},\"ttl_ms\":500}",
			reply, sizeof(reply)) != 0 ||
	    expect_status("dedupe-sequence", reply, "running") != 0)
		fail++;
	/* 3) out of range */
	if (sim_request(fd,
			"{\"version\":1,\"task_id\":\"t1\",\"sequence\":2,\"action\":\"move_target\","
			"\"arguments\":{\"distance_mm\":200},\"ttl_ms\":500}",
			reply, sizeof(reply)) != 0 ||
	    expect_status("range-reject", reply, "rejected") != 0)
		fail++;
	/* 4) whitelist */
	if (sim_request(fd,
			"{\"version\":1,\"task_id\":\"t1\",\"sequence\":3,\"action\":\"explode\","
			"\"ttl_ms\":500}",
			reply, sizeof(reply)) != 0 ||
	    expect_status("whitelist-reject", reply, "rejected") != 0)
		fail++;
	/* 5) expired TTL */
	if (sim_request(fd,
			"{\"version\":1,\"task_id\":\"t2\",\"sequence\":1,\"action\":\"move_gripper\","
			"\"arguments\":{\"width_mm\":10},\"ttl_ms\":1}",
			reply, sizeof(reply)) != 0 ||
	    expect_status("ttl-expired", reply, "rejected") != 0)
		fail++;
	/* 6) hold then normal action is refused while held */
	if (sim_request(fd,
			"{\"version\":1,\"task_id\":\"t2\",\"sequence\":2,\"action\":\"hold\",\"ttl_ms\":500}",
			reply, sizeof(reply)) != 0 ||
	    expect_status("hold", reply, "held") != 0)
		fail++;
	if (sim_request(fd,
			"{\"version\":1,\"task_id\":\"t2\",\"sequence\":3,\"action\":\"move_gripper\","
			"\"arguments\":{\"width_mm\":10},\"ttl_ms\":500}",
			reply, sizeof(reply)) != 0 ||
	    expect_status("held-refuse", reply, "rejected") != 0)
		fail++;
	/* 7) finish */
	if (sim_request(fd,
			"{\"version\":1,\"task_id\":\"t3\",\"sequence\":1,\"action\":\"turn_yaw\","
			"\"arguments\":{\"yaw_mrad\":-120},\"ttl_ms\":500}",
			reply, sizeof(reply)) != 0 ||
	    expect_status("accept-turn_yaw", reply, "running") != 0)
		fail++;
	if (sim_request(fd,
			"{\"version\":1,\"task_id\":\"t3\",\"sequence\":2,\"action\":\"finish\",\"ttl_ms\":500}",
			reply, sizeof(reply)) != 0 ||
	    expect_status("finish", reply, "completed") != 0)
		fail++;
	/* 8) disconnect, reconnect: the completed state must survive (12/9) */
	close(fd);
	printf("AGT_SIM_RECONNECT\n");
	fflush(stdout);
	fd = connect_to(port, 400);
	if (fd < 0) {
		printf("AGT_SIM_RECONNECT_FAILED errno=%d\n", errno);
		return 1;
	}
	if (sim_request(fd,
			"{\"version\":1,\"task_id\":\"t3\",\"sequence\":2,\"action\":\"finish\",\"ttl_ms\":500}",
			reply, sizeof(reply)) != 0 ||
	    expect_status("reconnect-state", reply, "completed") != 0)
		fail++;
	/* 9) completed task refuses further work */
	if (sim_request(fd,
			"{\"version\":1,\"task_id\":\"t3\",\"sequence\":3,\"action\":\"move_joint\","
			"\"arguments\":{\"delta_mrad\":10},\"ttl_ms\":500}",
			reply, sizeof(reply)) != 0 ||
	    expect_status("completed-refuse", reply, "rejected") != 0)
		fail++;
	/* 10) cancel leaves the task held */
	if (sim_request(fd,
			"{\"version\":1,\"task_id\":\"t4\",\"sequence\":1,\"action\":\"move_target\","
			"\"arguments\":{\"distance_mm\":50},\"ttl_ms\":500}",
			reply, sizeof(reply)) != 0 ||
	    expect_status("accept-before-cancel", reply, "running") != 0)
		fail++;
	if (sim_request(fd,
			"{\"version\":1,\"task_id\":\"t4\",\"sequence\":2,\"action\":\"cancel\",\"ttl_ms\":500}",
			reply, sizeof(reply)) != 0 ||
	    expect_status("cancel", reply, "held") != 0)
		fail++;

	close(fd);
	if (fail == 0) {
		printf("AGT_SIM_PASSED frames=13\n");
		fflush(stdout);
		return 0;
	}
	printf("AGT_SIM_FAILED failures=%d\n", fail);
	fflush(stdout);
	return 1;
}

/* ---------------- selftest driver ---------------- */

#define AGT_SELF_PORT 19463

static void alarm_handler(int sig)
{
	(void)sig;
	printf("AGT_TIMEOUT\n");
	fflush(stdout);
	_exit(1);
}

static int selftest(const char *self)
{
	pid_t child;
	int status = 0;

	printf("AGT_SELFTEST port=%d self=%s\n", AGT_SELF_PORT, self);
	fflush(stdout);
	signal(SIGALRM, alarm_handler);
	alarm(60);
	child = fork();
	if (child < 0) {
		printf("AGT_FORK_FAILED errno=%d\n", errno);
		return 1;
	}
	if (child == 0) {
		execl(self, "wl-agent", "--script", "bridge", (char *)NULL);
		printf("AGT_EXEC_FAILED path=%s errno=%d\n", self, errno);
		_exit(127);
	}
	if (run_agent(AGT_SELF_PORT, 13) != 0) {
		printf("AGT_AGENT_FAILED\n");
		(void)waitpid(child, &status, 0);
		return 1;
	}
	if (waitpid(child, &status, 0) < 0) {
		printf("AGT_WAIT_FAILED errno=%d\n", errno);
		return 1;
	}
	if (!WIFEXITED(status) || WEXITSTATUS(status) != 0) {
		printf("AGT_CHILD_FAILED status=0x%x\n", status);
		return 1;
	}
	printf("AGT_SUITE_PASSED\n");
	fflush(stdout);
	return 0;
}

int main(int argc, char **argv)
{
	if (argc >= 2 && strcmp(argv[1], "--selftest") == 0) {
		const char *self = (argc >= 3 && argv[2][0] == '/') ? argv[2] : argv[0];

		return selftest(self);
	}
	if (argc >= 3 && strcmp(argv[1], "--listen") == 0)
		return run_agent((uint16_t)strtoul(argv[2], NULL, 10), 64);
	if (argc >= 3 && strcmp(argv[1], "--connect") == 0)
		return sim_run((uint16_t)strtoul(argv[2], NULL, 10));
	if (argc >= 3 && strcmp(argv[1], "--script") == 0) {
		/* the simulator waits for the agent to listen, then runs the script */
		return sim_run(AGT_SELF_PORT);
	}
	printf("usage: wl-agent --selftest | --listen PORT | --connect PORT\n");
	return 2;
}
