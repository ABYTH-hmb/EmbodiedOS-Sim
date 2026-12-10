"""Only passive reads for two selected abilities (new guest only). No tasks, duplicate model calls, credentials or runtime mutations."""
import hashlib,json,os,re,secrets,socket,stat,time
from pathlib import Path
BASE=Path('/tmp/eos-opt1-prereg-r3');GUEST='/etc/embodied-platform/eos-prereg-receipt.py'
PY='/opt/embodied-platform/robot-bundles/r1pro-mujoco-0.5.0-dev/python/venv/bin/python'
NAMES={'grasp_planning':'R1ProGraspPlanning.V2','manipulator_motion':'R1ProManipulatorMotion.V2'}
def h(s):return hashlib.sha256(s.encode()).hexdigest()
def need(ok,msg):
 if not ok:raise RuntimeError('Opt1 role proof: '+msg)
def _snapshot(g,pinhash):
 need(re.fullmatch('[a-f0-9]{64}',pinhash),'invalid file hash')
 before='EOSRP'+secrets.token_hex(10).upper();after=before+'Z'
 cmd=(f'printf \'\\n%s\\n\' {before}; ( z=$(sha256sum {GUEST}); printf \'%s\\n\' "$z"; set -- $z; if [ "$#" = 2 ] && [ "$1" = "{pinhash}" ] && [ "$2" = "{GUEST}" ]; then LD_LIBRARY_PATH=/opt/embodied-platform/glibc {PY} -I -B -S {GUEST}; r=$?; else r=86; fi; printf \'EOS_SEALED_EXIT %s\\n\' "$r" ); printf \'\\n%s\\n\' {after}\n').encode()
 ins=b'';end=time.monotonic()+75
 with socket.socket(socket.AF_UNIX) as s:
    s.settimeout(2);s.connect(str(g/'run/console.sock'));s.sendall(b'\n'+cmd)
    while len(ins)<1048576 and time.monotonic()<end:
        try:b=s.recv(32768)
        except socket.timeout:continue
        if not b:break
        ins+=b
        if b'\n'+after.encode()+b'\n' in ins.replace(b'\r',b''):break
 ll=ins.replace(b'\r',b'').decode(errors='replace').splitlines();need(ll.count(before)==ll.count(after)==1 and ll.index(before)<ll.index(after),'incomplete private console snapshot')
 ll=ll[ll.index(before)+1:ll.index(after)]
 need(any(re.fullmatch(pinhash+r'\s+'+re.escape(GUEST),l) for l in ll),'guest verifier hash')
 rc=[l.split()[1] for l in ll if re.fullmatch(r'EOS_SEALED_EXIT [0-9]{1,3}',l)]
 need(rc==['0'],'guest receipt interpreter exit '+(rc[0] if len(rc)==1 else 'unknown'))
 rs=[l[18:] for l in ll if l.startswith('EOS_SEALED_RESULT ')]
 if len(rs)!=1:
    reason=next((s[19:] for s in ll if s.startswith('EOS_SEALED_FAILURE ') and re.fullmatch(r'EOS_SEALED_FAILURE [A-Za-z_:]{1,80}',s)),'no role snapshot')
    raise RuntimeError('Opt1 role proof: '+reason)
 return json.loads(rs[0])
