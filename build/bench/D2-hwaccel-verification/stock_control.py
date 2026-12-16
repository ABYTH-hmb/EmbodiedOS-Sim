"""Start or stop the official loopback-only Linux 0.1.4 installation and preserve the three locked skills."""
import json,os,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,"scripts/bench")
import common
base=Path("/tmp/eos-linux014-qualified");root=Path(os.environ.get("EOS_BENCH_STOCK_ROOT",str(base/"install"))).resolve();rel=base/"release";home=base/"isolated-home"
assert root.parent==base and (root.name=="install" or root.name.startswith("recovery-install-"))
info=json.loads((root/"install.json").read_text())
assert info["ready"] and info["version"]=="0.1.4" and info["web_host"]=="127.0.0.1" and info["web_port"]==19300 and info["runtime_port"]==19336
os.umask(0o077)
env=dict(os.environ,HOME=str(home),XDG_CACHE_HOME=str(home/".cache"),XDG_DATA_HOME=str(home/".local/share"),XDG_CONFIG_HOME=str(home/".config"),
 UV_PYTHON_INSTALL_DIR=str(base/"managed-python"),UV_PYTHON_DOWNLOADS="never",UV_OFFLINE="1",UV_CACHE_DIR=str(home/"uv-cache"),PATH=str(rel/"bin")+":"+os.environ["PATH"])
env.pop("DEEPSEEK_API_KEY",None)
mode=sys.argv[1]
assert mode in {"start","stop"}
if mode=="start":
    with (root/"configs/secrets.json").open() as f:password=json.load(f)["SEMANTIC_ADMIN_PASSWORD"]
    tokenfile=root/"admin-password"
    if tokenfile.exists():assert tokenfile.read_text().strip()==password
    else:
        with tokenfile.open("x") as f:f.write(password+"\n")
    launcher=subprocess.run([str(root/"bin/semanticctl"),"start"],env=env,capture_output=True,text=True)
    if launcher.returncode:raise RuntimeError("stock service startup failed: "+launcher.stderr.replace(password,"[redacted]")[-300:])
    c=common.SemanticClient("http://127.0.0.1:19300","http://127.0.0.1:19336","admin",password,target="linux",ready_timeout=600)
    c.login()
    print("verified stock 0.1.4 server",c.resolve_project(),flush=True)
else:
    c=common.SemanticClient("http://127.0.0.1:19300","http://127.0.0.1:19336","admin",(root/"admin-password").read_text().strip(),target="linux")
    c.login()
    pr=c.resolve_project();snap=c.api("GET",f"/api/v1/projects/{pr}/simulation/snapshot").get("simulation") or {}
    scene=(snap.get("instance") or {}).get("instance_id")
    try:active=c.runtime("GET","/api/v1/runtime")["active_instance_id"]
    except (KeyError,common.SemanticError):active=None
    if active:
        assert scene==active
        c.api("POST",f"/api/v1/projects/{pr}/simulation/instances/{active}/stop",{},timeout=90)
        for _ in range(40):
            if not c.runtime("GET","/api/v1/runtime").get("active_instance_id"):break
            time.sleep(1)
        else:raise RuntimeError("stock scene still active")
    c.api("DELETE","/api/v1/settings/keys/deepseek",expected=(200,204,404))
    subprocess.run([str(root/"bin/semanticctl"),"stop"],env=env,check=True,stdout=subprocess.DEVNULL)
    print("stopped private stock 0.1.4 services",flush=True)
