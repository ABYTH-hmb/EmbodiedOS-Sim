"""Prepare one private Opt1 diagnostic skill ZIP; never boots or edits an image."""
import argparse, hashlib, io, json, os, pathlib, subprocess, tempfile, zipfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
BASE = ROOT / "build/guest/seed.img"
MEMBER = "/opt/embodied-platform/robot-skills/grasp-object-0.4.23.zip"
STOCK = "1a9082bcb6e7bb35a3a4c70d3fabbecac2f59e5e77832e3146c4aa4f665177db"
PATCH = ROOT / "platform/guest/patches/ability/opt1-observation-recovery.opt-in.patch"
CHANGES = {"scripts/skill.py","scripts/models.py"}
def sha(value): return hashlib.sha256(value).hexdigest()
def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=pathlib.Path, required=True, help="New, non-existing output directory, not a guest")
    q = p.parse_args()
    dbg = pathlib.Path.home()/".local/opt/e2fsprogs-1.47.2/sbin/debugfs"
    src = subprocess.check_output([str(dbg), "-R", "cat "+MEMBER, str(BASE)], stderr=subprocess.DEVNULL)
    if sha(src)!=STOCK: raise SystemExit("Input archive checksum mismatch; no output created")
    q.out.mkdir(mode=0o700)
    target=q.out/"grasp-object-0.4.23.opt1-recovery.zip"
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(io.BytesIO(src)) as zin:
        wd=pathlib.Path(tmp)
        if len(zin.namelist())!=len(set(zin.namelist())): raise ValueError("duplicate members")
        for n in CHANGES:
            f=wd/n; f.parent.mkdir(exist_ok=True); f.write_bytes(zin.read(n))
        subprocess.run(["patch","--batch","--forward","--fuzz=0","-p1","-i",str(PATCH)],cwd=wd,check=True)
        for n in CHANGES: compile((wd/n).read_bytes(),n,"exec")
        with zipfile.ZipFile(target,"x") as zout:
            zout.comment=zin.comment
            for i in zin.infolist():
                data=(wd/i.filename).read_bytes() if i.filename in CHANGES else zin.read(i.filename)
                zout.writestr(i,data)
        with zipfile.ZipFile(target) as check:
            assert zin.namelist()==check.namelist()
            # writestr updates its ZipInfo in place; re-open the untouched source for comparison.
            with zipfile.ZipFile(io.BytesIO(src)) as source:
                hashes={n:[sha(source.read(n)),sha(check.read(n))] for n in check.namelist()}
                assert {n for n,v in hashes.items() if v[0]!=v[1]}==CHANGES
    receipt=dict(source_member=MEMBER,stock_archive_sha256=STOCK,patch_sha256=sha(PATCH.read_bytes()),
                 private_archive_sha256=sha(target.read_bytes()),changed_members={n:hashes[n] for n in sorted(CHANGES)},
                 otherwise_equal_payloads=len(hashes)-len(CHANGES),live_test=False,original_image_written=False)
    (q.out/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps(receipt,indent=2))
if __name__=="__main__": main()
