"""Disconnect the stock Linux Pilot through its private relay during each real workflow grasp."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import threading

import yaml
from pilot_fault_relay import PilotRelay
from reconnect_workflow import collect

sys.path.insert(0,"scripts/bench")
import common

WORK = Path(__file__).parent
ROOT = Path(os.environ.get("EOS_BENCH_STOCK_ROOT","/tmp/eos-linux014-qualified/install")).resolve()
CONFIG = ROOT/"configs/semantic-server.yaml"


def control(mode):
    subprocess.run([sys.executable,"-Bu",str(WORK/"stock_control.py"),mode], check=True)


def replace_config(data):
    temp = CONFIG.with_name("semantic-server.fault-test.tmp")
    temp.write_bytes(data)
    os.replace(temp, CONFIG)


def main(out):
    os.umask(0o077)
    from stock_boundary import apply_pending
    apply_pending(ROOT)
    original = CONFIG.read_bytes()
    conf = yaml.safe_load(original)
    runtime = conf["robot_runtime"]
    assert runtime["server_websocket_url"] == "ws://127.0.0.1:19335/ws/pilot"
    runtime["server_websocket_url"] = "ws://127.0.0.1:19337/ws/pilot"
    out.mkdir(exist_ok=False,parents=True)
    with PilotRelay(19337,19335) as relay:
        threading.Thread(target=relay.serve_forever,daemon=True).start()
        installed = False
        try:
            control("stop")
            replace_config(json.dumps(conf,indent=2).encode())
            installed = True
            control("start")
            def ready_client():
                c=common.SemanticClient("http://127.0.0.1:19300","http://127.0.0.1:19336","admin",
                                        (ROOT/"admin-password").read_text().strip(),target="linux",
                                        timeout=45,ready_timeout=400,exec_timeout=450)
                c.ensure_ready()
                return c

            def query_ids(project,robot,key):
                with sqlite3.connect("file:"+str(ROOT/"data/semantic.db")+"?mode=ro",uri=True,timeout=20) as db:
                    return [row[0] for row in db.execute(
                        "SELECT id FROM robot_executions WHERE project_id=? AND robot_id=? AND request_key=?",
                        (project,robot,key))]

            def recover(recovery):
                record=json.loads(recovery.read_text())
                if record.get("activation_succeeded") or apply_pending(ROOT):
                    fresh=ready_client()
                    return fresh,fresh.resolve_project()
                return None

            client=ready_client()
            collect(client,client.resolve_project(),relay,ROOT,out,query_ids,recover)
        finally:
            try:
                if installed:
                    try:
                        control("stop")
                    finally:
                        replace_config(original)
                    control("start")
            finally:
                relay.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=Path("build/bench/L0-stock014-pilot-reconnect"))
    main(parser.parse_args().out)
