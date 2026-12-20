"""Verify the offline kernel build before scheduling any v37a qualification."""
from pathlib import Path
import hashlib, json, os, re, subprocess, sys
import stage_stop_net_v37 as fair

def digest(path):
    h=hashlib.sha256()
    if path.is_symlink():
        return hashlib.sha256(os.fsencode(os.readlink(path))).hexdigest()
    with path.open("rb") as f:
        for part in iter(lambda:f.read(1048576),b""):
            h.update(part)
    return h.hexdigest()

def settings(log,root):
    text=log.read_text().replace(str(root.resolve()),"<workspace>")
    return [l for l in text.splitlines() if re.match(r"AX_|SMP=|cargo build -p starryos ",l)]

def printf_archive(workspace):
    p,=(workspace/'target/x86_64-unknown-none/release/build/lwprintf-rs').glob('**/liblwprintf.a')
    return p

def audit(work,finished):
    src=work.parents[2]/"source/tgoskits"
    kernel=work/"inode-reader-kernel-r1"
    folder=work/"postcompare"/fair.K
    tree=folder/"tgoskits"
    changes=fair.read(folder/'source-change.json')
    flags=settings(kernel/"build.log",src)
    assert len(flags)==7 and settings(folder/'kernel.log',tree)==flags
    assert digest(printf_archive(src))==digest(printf_archive(tree))
    assert digest(tree/'Cargo.lock')==digest(src/'Cargo.lock')
    tool=fair.read(folder/'toolchain.json')
    assert digest(Path.home()/'local/bin/x86_64-linux-musl-gcc')==tool['compiler']
    assert digest(Path.home()/'.local/opt/musl/musl-gcc.specs')==tool['specs']
    tracked=subprocess.check_output(["git","-C",str(src),"ls-files","-z"]).decode().split(chr(0))
    baseline=subprocess.check_output(["git","-C",str(src),"rev-parse","HEAD:source/tgoskits"]).decode().strip()
    assert changes["tree"]==baseline
    assert not subprocess.check_output(["git","-C",str(src),"status","--porcelain","-uno","--","."])
    changed={}
    for name in filter(None,tracked):
        if digest(src/name)!=digest(tree/name):
            changed[name]=digest(tree/name)
    expected={str(Path(f).relative_to('source/tgoskits')):h for f,h in changes['restored'].items()}
    expected[fair.PARAM]=changes['after']
    assert changed==expected
    proof=dict(tree=baseline,tracked=sum(map(bool,tracked)),differences=changed,settings=flags,
               printf=digest(printf_archive(src)),lock=digest(src/'Cargo.lock'),complete=finished)
    if finished:
        elf=fair.kernel(work,changes['baseline_kernel'])
        assert digest(elf)==digest(tree/'target/x86_64-unknown-none/release/starryos')
        proof.update(sha256=digest(elf),control=changes['baseline_kernel'])
    return proof

if __name__=="__main__":
    if not __debug__ or len(sys.argv)!=2 or sys.argv[1] not in ('--sources','--complete'):
        sys.exit("require --sources or --complete")
    w=Path(__file__).resolve().parents[2]/'build/bench/D2-opt2-integration'
    print(json.dumps(audit(w,sys.argv[1]=='--complete'),sort_keys=True))
