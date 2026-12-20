import hashlib,json,os,sys
from pathlib import Path
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def records(work):
    state=read(work/"postcompare/state.json")
    reg=work/"postcompare-chain-v238a.json"
    assert __debug__ and sha(reg)==state["chain238a"]["order_sha"]==sha(work/"postcompare/chain-v238a/registration.json")
    runs=read(reg)["runs"]
    assert len(runs)==5 and [r["pair"] for r in runs]==list(range(1,6))
    return runs
def bind(work,tag):
    assert tag.startswith("D2-postcompare-chain-s4-v238a-opt12-cycles-r")
    row,=[r for r in records(work) if r["directory"]==tag]
    st=read(work/"postcompare/state.json")
    assert st["current_trial"]==tag and st["chain238a"]["phase"]=="running"
    assert st["chain238a"]["running"]["directory"]==tag and len(st["chain238a"]["records"])+1==row["pair"]
    assert row["group"]=="Opt1+Opt2" and row["protocol"]=="postcompare-chain-v238a"
    assert row["formal"] and row["scenario"]=="S3" and row["load"]=="S4" and row["experiment"]=="B"
    assert row["kind"]=="carry" and row["boxes"]==2 and row["controls"]==["consecutive"] and row["test_delay_ms"]==0
    assert row["resources"]==dict(vcpu=2,mib=4096,acceleration="kvm",solver_wall_s=3)
    old=read(work/"ce-validation/jobs"/(row["baseline"]+".json"))
    assert old["protocol"]=="matched-s4-carry-v1" and old["pair"]==row["pair"]
    assert old['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
    assert dict(old['resources'],vcpu=2)==row['resources'] and row['vcpu']==2
    assert all(old[k]==row[k] for k in ('prompt_sha256','input_condition','matched_s4','https_mss','https_mss_source_sha256','runtime_patch_sha','control_kernel','group','scenario','load','experiment','kind','boxes','test_delay_ms','baseline_seed','close_depth_patch_sha','release_depth_patch_sha','reobserve'))
    assert sha(work/"postcompare-fixed-v132a-formal.json")==st["core132a"]["order_sha256"]
    hardware,=[x for x in read(work/"postcompare-fixed-v132a-formal.json")["runs"] if x["directory"]==row["hardware_reference"]]
    assert hardware["formal"] and hardware["scenario"]=="S2" and hardware["load"]==row["load"]
    assert hardware['kernel']==row['source_kernel']==st['chain190a']['kernel']
    assert hardware['kernel_audit']==row['source_audit'] and hardware['kernel_candidate']==row['source_candidate']
    assert row['kernel']==st['chain238a']['kernel']==read(work/'postcompare/serial-v135/nl236/registration.json')['kernel']
    assert sha(work/'multicore-236/starryos-2.elf')==row['kernel']
    assert all(hardware[k]==row[k] for k in ('group','control_kernel','controller_sha256','runtime_patch_sha','parent_kernel','interference_probe_sha256'))
    assert row['seed_image']==st['chain238a']['seed'] and row['image_parent']==st['chain238a']['parent'] and row['hardware_parent']==hardware['seed_image']==st['chain238a']['hardware']
    assert sha(Path(__file__).parent/'s4_batch_guest.py')==row['interference_probe_sha256']
    sys.path.insert(0,str(work))
    from run_s4_priority import inherited_slot
    assert inherited_slot()==st['chain238a']['running']['owner']
    return row,hardware
def check(work,row):return bind(work,row['directory'])[0]==row
def verify_boot(work, guest):
    # The only formal use of this test-only socket setting is a registered S4 pair.
    if not __debug__:
        raise RuntimeError("Boot validation requires assertions")
    assert guest.parent == Path("/tmp") and guest == guest.resolve(strict=True)
    assert guest.stat().st_uid == os.getuid() and guest.stat().st_mode & 0o077 == 0
    tag = "D2-" + guest.name[4:]
    row, = [r for r in records(work) if r["directory"] == tag]
    assert check(work, row)
    cfg = read(guest / "continue-run.json")
    assert (guest/'smp').read_text().strip()=='2' and not (guest/'smp').is_symlink()
    assert sha(guest/'starryos.elf')==row['kernel']
    assert cfg["stage"] == tag and cfg["kernel_sha256"] == row["kernel"]
    assert cfg["seed_inode"] == (guest / "seed.img").stat().st_ino
    assert read(work.parent / tag / "seed-storage.json")["top_sha256"] == row["seed_image"]
    lib = guest / "qemu_https_mss.so"
    assert not lib.is_symlink() and lib.stat().st_uid == os.getuid()
    info = read(work.parent / tag / "https-mss.json")
    assert info["bytes"] == row["https_mss"] == 1200
    assert info["source"] == row["https_mss_source_sha256"] == hashlib.sha256(
        (Path(__file__).parent / "qemu_https_mss.c").read_bytes()).hexdigest()
    assert info["library"] == hashlib.sha256(lib.read_bytes()).hexdigest()
    sys.path.insert(0, str(work))
    from run_s4_priority import inherited_slot
    assert inherited_slot() and not (work.parent / tag / "formal-start.json").exists()

if __name__=="__main__":
    assert len(sys.argv)==4 and sys.argv[2]=="--check-boot"
    verify_boot(Path(sys.argv[1]),Path(sys.argv[3]))
