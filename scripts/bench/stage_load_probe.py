"""Build a read-only load diagnostic on top of the sealed, matched carry images."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

REVISION = "load-evidence-v1"
BASE = "inode-reader-v1"
QIMG = Path.home() / ".local/opt/qemu-8.2.2/bin/qemu-img"
DEBUGFS = Path.home() / ".local/opt/e2fsprogs-1.47.2/sbin/debugfs"


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def change(content):
    # Hold only references during the timed sensor read. Format the trace after
    # the last real JOB_END and before the existing feedback writer runs.
    old = '    with FeedbackTrace("tool_load", policy.sample_interval_s) as trace:'
    new = '''    from .managed_tool_evidence import load_evidence
    with FeedbackTrace("tool_load", policy.sample_interval_s) as trace, load_evidence(trace, policy, accepted) as captured:'''
    line = "                last_state, last_assessment = read_tool_load(sdk, tool_refs, policy)"
    assert content.count(old) == content.count(line) == 1
    result = content.replace(old, new).replace(line, line + "\n                captured.append((now, last_assessment))")
    ast.parse(result)
    return result


LIFT_REVISION = "lift-window-v1"
HANDLER = "handlers/manipulator_motion.py"


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Unexpected content in preflight source")
    return text.replace(old, new)


def lift_probe(original):
    """Apply the acquisition deadline and log measured completion, for prelift only."""
    result = change(original)
    marker = " as captured:"
    result = once(result, marker, marker + """
        prelift = trace.info["task"] == "LiftHeldObject"
        if prelift:
            trace.info["load_deadline_ns"] = round(deadline * 1e9)""")
    marker = "            with trace.sample():"
    result = once(result, marker, """            if prelift and last_assessment is not None and monotonic() >= deadline:
                return last_state, last_assessment, 0
""" + marker)
    marker = "                captured.append((now, last_assessment))"
    result = once(result, marker, marker + """
                if prelift:
                    sampled = monotonic()
                    trace.info["last_load_read_ns"] = round(sampled * 1e9)
                    if sampled >= deadline:
                        from dataclasses import replace
                        late = replace(last_assessment, reasons=last_assessment.reasons + ("late_load_read",))
                        return last_state, late, 0""")
    ast.parse(result)
    return result


def lift_handler(original):
    """Use the measured dwell, not the last sample, and the skill's reason delimiter."""
    out = once(original, "state, load, _observed_ms = wait_for_confirmed_tool_engagement(",
               "state, load, observed_ms = wait_for_confirmed_tool_engagement(")
    out = once(out, """        if not attachment_intact:
            return self.failed(
                "LiftHeldObject",""", """        if attachment_intact and observed_ms < DEFAULT_TOOL_LOAD_POLICY.stable_duration_s * 1000:
            blocking_reasons.append("continuous_load_window_incomplete")
            attachment_intact = False
        if not attachment_intact:
            return self.failed(
                "LiftHeldObject",""")
    out = once(out, '+ ", ".join(blocking_reasons),', '+ "; ".join(blocking_reasons),')
    ast.parse(out)
    return out


JAW_REVISION = "jaw-stage-v1"
TRANSPORT = "managed_clearance_transport"


def stage_jaw(source):
    # A fresh post-request depth observation is still mandatory for each command.
    # Upload on the same connection before capture. Never retry a lost response.
    result = once(source, 'if SCOPE.get()[0] != "MoveEndEffector":',
                  'if SCOPE.get()[0] not in ("MoveEndEffector", "CloseUntilContact"):')
    for marker in ("expired_before_submit", "receipt_sha256", "confirmed=bool(status.in_hold",
                   "self.backend.hold", "FrameRejected", "channel.connection.close()"):
        if marker not in result:
            raise ValueError("Unrecognized clearance protocol")
    ast.parse(result)
    return result


STREAM_REVISION = "load-stream-v1"


