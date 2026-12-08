#!/usr/bin/env python3
"""render-pilot-config.py — 从场景机器人描述符渲染 robot-deployment.yaml
用法: render-pilot-config.py <desc.json> <bundle.yaml> <model-registry.json> <输出yaml>
"""
import json, sys

desc_path, bundle_path, registry_path, out_path = sys.argv[1:5]
desc = json.load(open(desc_path))["robots"][0]
bundle = __import__("yaml").safe_load(open(bundle_path))
robot_spec = bundle["spec"]["robot"]
opts = robot_spec.get("defaultSDKOptions", {})

tools = desc.get("tools", [])
def q(s): return '"' + str(s).replace('\\', '\\\\').replace('"', '\\"') + '"'

lines = []
A = lines.append
A("api_version: 1")
A("robot:")
A(f"  id: {q(desc['robot_id'])}")
A(f"  display_name: {q('R1 Pro')}")
A(f"  model: {q(desc['model'])}")
A(f"  backend: {q(desc['backend'])}")
A("  sdk:")
A(f"    package: {q(desc['sdk_package'])}")
A(f"    endpoint: {q(desc['endpoint'])}")
A(f"    backend_profile: {q(desc['backend_profile'])}")
A(f"    firmware_profile: {q(desc.get('firmware_profile') or 'r1pro-tote-mujoco-v1')}")
A(f"    scene_instance_id: {q(desc['scene_instance_id'])}")
A("    providers:")
A("      kinematics: local")
A("      motion: local")
A("      navigation: local")
A("    options: " + json.dumps(opts, ensure_ascii=False))
A("  frames:")
A("    world: world")
A("    base: base_link")
A("    end_effectors:")
for t in tools:
    A(f"      {t['side']}: {q(t['frame'])}")
A("  tools:")
for t in tools:
    A(f"    - tool_ref: {q(t['tool_ref'])}")
    A(f"      side: {q(t['side'])}")
    A(f"      kind: {q(t['kind'])}")
    A(f"      frame: {q(t['frame'])}")
    A(f"      joint: {q(t.get('joint',''))}")
    A(f"      travel_m: {t.get('travel_m', 0.039)}")
    A(f"      normal_force_n: {t.get('normal_force_n', 60)}")
    A(f"      maximum_force_n: {t.get('maximum_force_n', 120)}")
A("  kinematics:")
A(f"    urdf_path: {q(desc['urdf_path'])}")
A("    package_directories: " + json.dumps(desc["package_directories"]))
A("    controlled_joint_groups:")
A("      left: [torso, left_arm]")
A("      right: [torso, right_arm]")
A("    disabled_collision_pairs:")
A("      - [left_tote_hook, left_tote_clamp]")
A("      - [right_tote_hook, right_tote_clamp]")
A("    named_postures:")
A("      travel:")
for j in ["torso_joint1","torso_joint2","torso_joint3","torso_joint4",
          "left_arm_joint1","left_arm_joint2","left_arm_joint3","left_arm_joint4",
          "left_arm_joint5","left_arm_joint6","left_arm_joint7",
          "right_arm_joint1","right_arm_joint2","right_arm_joint3","right_arm_joint4",
          "right_arm_joint5","right_arm_joint6","right_arm_joint7"]:
    A(f"        {j}: 0.0")
A("  safety:")
A("    maximum_base_speed: 0.4")
A("    maximum_joint_speed: 0.5")
A("    carrying_motion_scale: 0.25")
A("ability_framework:")
A(f"  endpoint: {q('http://127.0.0.1:18110')}")
A("  managed_by_instance: true")
A("abilities:")
A("  navigation: {}")
A("  manipulator_motion:")
A("    coordination: synchronized")
A("  end_effector:")
A("    default_tools:")
A("      - component://tool/left")
A("      - component://tool/right")
A("  robot_state: {}")
A("  sensor_capture: {}")
A("  object_perception:")
A(f"    model_registry_path: {q(registry_path)}")
A("  grasp_planning:")
A(f"    model_registry_path: {q(registry_path)}")
A("    transport_object_offset_base_m: [0.65, 0.0, 0.62]")
A("pilot:")
A(f"  id: {q('pilot-r1pro-starry-1')}")
A(f"  robot_skill_directory: {q('/home/xmj18/EmbodiedOS/pilot-home/skills')}")
A("  worker_timeout_seconds: 30")
A("  heartbeat_interval_seconds: 2")
A("  allow_ability_debug: true")
A("robot_skills:")
A("  - name: grasp-object")
A("    version: 0.4.23")
A("    enabled: true")
A("  - name: semantic-navigation")
A("    version: 0.4.7")
A("    enabled: true")
A("  - name: place-object")
A("    version: 0.4.42")
A("    enabled: true")

open(out_path, "w").write("\n".join(lines) + "\n")
print(f"已渲染 {out_path}（{len(lines)} 行）")