def _check(ids,device,snapshot,st):
 rt=device.get('runtime_instance') or {};pilot=device.get('pilot') or {};out={};data_dir=rt.get('data_directory','')
 need(rt.get('scene_instance_id')==ids['scene'] and rt.get('instance_id')==ids['instance'] and pilot.get('instance_id')==ids['pilot'] and rt.get('pilot_instance_id')==ids['pilot'],'different active instance')
 need(isinstance(data_dir,str) and data_dir.startswith('/') and data_dir.endswith('/'+ids['instance']) and '..' not in data_dir.split('/'),'rendered data directory')
 need(snapshot['run']==st['run'] and set(snapshot['roles'])==set(NAMES),'private run or roles')
 for k,name in NAMES.items():
    got=snapshot['roles'][k];a=[o for o in device['abilities'] if o.get('ability_name')==name and o.get('healthy') is True and o.get('selected') is True and str(o.get('state','')).lower()=='running']
    need(len(a)==1 and isinstance(a[0].get('instance_id'),str) and a[0]['instance_id'],'selected ability missing/ambiguous')
    iid=a[0]['instance_id'];need(got['name']==name and got['role']==k and got['run']==st['run'] and got['iid_sha']==h(iid),'registered ability mismatch')
    need(got['scene_hash']==h(ids['scene']) and got['path_hash']==h(data_dir+'/robot-deployment.yaml'),'rendered scene/instance mismatch')
    need(got['sdk_sha']==st['sdk_sha'] and got['asset_sha']==st['asset_manifest_sha256'] and got['urdf_sha']==st['urdf_sha256'],'SDK or model differs')
    need(got['model']==[29,88,38,626] and got['cache_reuse'] is True and got['typed_hash'] and re.fullmatch('[a-f0-9]{64}',got['typed_hash']),'no exact bound model')
    need(got['begin_ns']<got['prepared_ns']<=got['first_hb_ns']<=got['bound_ns']<=got['send_ns']<=got['ack_ns'],'preparation/AF ordering')
    ident=got['identity_verified'];birth=got['birth'];pid=got['pid']
    need(type(birth)==int and birth>=0 and type(pid)==int and pid>1,'guest PID or tick')
    need(isinstance(ident,dict) and set(ident)=={'pid','start_ticks','method','inode','epoch'} and ident['pid']==pid and ident['start_ticks']==birth and ident['epoch']==got['epoch'] and ident['method']=='posix-owner+fd+exe+cmdline'+('+ticks' if birth else ''),'unproved live lease identity')
    need(isinstance(ident['inode'],list) and len(ident['inode'])==2 and all(type(n)==int for n in ident['inode']) and ident['inode'][0]>=0 and ident['inode'][1]>0,'invalid lease inode')
    need(type(got['seq'])==int and got['seq']>0 and type(got['ack_ns'])==int and got['ack_ns']>0 and type(got['port'])==int and 0<got['port']<65536,'unproved running acknowledgement')
    out[k]={'pid':got['pid'],'start_ticks':got['birth'],'ability_instance_id':iid,'typed_hash':got['typed_hash'],'epoch':got['epoch'],'run_nonce':got['run'],'af_registered':got['iid_sha']==h(iid),'cache_reuse':got['cache_reuse'],'typed_prepared':got['path_hash']==h(data_dir+'/robot-deployment.yaml') and got['scene_hash']==h(ids['scene']),'asset_hash':got['asset_sha'],'model':got['model'],'factory_ns':got['factory_ns'],'factory_cpu_ns':got['factory_cpu_ns'],'prep_start_ns':got['begin_ns'],'prep_end_ns':got['prepared_ns'],'first_hb_ns':got['first_hb_ns'],'bound_ns':got['bound_ns']}
    out[k].update({key:got[key] for key in ('identity_verified','seq','ack_ns','raw_hash','path_hash','scene_hash','iid_sha','sdk_sha','asset_sha','port')})
 need(len({tuple(o['identity_verified']['inode']) for o in out.values()})==2,'duplicate lease inode')
 need(len({o['pid'] for o in out.values()})==2 and len({o['epoch'] for o in out.values()})==2 and len({o['typed_hash'] for o in out.values()})==1,'stale/shared processes or different typed config')
 return {'scene':ids['scene'],'instance':ids['instance'],'pilot':ids['pilot'],'roles':out}
def collect_verified(c,ids,g):
 g=Path(g);need(g.resolve()==g==BASE and stat.S_ISDIR(g.lstat().st_mode) and g.stat().st_uid==os.getuid() and g.stat().st_mode&0o077==0,'private guest directory');p=g/'role-staging.json'
 need(p.resolve()==p and stat.S_ISREG(p.lstat().st_mode) and p.stat().st_uid==os.getuid() and p.stat().st_mode&0o077==0,'staging identity');st=json.loads(p.read_text())
 snap=_snapshot(g,st['files'][GUEST]);return _check(ids,c.get_device(),snap,st)


def progress_verified(before,after):
    """No IO: insist stable scope/role/process/asset and naturally advancing successful Running heartbeat."""
    need(set(before)==set(after)=={'scene','instance','pilot','roles'} and all(before[k]==after[k] for k in ('scene','instance','pilot')),'changed experiment scope')
    need(set(before['roles'])==set(after['roles'])==set(NAMES),'changed role set')
    for role in NAMES:
        a=before['roles'][role];b=after['roles'][role]
        need(set(a)==set(b) and {'pid','start_ticks','identity_verified','typed_hash','raw_hash','port','seq','ack_ns','af_registered','typed_prepared','cache_reuse'}<=set(a),'incomplete double gate')
        need(all(a[k]==b[k] for k in a if k not in ('seq','ack_ns')) and all(a[k] is True and b[k] is True for k in ('af_registered','cache_reuse','typed_prepared')),'changed ready identity')
        need(b['seq']>a['seq']>0 and b['ack_ns']>a['ack_ns']>0,'no fresh Running ack on same generation')
    return True
