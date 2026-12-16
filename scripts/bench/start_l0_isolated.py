#!/usr/bin/env python3
"""Start an empty, loopback-only L0 benchmark instance without switching the user's active project.

The baseline's release binaries and built wheels are reused. Database, configuration,
scene runtime process, logs, credentials, port range and on-disk robot state are private.
Requires PyYAML (for the runtime registration) and an existing Semantic Linux installation.
"""
import argparse
import json
import os
import secrets
import shutil
import socket
import subprocess
import time
import urllib.request
from pathlib import Path
import yaml

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path.home()/'.local/share/semantic')
    parser.add_argument('--root', type=Path, required=True, help='A *new* directory, not under the installed instance')
    parser.add_argument('--web-port', default=18300, type=int)
    parser.add_argument('--http-port', default=18334, type=int)
    parser.add_argument('--ws-port', default=18335, type=int)
    parser.add_argument('--runtime-port', default=18336, type=int)
    parser.add_argument('--af-first', default=18400, type=int)
    parser.add_argument('--af-last', default=18449, type=int)
    a=parser.parse_args(); os.umask(0o077)
    base=a.source.resolve(); dst=a.root.resolve(); rel=(base/'current').resolve()
    if base==dst or base in dst.parents or dst.exists(): parser.error('--root must be new and outside the existing install')
    ports=[a.web_port,a.http_port,a.ws_port,a.runtime_port]+list(range(a.af_first,a.af_last+1))
    if a.af_first>a.af_last or not ports or len(set(ports))!=len(ports) or any(not 1024<=n<=65535 for n in ports):
        parser.error('Invalid or overlapping ports')
    for n in ports:
        with socket.socket() as probe: probe.bind(('127.0.0.1',n))
    for d in ['configs','logs','data','run','tmp','robots','runtimes.d','home']:
        (dst/d).mkdir(parents=True,exist_ok=True)
    srcmanifest=json.loads((rel/'release.json').read_text())
    env=dict(os.environ)
    # Do not inherit proxies for loopback or credentials/config from the user's platform.
    for k in ('PYTHONPATH','PYTHONHOME','VIRTUAL_ENV','CONDA_PREFIX','LD_LIBRARY_PATH','LD_PRELOAD',
              'DEEPSEEK_API_KEY','SEMANTIC_ADMIN_PASSWORD','SEMANTIC_ROOT'):
        env.pop(k,None)
    env.update(HOME=str(dst/'home'),TMPDIR=str(dst/'tmp'),UV_CACHE_DIR=str(dst/'home/uv-cache'),
               PYTHONDONTWRITEBYTECODE='1',UV_PYTHON_DOWNLOADS='never',UV_NO_CONFIG='1',UV_OFFLINE='1',
               PYTHONUNBUFFERED='1',SEMANTIC_STARRY_CONTROL='0',NO_PROXY='localhost,127.0.0.1',no_proxy='localhost,127.0.0.1',
               PATH=f"{base}/python-launchers/{rel.name}/bin:{rel}/python/bin:{rel}/bin:"+env.get('PATH',''),
               PYTHONPATH=str(rel/'musl/lib/python3.13/site-packages'),MUJOCO_GL='egl',SEMANTIC_MUJOCO_GL='egl',PYOPENGL_PLATFORM='egl')
    render=base/'configs/musl-render.json'
    if render.is_file():
        j=json.loads(render.read_text()); env['MUJOCO_EGL_DEVICE_ID']=str(j['device'])
        if j['selected']=='software': env.update(LIBGL_ALWAYS_SOFTWARE='1',GALLIUM_DRIVER='llvmpipe')
    cfg=dst/'configs/semantic-server.yaml'
    def initialize():
        with (dst/'logs/init.log').open('w') as f:
            subprocess.run([str(rel/'bin/semantic'),'init','-c',str(cfg)],env=env,cwd=str(dst),stdout=f,stderr=f,check=True)
    initialize()
    conf=json.loads((rel/'defaults/server.json').read_text())
    conf['server'].update(http_addr=f'127.0.0.1:{a.http_port}',ws_addr=f'127.0.0.1:{a.ws_port}')
    conf['store']['sqlite_path']=str(dst/'data/semantic.db')
    conf['agents'].update(profiles_dir=str(dst/'configs/agents'),teams_dir=str(dst/'configs/agents/teams'))
    conf['skills']['dir']=str(dst/'configs/skills')
    conf['simulation'].update(runtimes_dir=str(dst/'runtimes.d'),catalog_dir=str(dst/'content/scene-catalogs'))
    conf['robot_runtime'].update(enabled=True,bundles_dir=str(rel/'robot-bundles'),data_root=str(dst),
       server_http_url=f'http://127.0.0.1:{a.http_port}',server_websocket_url=f'ws://127.0.0.1:{a.ws_port}/ws/pilot',
       ability_port_first=a.af_first,ability_port_last=a.af_last)
    cfg.write_text(json.dumps(conf,ensure_ascii=False,indent=2))
    # Use fresh admin login in the private root, never the user's settings or database.
    password=secrets.token_urlsafe(32); (dst/'admin-password').write_text(password+'\n'); env['SEMANTIC_ADMIN_PASSWORD']=password
    catalog=base/'content/scene-catalogs/local-native-mujoco'
    shutil.copytree(str(catalog),str(dst/'content/scene-catalogs/local-native-mujoco'))
    source_registration=base/'runtimes.d/local-native-mujoco.yaml'
    reg=yaml.safe_load(source_registration.read_text())
    reg['endpoint']=f'http://127.0.0.1:{a.runtime_port}'; reg['scene_catalog_path']=str(dst/'content/scene-catalogs/local-native-mujoco/catalog.yaml')
    (dst/'runtimes.d/local-native-mujoco.yaml').write_text(yaml.safe_dump(reg,allow_unicode=True))
    children=[]; local='http://127.0.0.1:'
    client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def spawn(name,argv,procenv,cwd,probe):
        with (dst/f'logs/{name}.log').open('w') as f:
            p=subprocess.Popen(list(map(str,argv)),cwd=str(cwd),env=procenv,stdin=subprocess.DEVNULL,stdout=f,stderr=f,start_new_session=True)
        children.append((name,p)); (dst/f'run/{name}.pid').write_text(str(p.pid))
        for _ in range(240):
            if p.poll() is not None: raise RuntimeError(f'{name} exited {p.returncode}; see logs/{name}.log')
            try:
                with client.open(probe,timeout=1) as resp:
                    if resp.status==200: break
            except OSError: time.sleep(.5)
        else: raise TimeoutError(name+' health')
    try:
        re=dict(env); re.pop('SEMANTIC_ADMIN_PASSWORD',None)
        re.update(MUJOCO_ASSET_ROOT=str(rel/'assets/mujoco'),PLUGIN_MUJOCO_HOST='127.0.0.1',PLUGIN_MUJOCO_PORT=str(a.runtime_port),PLUGIN_MUJOCO_PUBLIC_ENDPOINT=local+str(a.runtime_port))
        spawn('runtime',[Path(reg['environment_path'])/'bin/plugin-mujoco'],re,dst,local+str(a.runtime_port)+'/healthz')
        spawn('server',[rel/'bin/semantic-server','-c',cfg],env,dst,local+str(a.http_port)+'/api/v1/system/healthz')
        spawn('web',[rel/'bin/semantic-web-gateway','--root',rel/'web','--listen',f'127.0.0.1:{a.web_port}','--api',local+str(a.http_port),'--ws',local+str(a.ws_port)],env,dst,local+str(a.web_port)+'/')
        api=local+str(a.http_port)+'/api/v1'
        def post(path,data,ctype,token=None):
            headers={'Content-Type':ctype}
            if token: headers['Authorization']='Bearer '+token
            with client.open(urllib.request.Request(api+path,data=data,headers=headers),timeout=30) as resp: return json.load(resp)
        token=post('/auth/login',json.dumps({'username':'admin','password':password}).encode(),'application/json')['token']
        for x in srcmanifest['robot_skills']:
            reply=post('/robot-skills',(rel/x['path']).read_bytes(),'application/zip',token)
            skill=reply.get('skill',reply)
            if (skill.get('name'),skill.get('version'))!=(x['name'],x['version']): raise RuntimeError('Published skill did not match manifest')
        print(f'ISOLATED_READY root={dst} studio={local}{a.web_port} runtime={local}{a.runtime_port} skill_count={len(srcmanifest["robot_skills"])}',flush=True)
    except BaseException:
        for _,p in reversed(children):
            if p.poll() is None: p.terminate()
        raise
if __name__=='__main__': main()
