import json
import math
import shlex
import socket
import subprocess
import sys
import time
from pathlib import Path

repo, exp, backup = map(Path, sys.argv[1:])
sys.path.insert(0, str(repo / "tools/bridge"))
from verify import Bridge, SemanticScene, edge_identity, verify_mission_protocol, verify_protocol
from vision import VisionChannel, yaw_delta

log_dir = backup / "bridge/stale-focused"
evidence = {"status":"failed","mode":"protocol_and_stale","connections":[],"exchanges":[],"vision":[]}
guest = None
try:
    scene = SemanticScene("http://127.0.0.1:13107/api/v1", exp/"run/bridge-secrets.json")
    scene.hold()
    before_xy, before_yaw = scene.pose()
    with socket.socket() as listener, socket.socket() as image_channel, (log_dir/"qemu.log").open("w") as serial:
        for sock,port in ((listener,19465),(image_channel,19469)):
            sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            sock.bind(("127.0.0.1",port))
            sock.listen(4)
        args = shlex.split((backup/"bridge/external/qemu-command.txt").read_text())
        guest = subprocess.Popen(args, cwd=repo, stdout=serial, stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
        bridge = Bridge(listener,edge_identity(),evidence,guest)
        video = VisionChannel(image_channel,"http://127.0.0.1:18047")
        with verify_protocol(bridge) as conn:
            verify_mission_protocol(bridge,conn)
            for fault in ("stale", None):
                for i in range(3):
                    start = time.monotonic()
                    try:
                        result, frame = video.request(scene,bridge,conn,fault)
                        break
                    except TimeoutError:
                        evidence.setdefault("frame_fetch_timeouts",[]).append({"fault":fault,"elapsed_s":time.monotonic()-start})
                        if i == 2:
                            raise
                record = {**frame,"guest":result}
                evidence["vision"].append(record)
                if fault == "stale":
                    assert result["status"] == "vision_stale" and result["kernel_allowed"] == 0 and result["next"] == [0,0], result
                    scene.hold()
                    time.sleep(0.15)
                    after_xy,after_yaw=scene.pose()
                    assert math.dist(before_xy,after_xy) <= 10 and abs(yaw_delta(before_yaw,after_yaw)) <= 0.015, (before_xy,after_xy)
                    assert scene.observe()["in_hold"]
                    record.update(confirmed_hold=True, actual_before_mm=before_xy, actual_after_mm=after_xy)
                    print("STALE_FRAME_REJECTED_BY_KERNEL",result["kernel_allowed"],before_xy,after_xy,flush=True)
                else:
                    assert result["kernel_allowed"] == 1, result
                    print("FRESH_FRAME_ACCEPTED_BY_KERNEL",result["status"],flush=True)
            answer=bridge.exchange(conn,bridge.next("finish",[0,0,0,0,0]))
            assert answer["status"] == "finished",answer
            time.sleep(0.6)
    evidence["status"]="passed"
except Exception as error:
    evidence["error"]=str(error)
    raise
finally:
    if guest and guest.poll() is None:
        guest.terminate()
        guest.wait(timeout=8)
    (log_dir/"evidence.json").write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+"\n")
