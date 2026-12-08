from pathlib import Path
import sys

source,target=map(Path,sys.argv[1:])
s=source.read_text()
s=s.replace('struct bench_background_arg {\n    atomic_int *start;','struct bench_background_arg {\n    atomic_int *start;')
s=s.replace('static int use_relative_timer;', '''static int use_relative_timer;
static int park_background, ready_epoch;
static atomic_int controller_configured;
static uint64_t parent_before_bg, parent_after_bg, parent_before_ctl, parent_after_ctl, parent_release;''')
start=s.index('static void *bench_background')
end=s.index('static void *bench_controller',start)
block=s[start:end]
block=block.replace('''    while (atomic_load(arg->start) == 0 && atomic_load(arg->stop) == 0)
        sched_yield();''','''    while (atomic_load(arg->start) == 0 && atomic_load(arg->stop) == 0) {
        if (park_background)
            nanosleep(&(struct timespec){.tv_nsec = 4000000}, NULL);
        else
            sched_yield();
    }''')
s=s[:start]+block+s[end:]
s=s.replace('    result->configured = monotonic_ns();','    result->configured = monotonic_ns();\n    atomic_store(&controller_configured, 1);',1)
s=s.replace('    unsigned created = 0;\n    for (; created < BENCH_BACKGROUND_THREADS;',
            '    atomic_store(&controller_configured, 0);\n    parent_before_bg = monotonic_ns();\n    unsigned created = 0;\n    for (; created < BENCH_BACKGROUND_THREADS;',1)
s=s.replace('    int controller_error = -1;\n', '    parent_after_bg = monotonic_ns();\n    int controller_error = -1;\n',1)
s=s.replace('    if (created == BENCH_BACKGROUND_THREADS)\n        controller_error = pthread_create(&controller, NULL, bench_controller,\n                                          &controller_arg);',
'''    parent_after_bg = monotonic_ns();
    parent_before_ctl = monotonic_ns();
    if (created == BENCH_BACKGROUND_THREADS)
        controller_error = pthread_create(&controller, NULL, bench_controller,
                                          &controller_arg);
    parent_after_ctl = monotonic_ns();''',1)
s=s.replace('    atomic_store(&start, 1);\n    pthread_join(controller, NULL);',
'''    if (ready_epoch) {
        while (!atomic_load(&controller_configured))
            nanosleep(&(struct timespec){.tv_nsec = 4000000}, NULL);
        controller_arg.epoch = monotonic_ns() + UINT64_C(200000000);
    }
    parent_release = monotonic_ns();
    atomic_store(&start, 1);
    pthread_join(controller, NULL);''',1)
s=s.replace('    else if (argc != 3)\n', '''    else if (argc == 4 && strcmp(argv[3], "park") == 0) park_background = 1;
    else if (argc == 4 && strcmp(argv[3], "ready") == 0) ready_epoch = 1;
    else if (argc != 3)
''',1)
s=s.replace('    printf("STARTUP %"', '''    printf("STARTUP_PARENT %" PRIu64 " %" PRIu64 " %" PRIu64 " %" PRIu64 " %" PRIu64 "\\n",
           parent_before_bg, parent_after_bg, parent_before_ctl, parent_after_ctl, parent_release);
    printf("STARTUP %"''',1)
target.write_text(s)
