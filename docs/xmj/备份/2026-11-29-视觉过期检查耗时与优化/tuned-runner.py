from pathlib import Path
import sys
out=Path(sys.argv[1])
s=(out/"run-loop.py").read_text()
s=s.replace('from prepared_guest import load, qemu_command','from prepared_guest import qemu_command, signature')
start=s.index('CONFIG =')
end=s.index('def boot',start)
s=s[:start]+'''CONFIG = {
    "fair-raw": ("fair", "raw"),
    "fair-cache": ("fair", "cache"),
    "fifo-raw": ("fifo", "raw"),
    "fifo-cache": ("fifo", "cache"),
}
out = Path(__file__).resolve().parent
data = json.loads((out/"base-manifest.json").read_text())
for artifact in data["artifacts"].values():
    require(signature(Path(artifact["path"])) == artifact,"prepared StarryOS artifact changed")

'''+s[end:]
s=s.replace('def boot(log, monitor, host, mode, timer, policy):','def boot(log, monitor, host, mode, timer, policy, gate):')
s=s.replace('/usr/bin/gate-timing-agent','/usr/bin/gate-tuned-agent')
s=s.replace('{timer} {policy}\\n"', '{timer} {policy} {gate}\\n"',1)
start=s.index('    expected=("policy=6')
end=s.index('    require("HMB_DONE',start)
s=s[:start]+'''    expected = "policy=1 priority=1 cpu=0" if policy=="fifo" else "policy=0 priority=0 cpu=0"
    require("HMB_NATIVE "+expected in raw,"missing native policy readback")
'''+s[end:]
s=s.replace('    evidence["samples"]=samples','''    accounts=[tuple(map(int, m.split())) for m in re.findall(r"^HMB_ACCOUNT ([-0-9 ]+)$", raw, re.M)]
    require(len(accounts)==len(samples),"missing CPU accounting")
    for row, (i, cpu, cached) in zip(samples,accounts,strict=True):
        require(i==row["job"] and cpu>=8_000_000,"changed HMB load")
        row.update(cpu_work_ns=cpu,cached_denial=bool(cached))
    if evidence["gate"]=="cache":
        require(any(r["cached_denial"] for r in expired),"kernel denial cache not used")
        require(any(r["ioctl_called"] and r["kernel_allowed"]==0 for r in expired),
                "no original kernel denial before cached repeats")
        require(all(not r["ioctl_called"] for r in expired if r["cached_denial"]),
                "redundant ioctl on cached denial")
    evidence["samples"]=samples''')
s=s.replace('def run(scene,label,block,policy,output):\n    mode,timer,host=CONFIG[label]',
'''def run(scene,label,block,output):
    policy,gate=CONFIG[label]
    mode,timer,host="gated","absolute",HOST''')
s=s.replace('policy=policy,timer=timer,status=', 'policy=policy,gate=gate,timer=timer,status=')
s=s.replace('host,mode,timer,policy)','host,mode,timer,policy,gate)')
s=s.replace('(out/"agent-sha.txt")','(out/"tuned-sha.txt")')
start=s.index('    parser.add_argument("--policy"')
s=s[:start]+'''    parser.add_argument("--blocks",type=int,choices=(1,2,3,4),default=4)
    parser.add_argument("--smoke",action="store_true")
    args=parser.parse_args()
    data["artifacts"]["system_rootfs"]["path"]=str(out/"rootfs.img")
    output=out/("tuned-smoke" if args.smoke else "tuned")
    output.mkdir()
    scene=SemanticScene("http://127.0.0.1:3000/api/v1",Path.home()/".local/share/semantic/configs/secrets.json")
    orders=[("fair-raw","fifo-cache","fair-cache","fifo-raw"),
            ("fifo-raw","fair-cache","fifo-cache","fair-raw"),
            ("fair-cache","fair-raw","fifo-raw","fifo-cache"),
            ("fifo-cache","fifo-raw","fair-raw","fair-cache")]
    for block,order in enumerate([("fifo-cache",)] if args.smoke else orders[:args.blocks],1):
        for label in order:
            run(scene,label,block,output)
'''
(out/"run-tuned.py").write_text(s)
