#!/usr/bin/env python3
"""robot-helper.py — robot.sh 的 Python 辅助（stdin 进 JSON，argv 进模式）"""
import sys, json, math, time

def main():
    mode = sys.argv[1]
    data = json.load(sys.stdin)
    if mode == "pose":
        s = data["state"]
        p = s["base_pose"]["position"]; q = s["base_pose"]["quaternion_xyzw"]
        x, y = p[0], p[1]
        a, b, c, d = q
        yaw = math.atan2(2*(d*c+a*b), 1-2*(b*b+c*c))
        print(f"{x:.4f} {y:.4f} {yaw:.4f}")
    elif mode == "mkcmd":
        cmd, arg, x, y, yaw = sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5]), float(sys.argv[6])
        if cmd == "fwd":   tx, ty, tyaw, dur = x+arg, y, yaw, max(2, arg/0.15)
        elif cmd == "back": tx, ty, tyaw, dur = x-arg, y, yaw, max(2, arg/0.15)
        elif cmd == "left": tx, ty, tyaw, dur = x, y, yaw+math.radians(arg), max(2, abs(arg)/45)
        else:               tx, ty, tyaw, dur = x, y, yaw-math.radians(arg), max(2, abs(arg)/45)
        pts = [{"time_from_start_seconds": 0, "positions": {"x": x, "y": y, "yaw": yaw}},
               {"time_from_start_seconds": dur, "positions": {"x": tx, "y": ty, "yaw": tyaw}}]
        print(json.dumps({"command_id": f"rc-{int(time.time())}", "scene_generation": 1,
                          "type": "base_trajectory", "timeout_seconds": dur+60,
                          "base_trajectory": {"frame_id": "world", "points": pts}}))
    elif mode == "field":
        print(json.dumps(data).encode().decode())  # passthrough unused
    elif mode == "cid":
        print(data["command_id"])
    elif mode == "dur":
        print(f"{data['base_trajectory']['points'][1]['time_from_start_seconds']:.0f}")
    elif mode == "status":
        print(data["command"]["status"])
    elif mode == "istate":
        print(data["instance"]["state"])
    elif mode == "iid":
        print(data["instance"]["instance_id"])
    elif mode == "delta":
        x, y, yaw, nx, ny, nyaw = map(float, sys.argv[2:8])
        print(f"位移 dx={(nx-x)*1000:.0f}mm dy={(ny-y)*1000:.0f}mm 转向={math.degrees(nyaw-yaw):.1f}°")

if __name__ == "__main__":
    main()
