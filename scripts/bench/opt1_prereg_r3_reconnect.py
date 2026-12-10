"""R3 resource window 2 only. No changes to disk, scientific protocol, gates, or earlier releases."""
import json,os,pathlib,re,stat,sys,time
import opt1_prereg_r3_gate as x
import opt1_prereg_r3_live as l
G=x.G; PERMIT=G/'OPERATOR_RECONNECT_APPROVAL'; ACTION=G/'single-reconnect-window.json'
# New explicit signed-by-hash operator receipt; never reuse the spent two setup windows.
x.RELEASE=G/'OPERATOR_RECONNECT_PROVENANCE'
def sig(st):return [st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_nlink,stat.S_IMODE(st.st_mode),st.st_uid]
def disk_evidence(p,a):
    z=(G/'seed.img');old=(G/'prepared.json');st=z.lstat()
    x.check(z.resolve()==z and stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_mode&0o077==0 and st.st_nlink==1,"private disk not singly owned")
    x.check(sig(st)==a['disk_sig'] and st.st_ino==p['private_inode'] and st.st_size==8589934592 and max(st.st_mtime_ns,st.st_ctime_ns)<old.stat().st_mtime_ns,"changed since independent complete hash")
    prep=json.loads(old.read_text())
    x.check(x.digest(old)==a['prep_sha256'] and prep['image_sha256']==p['private_image_sha256']==a['image_sha256']==x.IMAGE_PIN and prep['staging_sha256']==x.STAGING_PIN,"bad full-hash receipt")
    x.check(x.digest(x.STAGING)==x.STAGING_PIN and x.digest(x.VERIFIER)==x.VERIFIER_PIN and x.digest(G/'starryos.elf')==x.ELF and x.digest(G/'run/esp/EFI/BOOT/BOOTX64.EFI')==x.EFI and (G/'smp').read_text().strip()=='1',"boot artifacts changed")
    return sig(st)
def permitted():
    base=l.handoff();s=PERMIT.lstat();x.check(stat.S_ISREG(s.st_mode) and s.st_uid==os.getuid() and stat.S_IMODE(s.st_mode)==0o600 and time.time()-s.st_mtime<1800,"bad or stale supplementary permit")
    a=json.loads(PERMIT.read_text())
    x.check(a['tag']==x.TAG and a['port']==x.PORT==13110 and a['source_sha256']==x.digest(pathlib.Path(__file__).resolve()) and a['base_permit_sha256']==x.digest(x.RELEASE) and a['one_extra_window'] is True and (a['wsl_min_mib'],a['windows_min_mib'])==(5504,5120),"wrong supplemental scope")
    p=json.loads(x.STAGING.read_text());ds=disk_evidence(p,a)
    x.check(not (G/'boot-attempted.json').exists() and not (G/'boot-returned.json').exists() and not x.O.exists(),"another launch already attempted")
    return p,a,ds
def acceptable(*reads):
    return all(v['mem_available_mib']>=5504 and v['windows_available_mib']>=5120 and v['win_wsl_capture_span_s']<=15 and set(v['psi_avg10'])=={'some','full'} and max(v['psi_avg10'].values())<=.1 for v in reads) and all(len({v[k] for v in reads})==1 for k in ('pswpin','pswpout','oom_kill'))
def boot():
    p,a,ds=permitted();x.check(not ACTION.exists(),"second resource window already consumed")
    l.jsonfile(ACTION,dict(time=l.now(),attempt='eligibility_only_before_boot',pid=os.getpid()))
    end=time.monotonic()+600
    while time.monotonic()<end:
        first=l.free();time.sleep(3);second=l.free()
        if acceptable(first,second):
            # Validate the exact file-incarnation byte evidence, then sample native WSL/Windows
            # and occupancy one last time immediately preceding the sole allowed launch.
            zz,aa,last=permitted();x.check((zz,aa,last)==(p,a,ds),"manifest/permission changed while waiting")
            immediate=l.free()
            if acceptable(first,second,immediate) and time.monotonic()<end:
                break
        time.sleep(min(26,max(0,end-time.monotonic())))
    else:raise RuntimeError('second eligibility window expired: no guest/DeepSeek request')
    x.check(sig((G/'seed.img').lstat())==ds,"disk incarnation changed at launch boundary")
    l.jsonfile(G/'boot-handshake.json',dict(first=first,second=second,immediate_before_boot=immediate,eligible=True,minimum_mib=5504,windows_minimum_mib=5120,guest_mib=4096,guest_vcpu=1,host_reserve_mib=1408,resource_window=3,psi_limit=.10,no_swap_or_oom_increment=True,private_image_full_sha256=x.IMAGE_PIN,unchanged_since_full_hash=ds))
    l.jsonfile(G/'boot-attempted.json',dict(time=l.now(),monotonic_ns=time.monotonic_ns(),tag=x.TAG))
    with (G/'boot.log').open('x') as f:l.subprocess.run(['bash','scripts/democtl.sh','start-test'],cwd=l.R,env=l.GUEST_ENV,check=True,stdout=f,stderr=l.subprocess.STDOUT)
    pid=x.manual();l.jsonfile(G/'boot-returned.json',dict(time=l.now(),monotonic_ns=time.monotonic_ns(),pid=pid,window=3))
if __name__=='__main__':
    os.umask(0o077);x.check(sys.argv[1:]==['operate'],'explicit window2 operate required')
    l.boot=boot;l.operate()