def stream_probe(original):
    """Keep a single connection inside a lift preflight. No state survives one read."""
    result = lift_probe(original)
    helper = '''from contextlib import contextmanager


@contextmanager
def _lift_reader(trace, sdk, tool_refs, policy):
    if trace.info["task"] != "LiftHeldObject":
        yield lambda: read_tool_load(sdk, tool_refs, policy)
        return
    import json
    from .managed_clearance_transport import ClearanceTransport
    from semantic_robot_sdk_core.errors import BackendUnavailable
    backend = sdk.state.backend
    robot = sdk.state.robot_id
    backend._check_robot(robot)
    channel = ClearanceTransport(backend, None, None, None)
    path = backend._robot_path("state")
    receipts = trace.info["lift_state_reads"] = []
    last_socket = None
    generation = None

    def fresh():
        nonlocal last_socket, generation
        start = monotonic()
        response, raw = channel.request("GET", path, None)
        end = monotonic()
        current = channel.connection.sock
        state = backend._decode_robot_state(json.loads(raw))
        if state.robot_id != robot or (generation is not None and state.generation != generation):
            raise BackendUnavailable("Unexpected robot or generation during load preflight")
        generation = state.generation
        receipts.append(dict(request_ns=round(start*1e9), received_ns=round(end*1e9),
                             same_connection=current is not None and current is last_socket,
                             status=response.status, generation=generation, robot=robot,
                             observed_at=state.observed_at.isoformat()))
        last_socket = current
        return state, assess_tool_load(state, sdk.state.capabilities().tools, tool_refs, policy)

    try:
        yield fresh
    finally:
        channel.connection.close()


'''
    result = once(result, "def _wait_for_tool_load(", helper + "def _wait_for_tool_load(")
    result = once(result, " as captured:", " as captured, _lift_reader(trace, sdk, tool_refs, policy) as fresh_read:")
    result = once(result, "last_state, last_assessment = read_tool_load(sdk, tool_refs, policy)",
                  "last_state, last_assessment = fresh_read()")
    ast.parse(result)
    return result


FULL_REVISION = "load-window-v2"


def full_probe(original):
    """Carry the measured load duration through the observation-only path too."""
    result = stream_probe(original)
    result = once(result, 'prelift = trace.info["task"] == "LiftHeldObject"',
                  'timed_load = trace.info["task"] in ("LiftHeldObject", "VerifyToolLoad", "VerifyGrasp")')
    result = result.replace("if prelift", "if timed_load")
    result = once(result, 'trace.info["load_deadline_ns"] = round(deadline * 1e9)',
                  'trace.info["load_deadline_ns"] = round(deadline * 1e9)\n            trace.info["load_confirmed_ms"] = 0')
    result = once(result, '                    return last_state, last_assessment, observed_ms',
                  '                    trace.info["load_confirmed_ms"] = observed_ms\n                    return last_state, last_assessment, observed_ms')
    result = once(result, '    return _wait_for_tool_load(sdk, tool_refs, lambda load: load.safe, policy)',
                  """    state, load, observed_ms = _wait_for_tool_load(sdk, tool_refs, lambda load: load.safe, policy)
    if load.safe and observed_ms < policy.stable_duration_s * 1000:
        from dataclasses import replace
        load = replace(load, engaged=False, reasons=load.reasons + ("continuous_load_window_incomplete",))
    return state, load, observed_ms""")
    ast.parse(result)
    return result


SPAN_REVISION = "load-span-v1"


def span_probe(original):
    """Require the same consecutive samples to span the dwell on both clocks."""
    result = full_probe(original)
    result = once(result, '            trace.info["load_confirmed_ms"] = 0', '''            trace.info["load_confirmed_ms"] = 0
            trace.info["load_state_times"] = []
        first_state_time = previous_state_time = None''')
    result = once(result, '                    if sampled >= deadline:', '''                    state_time = last_state.observed_at
                    trace.info["load_state_times"].append(state_time.isoformat())
                    if (state_time.tzinfo is None or
                            (previous_state_time is not None and state_time <= previous_state_time)):
                        from dataclasses import replace
                        invalid = replace(last_assessment, reasons=last_assessment.reasons + ("invalid_load_state_time",))
                        return last_state, invalid, 0
                    previous_state_time = state_time
                    if sampled >= deadline:''')
    result = once(result, '                    stable_since = stable_since or now', '''                    stable_since = stable_since or now
                    if timed_load and first_state_time is None:
                        first_state_time = state_time''')
    result = once(result, '                    stable_since = None', '''                    stable_since = None
                    first_state_time = None''')
    result = once(result, '                    and now - stable_since >= policy.stable_duration_s',
                  '''                    and now - stable_since >= policy.stable_duration_s
                    and (not timed_load or
                         (state_time - first_state_time).total_seconds() >= policy.stable_duration_s)''')
    ast.parse(result)
    return result


ALIGN_REVISION = "placement-stream-v1"
ALIGN_MODULES = ("managed_placement", "mujoco")


