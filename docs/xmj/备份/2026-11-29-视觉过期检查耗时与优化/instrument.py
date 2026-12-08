from pathlib import Path
import sys
old,out=map(Path,sys.argv[1:])
s=(old/"loop-agent.c").read_text()
s=s.replace("    int64_t age;\n};","    int64_t age;\n    uint64_t snapshot_ns, ioctl_ns, ioctl_before_ns, ioctl_after_ns;\n    bool ioctl_called;\n};")
s=s.replace('    pthread_mutex_lock(&worker->lock);\n    struct vision_snapshot snapshot = worker->latest;',
            '    uint64_t snap_start = now_ns();\n    pthread_mutex_lock(&worker->lock);\n    struct vision_snapshot snapshot = worker->latest;',1)
s=s.replace('.status = "vision_unavailable", .age = -1, .allowed = -1};',
            '.status = "vision_unavailable", .age = -1, .allowed = -1,\n                                .snapshot_ns = now_ns() - snap_start};',1)
s=s.replace('''        if (ioctl(device, EMB_IOC_VISION_CHECK, &check) != sizeof(check)) {''',
'''        uint64_t gate_start = now_ns();
        int rc = ioctl(device, EMB_IOC_VISION_CHECK, &check);
        uint64_t gate_finish = now_ns();
        d.ioctl_called = true;
        d.ioctl_ns = gate_finish - gate_start;
        if (rc != sizeof(check)) {''')
s=s.replace('            checked = check.checked_ns;',
'''            checked = check.checked_ns;
            if (gate_start <= checked && checked <= gate_finish) {
                d.ioctl_before_ns = checked - gate_start;
                d.ioctl_after_ns = gate_finish - checked;
            }''',1)
(out/"loop-agent.c").write_text(s)
p=(old/"periodic.inc").read_text()
p=p.replace("release, start, finish;","release, start, compute_start, compute_end, finish;")
p=p.replace('        periodic_work();','        sample.compute_start = now_ns();\n        periodic_work();\n        sample.compute_end = now_ns();',1)
p=p.replace('        printf("HMB_LOOP', '''        printf("HMB_STAGE %d %" PRIu64 " %" PRIu64 " %" PRIu64 " %d %" PRIu64
               " %" PRIu64 " %" PRIu64 "\\n", i + 1, sample->compute_start, sample->compute_end,
               d->snapshot_ns, d->ioctl_called, d->ioctl_ns, d->ioctl_before_ns, d->ioctl_after_ns);
        printf("HMB_LOOP''',1)
(out/"periodic.inc").write_text(p)
s=(old/"run-loop.py").read_text()
s=s.replace('/usr/bin/hmb-loop-agent','/usr/bin/gate-timing-agent')
s=s.replace('    evidence["samples"]=samples', '''    stages=[tuple(map(int, m.split())) for m in re.findall(r"^HMB_STAGE ([-0-9 ]+)$", raw, re.M)]
    require(len(stages)==len(samples),"missing stage timestamps")
    for row, (i, cs, ce, snap, called, gate, before, after) in zip(samples, stages, strict=True):
        require(i==row["job"] and row["start_ns"]<=cs<=ce<=row["finish_ns"],"invalid stage order")
        require(snap+gate<=row["finish_ns"]-ce,"invalid decision split")
        row.update(compute_start_ns=cs,compute_end_ns=ce,snapshot_ns=snap,ioctl_called=bool(called),
                   ioctl_ns=gate,ioctl_before_check_ns=before,ioctl_after_check_ns=after)
    evidence["samples"]=samples''')
s=s.replace('    parser.add_argument("--smoke",action="store_true")','    parser.add_argument("--smoke",action="store_true")\n    parser.add_argument("--blocks",type=int,default=4)')
s=s.replace('if args.smoke else orders,1)', 'if args.smoke else orders[:args.blocks],1)')
(out/"run-loop.py").write_text(s)
