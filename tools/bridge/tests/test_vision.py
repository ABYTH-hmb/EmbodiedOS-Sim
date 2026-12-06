"""Validate the host camera envelope without an installed simulator."""

from datetime import datetime, timedelta, timezone
from io import BytesIO
import json
from pathlib import Path
import sys
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mission import Mission
from verify import Bridge
from vision import VisionChannel, extract_rgb, verify_visual_servo


class CameraEnvelope(unittest.TestCase):
    def test_raw_pixels_are_sampled_without_color_conversion(self):
        descriptor = b"{'descr': '|u1', 'fortran_order': False, 'shape': (480, 640, 3), }\n"
        image = bytearray(480 * 640 * 3)
        first = (2 * 640 + 2) * 3
        last = (478 * 640 + 638) * 3
        image[first:first + 3] = b"\xfe\x01\x17"
        image[last:last + 3] = b"\x33\xdc\x22"
        prefix = b"\x93NUMPY\x01\x00" + len(descriptor).to_bytes(2, "little")
        rgb = extract_rgb(prefix + descriptor + image, 640, 480)
        self.assertEqual(len(rgb), 57600)
        self.assertEqual(rgb[:6], b"\xfe\x01\x17\x00\x00\x00")
        self.assertEqual(rgb[-3:], b"\x33\xdc\x22")
        for corrupt in (prefix + descriptor + image[:-1],
                        prefix + descriptor.replace(b"|u1", b"|i1") + image,
                        b"\x93NUMPY\x01\x00\xff\xff" + descriptor + image):
            with self.assertRaises(ValueError):
                extract_rgb(corrupt, 640, 480)

    def test_capture_rejects_frames_if_runtime_switches_scene_mid_read(self):
        scene = Mock(scene_id="approved")
        scene.http.open.side_effect = [
            BytesIO(b'{"active_instance_id":"approved"}'),
            BytesIO(b'{}'),
            BytesIO(b'{"active_instance_id":"different"}'),
        ]
        channel = VisionChannel(None, "http://127.0.0.1:8036")
        with self.assertRaisesRegex(ValueError, "approved scene"):
            channel.capture(scene)

    def test_camera_failure_holds_without_issuing_fixture_motion(self):
        scene = Mock()
        scene.pose.return_value = ([0, 0], 0.0)
        channel = Mock()
        channel.request.side_effect = TimeoutError("camera unavailable")
        with self.assertRaises(TimeoutError):
            verify_visual_servo(scene, Mock(), Mock(), channel, {})
        self.assertEqual(scene.hold.call_count, 2)
        scene.apply.assert_not_called()


    def test_expiry_after_guest_approval_releases_the_unissued_manipulation(self):
        scene = Mock(scene_id="approved", generation=3)
        execution = {"id": "rex-test", "project_id": "proj-test", "skill_name": "grasp-object",
                     "skill_version": "0.4.23", "input": {"object_ref": "tote"}}
        step = {"phase": "dispatch", "operation": "arm.follow", "action_key": "arm",
                "physical": True, "digest": "a" * 64}
        bridge = Bridge(None, "fixture", {"exchanges": []})
        frame = {"host_crc32": 77,
                 "observed_at": (datetime.now(timezone.utc) - timedelta(seconds=2)).isoformat()}
        reply = {"status": "mission_dispatch", "kernel_allowed": 1, "vision_age_ms": 1000,
                 "vision": {"crc32": 77}, "next": [2, 1], "digest": "a" * 64}
        camera = Mock()
        camera.exchange_frame.return_value = reply, frame
        bridge.exchange = Mock(return_value={"status": "mission_recover"})
        conn = object()

        with TemporaryDirectory() as output:
            mission = Mission(execution, scene, Path(output))
            with self.assertRaisesRegex(RuntimeError, "expired before dispatch"):
                mission.relay(bridge, conn, step, scene, camera)

        _, _, _, request = camera.exchange_frame.call_args.args
        payload = json.loads(request[4:])
        self.assertEqual(payload["action"], "mission")
        self.assertEqual(payload["vision_required"], 1)
        self.assertEqual(payload["arguments"], [2, 1, 0, 0, 1])
        _, cancellation = bridge.exchange.call_args.args
        payload = json.loads(cancellation[4:])
        self.assertEqual(payload["arguments"], [3, 1, 2, 0, 1])
        self.assertEqual(payload["operation"], "arm.follow")
        self.assertNotIn("vision_required", payload)


if __name__ == "__main__":
    unittest.main()
