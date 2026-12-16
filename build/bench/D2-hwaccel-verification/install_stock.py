"""Install the locked Linux release offline using isolated user directories and the two pinned interpreters."""
from pathlib import Path
import subprocess,os,sys
base=Path("/tmp/eos-linux014-qualified");home=base/"isolated-home";dest=Path(os.environ.get("EOS_BENCH_STOCK_ROOT",str(base/"install"))).resolve();rel=base/"release"
assert dest.parent==base and (dest.name=="install" or dest.name.startswith("recovery-install-"))
paths=[str(base/"managed-python"/"cpython-3.13-linux-x86_64-gnu/bin"),str(home/".local/bin"),str(rel/"bin"),os.environ["PATH"]]
env=dict(os.environ,HOME=str(home),XDG_CACHE_HOME=str(home/".cache"),XDG_DATA_HOME=str(home/".local/share"),XDG_CONFIG_HOME=str(home/".config"),UV_PYTHON_INSTALL_DIR=str(base/"managed-python"),UV_PYTHON_DOWNLOADS="never",UV_OFFLINE="1",UV_CACHE_DIR=str(home/"uv-cache"),PATH=":".join(paths))
env.pop("DEEPSEEK_API_KEY",None)
args=["/usr/bin/python3",str(rel/"installer.py"),"install","--payload",str(rel),"--dir",str(dest),"--yes","--no-start","--no-desktop-shortcut","--web-host","127.0.0.1","--http-port","19334","--ws-port","19335","--web-port","19300","--runtime-port","19336","--ability-port-first","19400","--ability-port-last","19449"]
with (base/("installation-attempt"+sys.argv[1]+".log")).open("x") as log:
    code=subprocess.run(["nice","-n","12",*args],stdout=log,stderr=subprocess.STDOUT,env=env).returncode
print("stock install",code,flush=True)
raise SystemExit(code)
