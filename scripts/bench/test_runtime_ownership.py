"""Exercise benchmark readiness without interacting with any live project."""
import unittest

from common import SemanticClient, SemanticError


class Checkpoint(Exception):
    """Test stub reached the normal scene-creation path."""


class StubClient(SemanticClient):
    def __init__(self, runtime_views):
        self.token = "test"
        self.project_id = "bench-project"
        self.instance_id = ""
        self.timeout = 1
        self.ready_timeout = 1
        self.runtime_views = iter(runtime_views)
        self.runtime_writes = []
        self.project_writes = []

    def runtime(self, method, path, data=None, **kwargs):
        if method == "GET" and path == "/api/v1/runtime":
            return next(self.runtime_views)
        self.runtime_writes.append((method, path))
        raise AssertionError("Readiness must not issue a raw runtime write")

    def api(self, method, path, data=None, **kwargs):
        if method != "GET":
            self.project_writes.append((method, path))
        if path.endswith("/runtime-preference"):
            return {"runtime_profile_id": "native-mujoco"}
        if path.endswith("/simulation/snapshot"):
            return {"simulation": {"instance": {}}}
        if path.endswith("/simulation/project-scenes"):
            raise Checkpoint
        return {}


class RuntimeOwnershipTests(unittest.TestCase):
    def test_existing_foreign_scene_is_left_alone(self):
        c = StubClient([{"state": "busy", "active_instance_id": "foreign"}] * 2)
        with self.assertRaisesRegex(SemanticError, "different project"):
            c.ensure_ready()
        self.assertFalse(c.project_writes)
        self.assertFalse(c.runtime_writes)

    def test_new_foreign_scene_during_wait_is_left_alone(self):
        c = StubClient([{}, {"state": "busy", "active_instance_id": "foreign"}])
        with self.assertRaisesRegex(SemanticError, "different project"):
            c.ensure_ready()
        self.assertFalse(c.runtime_writes)

    def test_free_runtime_can_reach_scene_creation(self):
        c = StubClient([{}, {}])
        with self.assertRaises(Checkpoint):
            c.ensure_ready()
        self.assertFalse(c.runtime_writes)


if __name__ == "__main__":
    unittest.main()
