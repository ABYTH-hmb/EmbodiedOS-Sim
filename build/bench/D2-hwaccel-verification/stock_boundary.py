"""Start a new private Linux benchmark database after an independently verified protected failure."""
from pathlib import Path
import datetime
import json
import os
import sqlite3
import subprocess
import sys

sys.path.insert(0,"scripts/bench")
import common

WORK=Path(__file__).parent


def rotate(root, receipt_path):
    root=Path(root).resolve()
    base=Path("/tmp/eos-linux014-qualified")
    if root.parent!=base or not root.name.startswith("recovery-install-"):
        raise ValueError("The installation is outside the isolated benchmark tree")
    receipt_path=Path(receipt_path)
    old=json.loads(receipt_path.read_text())
    if old.get("activation_succeeded") or "PROJECT_HAS_ACTIVE_WORK" not in old.get("activation_error",""):
        raise ValueError("An actual guarded project-activation refusal is required")
    data=root/"data"
    project=old["original_project"]
    workflow=old["workflow"]
    password=(root/"admin-password").read_text().strip()
    def client():
        c=common.SemanticClient("http://127.0.0.1:19300","http://127.0.0.1:19336","admin",password,target="linux")
        c.login()
        return c
    c=client()
    if c.resolve_project()!=project:
        return False
    with sqlite3.connect("file:"+str(data/"semantic.db")+"?mode=ro",uri=True) as db:
        wf=db.execute("SELECT project_id,status FROM workflows WHERE id=?",(workflow,)).fetchone()
        if not wf or wf[0]!=project or wf[1] not in {"paused","stopping","failed","stopped"}:
            raise RuntimeError("The original guarded workflow is no longer at the observed boundary")
        busy=db.execute("SELECT count(*) FROM robot_executions WHERE project_id=? AND status NOT IN ('failed','completed','stopped','interrupted','canceled','cancelled')",(project,)).fetchone()[0]
        if busy:
            raise RuntimeError("An accepted robot execution still needs a terminal receipt")
    stamp=datetime.datetime.now().strftime("%Y%m%dT%H%M%S%f")
    archive=root/("data-retired-"+stamp)
    evidence=receipt_path.with_name("installation-boundary.json")
    if archive.exists() or evidence.exists():
        raise RuntimeError("The requested deployment boundary already exists")
    env=dict(os.environ,EOS_BENCH_STOCK_ROOT=str(root))
    def control(mode):
        subprocess.run([sys.executable,"-Bu",str(WORK/"stock_control.py"),mode],env=env,check=True)
    record=dict(old_project=project,old_workflow=workflow,old_workflow_status=wf[1],old_database_inode=(data/"semantic.db").stat().st_ino,
                archive_database=str(archive/"semantic.db"),source_receipt=str(receipt_path),release="0.1.4",new_platform_verified=False)
    control("stop")
    os.rename(data,archive)
    data.mkdir(mode=0o700)
    evidence.write_text(json.dumps(record,indent=2))
    packages=archive/"robot-skills"
    if packages.is_dir():
        subprocess.run(["cp","--reflink=auto","-a",str(packages),str(data/"robot-skills")],check=True)
    control("start")
    fresh=client()
    new_project=fresh.resolve_project()
    if new_project==project or (data/"semantic.db").stat().st_ino==record["old_database_inode"]:
        raise RuntimeError("The official service did not open a new private database and project")
    record.update(new_platform_verified=True,new_project=new_project,new_database_inode=(data/"semantic.db").stat().st_ino)
    evidence.write_text(json.dumps(record,indent=2))
    return True

def schedule(root, receipt):
    marker=Path(root)/"pending-benchmark-boundary.json"
    source=str(Path(receipt).resolve())
    if marker.exists() and json.loads(marker.read_text())["source"]!=source:
        raise RuntimeError("A different protected benchmark boundary is pending")
    marker.write_text(json.dumps(dict(source=source)))


def apply_pending(root):
    marker=Path(root)/"pending-benchmark-boundary.json"
    if not marker.is_file():
        return False
    source=Path(json.loads(marker.read_text())["source"])
    if Path("build/bench").resolve() not in source.resolve().parents:
        raise ValueError("The source receipt is outside the experiment tree")
    changed=rotate(root,source)
    if not changed:
        raise RuntimeError("The pending project and the current stock project differ")
    marker.rename(source.with_name("boundary-applied.json"))
    return changed