def align_sdk(source):
    # Scope the fast path to this placement call, without replacing the SDK,
    # changing its scene decoding or intercepting POSTs (including hold).
    source = once(source, "class MujocoBackend:", """from contextvars import ContextVar as _ContextVar


class MujocoBackend:""")
    source = once(source, "    def __init__(", """    _alignment_get = _ContextVar("alignment_get", default=None)

    def __init__(""")
    marker = '        data = None if body is None else json.dumps(body).encode("utf-8")'
    source = once(source, marker, """        if method == "GET" and body is None:
            read = self._alignment_get.get()
            if read is not None:
                response = read(self, path)
                if response is not None:
                    return response
""" + marker)
    ast.parse(source)
    return source


def align_placement(source):
    marker = "    scene = sdk.state.scene_snapshot()"
    source = once(source, marker, '''    from time import monotonic_ns
    from urllib.parse import quote, parse_qs
    from .managed_clearance_transport import ClearanceTransport

    channel = ClearanceTransport(backend, None, invocation+":alignment", {})
    path = "/api/v1/scene-instances/" + quote(backend._scene_instance_id, safe="") + "/snapshot"
    depth = backend._robot_path("sensors", "camera.depth", "frames", "latest", "content")
    reads = []
    previous = None

    def request(origin, url):
        nonlocal previous
        if origin is not backend:
            return None
        base, _, query = url.partition("?")
        if url == path:
            kind = "geometry" if reads else "scene"
        elif base == depth and parse_qs(query).get("motion_command") == [invocation+":alignment"]:
            kind = "depth"
        else:
            return None
        sent = monotonic_ns()
        response, body = channel.request("GET", url, None)
        received = monotonic_ns()
        current = channel.connection.sock
        reads.append(dict(kind=kind, request_ns=sent, received_ns=received, status=response.status,
                          same_connection=current is not None and current is previous))
        previous = current
        return response, body

    scope = backend._alignment_get.set(request)
    try:
        return _read_targets(sdk, data, invocation, targets, expected, backend, reads)
    finally:
        backend._alignment_get.reset(scope)
        channel.connection.close()


def _read_targets(sdk, data, invocation, targets, expected, backend, reads):
    scene = sdk.state.scene_snapshot()''')
    source = once(source, '    finally:\n        log_after_dispatch(gate)',
                  '    finally:\n        gate["alignment_reads"] = reads\n        log_after_dispatch(gate)')
    ast.parse(source)
    return source


def align_module(name, source):
    return {"managed_placement": align_placement, "mujoco": align_sdk}[name](source)


OPEN_REVISION = "opening-stage-v1"
GATE = "managed_gate"


def opening_transport(source):
    """Use the existing per-command upload and commit path before moving either jaw."""
    result = once(stage_jaw(source), 'not in ("MoveEndEffector", "CloseUntilContact")',
                  'not in ("MoveEndEffector", "CloseUntilContact", "SetOpening")')
    ast.parse(result)
    return result


def opening_gate(source):
    """Require a fresh post-request depth observation for every opening command."""
    result = once(source, 'task in ("CloseUntilContact", "Release") and where == "motion"',
                  'task in ("CloseUntilContact", "Release", "SetOpening") and where == "motion"')
    for marker in ("backend.next_motion_depth(generation, reference)", "post_request_motion",
                   "hold_confirmed", "FRAME_IOCTL", "LIMIT_NS"):
        if marker not in result:
            raise ValueError("Unrecognized motion safety gate")
    ast.parse(result)
    return result


VERIFY_REVISION = "verify-stream-v1"


def verify_stream_probe(original):
    """Reuse transport only within one real VerifyToolLoad, with no state cache."""
    result = span_probe(original)
    result = once(result, '    if trace.info["task"] != "LiftHeldObject":',
                  '    if trace.info["task"] not in ("LiftHeldObject", "VerifyToolLoad"):')
    result = once(result, '    receipts = trace.info["lift_state_reads"] = []',
                  '''    field = "lift_state_reads" if trace.info["task"] == "LiftHeldObject" else "verify_state_reads"
    receipts = trace.info[field] = []''')
    ast.parse(result)
    return result


RELEASE_REVISION = "release-stage-v1"


