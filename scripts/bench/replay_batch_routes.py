"""Independently recompute the two guest route batches from their saved native scene snapshot."""
import hashlib
import inspect
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

from semantic_robot_sdk_r1pro.providers.local_navigation_algorithms import astar, smooth_path
from semantic_robot_sdk_r1pro.providers.navigation_map import RuntimeSceneNavigationMapSource


def replay(directory):
    cfg=json.loads((directory/"input.json").read_text())
    snapshot=(directory/"map-snapshot.json").read_bytes()
    route="/api/v1/scene-instances/"+cfg["scene"]+"/snapshot"
    class ArchivedMap(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path!=route:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Length",str(len(snapshot)))
            self.end_headers()
            self.wfile.write(snapshot)
        def log_message(self,*args):
            pass
    endpoints=[tuple(x) for x in cfg["endpoints"]]
    with HTTPServer(("127.0.0.1",0),ArchivedMap) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            provider=RuntimeSceneNavigationMapSource(f"http://127.0.0.1:{server.server_port}",cfg["scene"])
            grid=provider.get_occupancy(robot_id=cfg["robot_id"],
                    state=SimpleNamespace(generation=cfg["generation"],base_pose=SimpleNamespace(position=endpoints[0])),
                    goal=SimpleNamespace(frame_id="world",position=endpoints[1]))
        finally:
            server.shutdown()
            thread.join()
    routes=[]
    for start,goal in (endpoints,endpoints[::-1]):
        path=astar(grid,start,goal)
        routes.append(dict(waypoints=smooth_path(path,grid),cells=len(path)))
    digests=[]
    for worker in range(2):
        digest=hashlib.sha256()
        for i in range(cfg["batch_size"]):
            digest.update(json.dumps(routes[(worker+i)%2]["waypoints"],separators=(",",":")).encode())
        digests.append(digest.hexdigest())
    return dict(snapshot_sha256=hashlib.sha256(snapshot).hexdigest(),routes=routes,batch_digests=digests,
                sdk_sha256={obj.__name__:hashlib.sha256(Path(inspect.getfile(obj)).read_bytes()).hexdigest()
                            for obj in (astar,RuntimeSceneNavigationMapSource)},
                grid_digest=hashlib.sha256(json.dumps(sorted(grid.occupied),separators=(",",":")).encode()).hexdigest())


if __name__=="__main__":
    print(json.dumps(replay(Path(sys.argv[1]))))
