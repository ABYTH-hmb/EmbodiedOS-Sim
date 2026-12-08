import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

repo, exp, log = map(Path,sys.argv[1:])
out = exp / "run/bridge-external-warm"
args = [
    sys.executable, "-u", str(repo/"tools/bridge/verify.py"), "--external-qemu",
    "--semantic", "--axes", "--vision", "--api", "http://127.0.0.1:13107/api/v1",
    "--camera-origin", "http://127.0.0.1:18047", "--secrets", str(exp/"run/bridge-secrets.json"),
    "--port", "19465", "--image-port", "19469", "--out", str(out),
]
with (log / "verify.log").open("w") as verlog, (log / "qemu.log").open("w") as serial:
    verify = subprocess.Popen(args, cwd=repo, stdout=verlog, stderr=subprocess.STDOUT, start_new_session=True)
    guest = None
    try:
        for i in range(100):
            if verify.poll() is not None:
                raise RuntimeError("Bridge verifier failed before listening")
            listeners = subprocess.check_output(["ss", "-Hlnt", "sport = :19465"],text=True)
            if "LISTEN" in listeners:
                break
            time.sleep(0.15)
        else:
            raise RuntimeError("Bridge verifier did not open isolated port")
        qemu_args = shlex.split((log / "qemu-command.txt").read_text())
        guest = subprocess.Popen(qemu_args, cwd=repo, stdin=subprocess.DEVNULL,stdout=serial, stderr=subprocess.STDOUT,start_new_session=True)
        result = verify.wait(timeout=600)
        time.sleep(0.5)
    finally:
        for proc in (verify,guest):
            if proc and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=7)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
        if (out/"evidence.json").is_file():
            shutil.copyfile(out/"evidence.json", log/"evidence.json")
    raise SystemExit(result)
