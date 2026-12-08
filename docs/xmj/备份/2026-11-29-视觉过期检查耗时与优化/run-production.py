import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path.cwd() / "tools/bridge"))
from bench_vision_control import main
from prepared_guest import load, signature
from verify import SemanticScene

parser = argparse.ArgumentParser(add_help=False)
parser.add_argument("--manifest", type=Path, required=True)
args, _ = parser.parse_known_args()
manifest = json.loads(args.manifest.read_text())
output = args.manifest.resolve().parent
image = output / "rootfs.img"
assert Path(manifest["artifacts"]["system_rootfs"]["path"]) == image
assert image.is_file() and (output / "edge-agent-production").is_file()
program = "/usr/bin/embodied-edge-agent"
with (output / "production-image.log").open("w") as log:
    for operation in (f"rm {program}", f"write {output / 'edge-agent-production'} {program}", f"stat {program}"):
        subprocess.run(["debugfs", "-w", "-R", operation, str(image)], check=True,
                       stdout=log, stderr=subprocess.STDOUT)
manifest["artifacts"]["system_rootfs"] = signature(image)
args.manifest.write_text(json.dumps(manifest, indent=2) + "\n")
assert load(args.manifest) == manifest

for attempt in range(15):
    try:
        SemanticScene("http://127.0.0.1:3000/api/v1",
                      Path.home()/".local/share/semantic/configs/secrets.json")
        break
    except RuntimeError as error:
        if "select the running local R1 Pro" not in str(error) or attempt == 14:
            raise
        time.sleep(2)

main()
