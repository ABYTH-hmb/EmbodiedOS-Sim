"""Validate the host camera envelope without an installed simulator."""

from io import BytesIO
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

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


if __name__ == "__main__":
    unittest.main()