def release_transport(source):
    """Pre-upload each Release command before its own fresh frame and bound commit."""
    result = once(opening_transport(source), 'not in ("MoveEndEffector", "CloseUntilContact", "SetOpening")',
                  'not in ("MoveEndEffector", "CloseUntilContact", "SetOpening", "Release")')
    ast.parse(result)
    return result


LIFT_STAGE_REVISION = "lift-stage-v1"
CARRY_GRASP_REVISION = "carry-grasp-v1"


def carry_grasp_probe(original):
    """Extend the existing lift-stage reader to each post-lift load verification."""
    from audit_grasp_stream import instrument
    return instrument(verify_stream_probe(original))


def lift_transport(source):
    """Use the already bound one-command connection for each lift, once."""
    result = once(release_transport(source), '"SetOpening", "Release")',
                  '"SetOpening", "Release", "LiftHeldObject")')
    ast.parse(result)
    return result


def lift_gate(source):
    """Bind a new depth publication after upload to this lift's own command."""
    result = once(opening_gate(source), '("CloseUntilContact", "Release", "SetOpening") and where == "motion"',
                  '("CloseUntilContact", "Release", "SetOpening", "LiftHeldObject") and where == "motion"')
    ast.parse(result)
    return result


REPLAN_REVISION = "carry-replan-v1"
GRASP_ZIP = "grasp-object-0.4.23.zip"
GRASP_PARENT_SHA = "f93b5192e041eaf091b00b2bb9561be427a7a754707309cf1b64e2ec6df25187"


def replan_archive(data):
    """Keep the motion plan and gates. Renew the second arm's geometry after opening."""
    import io
    import zipfile
    assert hashlib.sha256(data).hexdigest() == GRASP_PARENT_SHA
    buf = io.BytesIO()
    member = "scripts/skill.py"
    with zipfile.ZipFile(io.BytesIO(data)) as src:
        assert len(set(src.namelist())) == len(src.namelist())
        payload = {f: src.read(f) for f in src.namelist()}
        before = payload[member].decode()
        prefix = '''async def _refresh_after_open(ctx, controller, skill_input, state, candidate, primary_side):
    """Only plan the as-yet unsent secondary corridor. Never repeat opening or pulling."""
    primary_ref = controller.tool_ref_for_side(candidate, primary_side)
    secondary_side = "right" if primary_side == "left" else "left"
    secondary_ref = controller.tool_ref_for_side(candidate, secondary_side)
    key = f"grasp:reengage:{state.plan_revision}:after-open"
    located = await ctx.execute(key + ":observe", controller.locate_target(skill_input))
    _remember_result_evidence(state, located)
    observation = _find_observation(located, "target_pose")
    target = _parse_value(observation, TargetPoseValue)
    if (located.status != "succeeded" or observation is None or target is None
            or target.object_ref != skill_input.object_ref
            or not target.identity_confidence >= MINIMUM_TARGET_CONFIDENCE):
        return None
    revision = observation.revision or target.pose.revision
    if not revision or revision == state.target_revision or observation.id == state.target_observation_ref:
        return None
    _remember_evidence(state, observation.evidence_refs)
    generated = await ctx.execute(
        key + ":candidates:" + revision,
        controller.generate_candidates(
            skill_input, target_pose=target.pose, object_extent_m=target.extent_m,
            target_revision=revision, active_strategy="direct_bilateral",
            engaged_tool_ref=primary_ref,
        ),
    )
    _remember_result_evidence(state, generated)
    obs = _find_observation(generated, "grasp_candidates")
    value = _parse_value(obs, GraspCandidatesValue)
    if (generated.status != "succeeded" or obs is None or value is None
            or value.target_revision != revision):
        return None
    _remember_evidence(state, obs.evidence_refs)
    for item in _rank_candidates(value.candidates, "direct_bilateral"):
        if (item.strategy != "direct_bilateral" or item.object_ref != skill_input.object_ref
                or item.observation_revision != revision or item.candidate_id != candidate.candidate_id
                or item.tool_targets != candidate.tool_targets):
            continue
        # Compare the actual command parameters. The second action is never executed.
        expected = controller.open_tools(skill_input, candidate=candidate, tool_refs=[secondary_ref])
        fresh = controller.open_tools(skill_input, candidate=item, tool_refs=[secondary_ref])
        if expected.parameters == fresh.parameters:
            return item
    return None


'''
        anchor = "async def _execute_secondary_engagement("
        before = once(before, anchor, prefix + anchor)
        old = '''    actions = controller.plan_secondary_engagement(
        skill_input,
        candidate=candidate,
        primary_side=primary_side,
        target_revision=state.target_revision or "",
    )
    # 第二侧此前保持自然待机位。'''
        new = '''    # Keep the original checkpoint and the idempotency keys through pregrasp.
    # The existing insert planner checkpoints its own observation afterwards.
    corridor_revision = state.target_revision or ""
    if candidate.strategy == "direct_bilateral":
        corridor = await _refresh_after_open(
            ctx, controller, skill_input, state, candidate, primary_side,
        )
        if corridor is None:
            await _request_agent_decision(
                ctx, skill_input, state,
                reason="第二侧调开度后缺少与已执行开度一致的新定位和路径",
                details={"failure_phase": "secondary_approach", "physical_effect": "possible"},
            )
            return False
        candidate = corridor
        corridor_revision = candidate.observation_revision

'''
        after = once(before, old, new + old.replace('state.target_revision or ""', 'corridor_revision'))
        ast.parse(after)
        with zipfile.ZipFile(buf, "w") as out:
            out.comment = src.comment
            for info in src.infolist():
                out.writestr(info, after.encode() if info.filename == member else payload[info.filename])
    with zipfile.ZipFile(io.BytesIO(buf.getvalue())) as check:
        assert check.namelist() == list(payload)
        assert [n for n in payload if payload[n] != check.read(n)] == [member]
    return buf.getvalue()


