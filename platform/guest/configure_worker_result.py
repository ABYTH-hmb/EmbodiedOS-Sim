"""Install compact reporting guidance in the native non-robot worker profiles before loading them."""
import hashlib
import json
from pathlib import Path
import sys

import yaml


GUIDANCE = """## 返回任务结果

完成当前子任务后，按原有结果契约返回一个完整的 JSON 对象。summary 简要说明观察到的结论，evidence 只列该结论所需的执行或回执编号、带单位的测量值及其来源。长地图快照、工具原文和对话历史用已有记录编号引用。证据不足时直接说明缺少什么。不要为整理报告再次执行已经完成的动作。"""


def configure(config_path):
    config = yaml.safe_load(config_path.read_text())
    profiles = Path(config["agents"]["profiles_dir"])
    if not profiles.is_absolute():
        profiles = (config_path.parent / profiles).resolve()
    records = []
    for spec in sorted(profiles.glob("*/role.yaml")):
        role = yaml.safe_load(spec.read_text())
        if role["mode"] != "worker" or role["name"] == "robot":
            continue
        instructions = (spec.parent / role["instruction_file"]).resolve()
        if instructions.parent != spec.parent.resolve():
            raise ValueError("Worker instruction file outside its role directory")
        body = instructions.read_text()
        tail = "\n\n" + GUIDANCE + "\n"
        original = body[:-len(tail)] if body.endswith(tail) else body
        updated = original + tail
        if body != updated:
            instructions.write_text(updated)
        digest = lambda data: hashlib.sha256(data.encode()).hexdigest()
        records.append(dict(role=role["name"], original_sha256=digest(original),
                            installed_sha256=digest(instructions.read_text()), guidance_sha256=digest(GUIDANCE)))
    if not records:
        raise ValueError("No native non-robot worker profiles found")
    return records


if __name__ == "__main__":
    records = configure(Path(sys.argv[1]))
    receipt = Path("/tmp/embodied-ability-worker-profile.jsonl")
    receipt.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in records))
    for record in records:
        print("EMBODIED_WORKER_RESULT " + json.dumps(record, sort_keys=True), flush=True)
