"""Read a live MuJoCo scene using the same SDK occupancy map used by the native S4 planners."""
import hashlib
import inspect
import json
import sys
from pathlib import Path
from types import SimpleNamespace

from semantic_robot_sdk_r1pro.providers.navigation_map import RuntimeSceneNavigationMapSource


def map_digest(endpoint, cfg, generation):
    a, b = cfg["endpoints"]
    source = RuntimeSceneNavigationMapSource(endpoint, cfg["scene"])
    state = SimpleNamespace(generation=generation, base_pose=SimpleNamespace(position=a))
    grid = source.get_occupancy(robot_id=cfg["robot_id"], state=state, goal=SimpleNamespace(frame_id="world", position=b))
    data = json.dumps(sorted(grid.occupied), separators=(",", ":")).encode()
    return dict(grid_digest=hashlib.sha256(data).hexdigest(), origin=list(grid.origin_xy), width=grid.width,
                height=grid.height, resolution_m=grid.resolution_m, occupied=len(grid.occupied),
                sdk_sha256=hashlib.sha256(Path(inspect.getfile(RuntimeSceneNavigationMapSource)).read_bytes()).hexdigest())


if __name__=="__main__":
    print(json.dumps(map_digest(sys.argv[1],json.loads(Path(sys.argv[2]).read_text()),int(sys.argv[3]))))