def stage(work, group, *, window=False, jaw=False, stream=False, full=False, span=False, align=False, opening=False, verify=False, release=False, lift_stage=False, carry_grasp=False, replan=False):
    root = read(work.parent/"D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
    parent = read(work/"ce-validation"/BASE/group/"seal.json")
    assert parent["verified"] and parent["group"] == group and parent["measurement_revision"] == BASE
    base = Path(parent["image"])
    assert sha(base) == parent["top_sha256"] and base.stat().st_ino == parent["image_inode"]
    carry_grasp = carry_grasp or replan
    lift_stage = lift_stage or carry_grasp
    release = release or lift_stage
    verify = verify or release
    opening = opening or verify
    align = align or opening
    span = span or align
    full = full or span
    revision = (REPLAN_REVISION if replan else CARRY_GRASP_REVISION if carry_grasp else LIFT_STAGE_REVISION if lift_stage else RELEASE_REVISION if release else VERIFY_REVISION if verify else OPEN_REVISION if opening else ALIGN_REVISION if align else SPAN_REVISION if span else FULL_REVISION if full
                else STREAM_REVISION if stream else JAW_REVISION if jaw else LIFT_REVISION if window else REVISION)
    stream = stream or full
    jaw = jaw or stream
    window = window or jaw
    dest = work/"ce-validation"/revision/group
    dest.mkdir(parents=True, exist_ok=False)
    image = dest/"seed.img"
    helper = Path("platform/guest/managed_tool_evidence.py").resolve()
    modules = {}
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        folder = Path(tmp)
        raw = folder/"image.raw"
        subprocess.run([QIMG, "convert", "-f", "qcow2", "-O", "raw", base, raw], check=True)

        def debug(cmd, write=False):
            args = [DEBUGFS] + (["-w"] if write else []) + ["-R", cmd, raw]
            return subprocess.run(args, check=True, capture_output=True).stdout

        package = root + "/r1pro_abilities/"
        files = ["tool_load", "managed_tool_evidence"]
        if window:
            files.append(HANDLER)
        if jaw:
            files.append(TRANSPORT)
        if align:
            files.extend(ALIGN_MODULES)
        if opening:
            files.append(GATE)
        for name in files:
            path = package + (name if name == HANDLER else name + ".py")
            if name == "mujoco":
                path = root + "/semantic_robot_sdk_r1pro/backends/mujoco.py"
            previous = debug("cat " + path)
            if name == "tool_load":
                assert previous and (group != "joint" or hashlib.sha256(previous).hexdigest() == parent["modules"][name]["after"])
                (dest/"tool_load.original.py").write_bytes(previous)
                transform = (carry_grasp_probe if carry_grasp else verify_stream_probe if verify else span_probe if span else full_probe if full
                             else stream_probe if stream else lift_probe if window else change)
                content = transform(previous.decode()).encode()
            elif name in ALIGN_MODULES:
                assert hashlib.sha256(previous).hexdigest() == parent["modules"][name]["after"]
                (dest/(name+".original.py")).write_bytes(previous)
                content = align_module(name, previous.decode()).encode()
            elif name == GATE:
                assert hashlib.sha256(previous).hexdigest() == parent["modules"][name]["after"]
                (dest/"managed_gate.original.py").write_bytes(previous)
                content = (lift_gate if lift_stage else opening_gate)(previous.decode()).encode()
            elif name == TRANSPORT:
                assert hashlib.sha256(previous).hexdigest() == parent["modules"][name]["after"]
                (dest/"transport.original.py").write_bytes(previous)
                content = (lift_transport if lift_stage else release_transport if release else opening_transport if opening else stage_jaw)(previous.decode()).encode()
            elif name == HANDLER:
                assert hashlib.sha256(previous).hexdigest() == parent["modules"][name]["after"]
                (dest/"manipulator_motion.original.py").write_bytes(previous)
                content = lift_handler(previous.decode()).encode()
            else:
                assert not previous
                content = helper.read_bytes()
            local = folder/Path(path).name
            local.write_bytes(content)
            ast.parse(content)
            if previous:
                debug("rm " + path, True)
            debug("write " + str(local) + " " + path, True)
            assert debug("cat " + path) == content
            cache = str(Path(path).parent / "__pycache__" / (Path(path).stem + ".cpython-313.pyc"))
            if debug("stat " + cache):
                debug("rm " + cache, True)
            assert not debug("stat " + cache)
            modules[name] = dict(before=hashlib.sha256(previous).hexdigest() if previous else None, after=sha(local))
        if replan:
            location = "/opt/embodied-platform/robot-skills/" + GRASP_ZIP
            old_zip = debug("cat " + location)
            (dest/GRASP_ZIP).write_bytes(old_zip)
            revised = replan_archive(old_zip)
            f = folder/GRASP_ZIP
            f.write_bytes(revised)
            debug("rm " + location, True)
            debug("write " + str(f) + " " + location, True)
            assert debug("cat " + location) == revised
            modules[GRASP_ZIP] = dict(before=GRASP_PARENT_SHA, after=sha(f))
        solver = debug("cat " + root + "/semantic_robot_sdk_r1pro/providers/local_kinematics.py")
        assert hashlib.sha256(solver).hexdigest() == parent["original_solver_sha256"]
        subprocess.run([QIMG,"create","-q","-f","qcow2","-F","raw","-b",raw,image],check=True)
        subprocess.run([QIMG,"rebase","-q","-f","qcow2","-F","qcow2","-b",base,image],check=True)
        subprocess.run([QIMG,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
        chain=json.loads(subprocess.check_output([QIMG,"info","--backing-chain","--output=json",image]))
        assert Path(chain[0]["full-backing-filename"]).samefile(base)
        assert sha(base) == parent["top_sha256"]
    seal = dict(parent, measurement_revision=revision, image=str(image), image_inode=image.stat().st_ino,
                top_sha256=sha(image), chain=chain, bytes_allocated=image.stat().st_blocks*512,
                modules={**parent["modules"], **modules}, measurement_modules={**parent["measurement_modules"], **modules},
                load_probe_parent=parent["top_sha256"], load_probe=modules)
    with (dest/"seal.json").open("x") as stream:
        json.dump(seal, stream, indent=2)
    print(group, seal["top_sha256"][:14], modules["tool_load"]["after"][:14],flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("group",choices=("joint","independent"))
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--lift-window", action="store_true")
    group.add_argument("--stage-jaw", action="store_true")
    group.add_argument("--lift-stream", action="store_true")
    group.add_argument("--full-window", action="store_true")
    group.add_argument("--state-span", action="store_true")
    group.add_argument("--placement-stream", action="store_true")
    group.add_argument("--opening-stage", action="store_true")
    group.add_argument("--verify-stream", action="store_true")
    group.add_argument("--release-stage", action="store_true")
    group.add_argument("--lift-stage", action="store_true")
    group.add_argument("--carry-grasp", action="store_true")
    group.add_argument("--carry-replan", action="store_true")
    args = parser.parse_args()
    stage(Path("build/bench/D2-opt2-integration").resolve(),args.group,window=args.lift_window,jaw=args.stage_jaw,stream=args.lift_stream,full=args.full_window,span=args.state_span,align=args.placement_stream,opening=args.opening_stage,verify=args.verify_stream,release=args.release_stage,lift_stage=args.lift_stage,carry_grasp=args.carry_grasp,replan=args.carry_replan)
