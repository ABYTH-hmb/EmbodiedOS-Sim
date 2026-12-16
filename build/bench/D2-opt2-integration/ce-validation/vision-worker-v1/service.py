# Copyright 2026 InsightOS
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""七类 R1 Pro Ability 的公共调用入口。

公共层只处理严格输入、Robot 归属、幂等 invocation 和执行恢复。各 Ability
自己的业务判断放在独立 Handler 中，避免再次形成一个包含整台机器人的大分派器。
"""

from __future__ import annotations

from importlib import import_module
from pathlib import Path
from threading import RLock
from typing import TYPE_CHECKING, Any, Mapping

from .catalog import TASKS, AbilityRole

if TYPE_CHECKING:
    from pydantic import BaseModel
    from semantic_robot_sdk_r1pro import R1ProSDK

    from .models import ModelProfileRegistry


_HANDLERS = {
    AbilityRole.NAVIGATION: "NavigationHandler",
    AbilityRole.MANIPULATOR_MOTION: "ManipulatorMotionHandler",
    AbilityRole.END_EFFECTOR: "EndEffectorHandler",
    AbilityRole.ROBOT_STATE: "RobotStateHandler",
    AbilityRole.SENSOR_CAPTURE: "SensorCaptureHandler",
    AbilityRole.OBJECT_PERCEPTION: "ObjectPerceptionHandler",
    AbilityRole.GRASP_PLANNING: "GraspPlanningHandler",
}


def _handler_type(role):
    return getattr(import_module(".handlers", __package__), _HANDLERS[role])


def prepare_role(role):
    # Called from on_start, after the official heartbeat manager is running.
    for module in ("semantic_robot_sdk_r1pro", ".execution", ".task_models"):
        import_module(module, __package__)
    _handler_type(role)


class R1ProAbilityService:
    """一个实例只暴露一个 Ability 角色及其 Task。"""

    def __init__(
        self,
        role: AbilityRole,
        sdk: R1ProSDK,
        models: ModelProfileRegistry | None = None,
        execution_store_path: str | Path = ":memory:",
        artifact_exchange_root: str | Path | None = None,
    ) -> None:
        from .execution import ExecutionRegistry

        self.role = role
        self.sdk = sdk
        self._scene_backend = None
        if role == AbilityRole.OBJECT_PERCEPTION:
            # Import only static code. No camera request, validation, DB lookup or
            # scheduler registration is issued until the actual invocation.
            import time, sys
            self._locate_imports_begin = time.monotonic_ns()
            self._locate_load_count = 0
            for module in (".ability_utils", ".task_models", ".managed_gate",
                           ".managed_grasp_dispatch", ".managed_published_depth"):
                self._locate_load_count += int(__package__ + module not in sys.modules)
                import_module(module, __package__)
            self._locate_imports_done = time.monotonic_ns()
            backend = getattr(self.sdk.sensors, "backend", None)
            if hasattr(backend, "prepare_scene_connection"):
                self._scene_backend = backend
                backend.prepare_scene_connection()
                # No invocation or reserved budget is taken on the idle worker.
                from ability_py.task_manager import task_manager
                task_manager.prepare_locate()
        self.executions = ExecutionRegistry(execution_store_path)
        if role == AbilityRole.SENSOR_CAPTURE:
            # No relaxed fsync level, delayed writes or change of backing path.
            db = self.executions._db
            old_mode = db.execute("PRAGMA journal_mode").fetchone()[0]
            old_sync = db.execute("PRAGMA synchronous").fetchone()[0]
            if old_mode not in ("memory", "off"):
                mode = db.execute("PRAGMA journal_mode=WAL").fetchone()[0]
                if old_sync < 3:
                    db.execute("PRAGMA synchronous=FULL")
                sync = db.execute("PRAGMA synchronous").fetchone()[0]
                if mode != "wal" or sync != max(old_sync, 2):
                    raise RuntimeError("No durable sensor journal")
            else:
                mode, sync = old_mode, old_sync
            self.executions.sensor_journal = dict(before=old_mode, before_sync=old_sync,
                                                  mode=mode, synchronous=sync)
        self.handler = _handler_type(role)(
            sdk,
            self.executions,
            models,
            artifact_exchange_root,
        )
        self._start_lock = RLock()
        self._route_feedback = None

    def close(self) -> None:
        if self._scene_backend is not None:
            self._scene_backend._take_scene_standby(discard=True)
        if self._route_feedback is not None:
            self._route_feedback.close()
        self.executions.close()

    def invoke(self, task_name: str, input_data: Mapping[str, Any]) -> dict[str, Any]:
        trace = None
        if task_name=="LocateObject" and self._scene_backend is not None:
            import time
            trace = dict(service_enter=time.monotonic_ns(), imports_begin=self._locate_imports_begin,
                         imports_ready=self._locate_imports_done, imports_new=self._locate_load_count)
            from ability_py.task_manager import dispatch_marks
            trace["handoff"] = getattr(dispatch_marks, "current", None)
            self._scene_backend._vision_local.dispatch_cost = trace
        from .task_models import TASK_INPUTS

        model_type = TASK_INPUTS.get(task_name)
        if model_type is None:
            raise ValueError(f"未知 Task: {task_name}")
        request = model_type.model_validate(dict(input_data))
        if trace is not None:
            trace["validation_done"] = time.monotonic_ns()
        if task_name == "GetExecution":
            watcher = self._route_feedback
            if watcher and watcher.invocation == request.invocation_id and watcher.worker.is_alive():
                return watcher.read(request.after_feedback_sequence)
            record = self.executions.refresh(self.sdk, request.invocation_id)
            record = self.handler.after_refresh(record)
            return record.to_dict(request.after_feedback_sequence)
        if task_name == "StopExecution":
            watcher = self._route_feedback
            if watcher and watcher.invocation == request.invocation_id:
                watcher.stopped.set()
            return self.executions.stop(
                self.sdk, request.invocation_id, request.reason
            ).to_dict()
        if task_name not in TASKS[self.role]:
            raise ValueError(f"{self.role.value} 不支持 Task: {task_name}")
        self._verify_robot(request)
        if trace is not None:
            trace["identity_done"] = time.monotonic_ns()
        return self._invoke_business_task(task_name, request)

    def _verify_robot(self, request: BaseModel) -> None:
        """Pilot 已精确路由；Ability 再拒绝一次跨 Robot 调用。"""

        robot_id = getattr(request, "robot_id", None)
        if robot_id is not None and robot_id != self.sdk.robot_id:
            raise ValueError(
                f"Ability 绑定 Robot {self.sdk.robot_id}，拒绝请求中的 {robot_id}"
            )

    def _invoke_business_task(
        self, task_name: str, request: BaseModel
    ) -> dict[str, Any]:
        from .ability_utils import invocation_id as make_invocation_id, request_digest

        trace = None
        if task_name=="LocateObject" and self._scene_backend is not None:
            import time
            trace = getattr(self._scene_backend._vision_local,"dispatch_cost",None)
        data = request.model_dump(mode="json")
        supplied_invocation = data.pop("invocation_id", None)
        digest = request_digest({"task": task_name, "input": data})
        invocation = supplied_invocation or make_invocation_id(task_name, digest)
        if trace is not None:
            trace.update(digest_done=time.monotonic_ns(), invocation=invocation)
        with self._start_lock:
            existing = self.executions.find(invocation)
            if existing is not None:
                if existing.task_name != task_name or existing.request_digest != digest:
                    raise ValueError(f"invocation_id {invocation} 已用于不同内容")
                record = self.executions.refresh(self.sdk, invocation)
                return self.handler.after_refresh(record).to_dict()
            if trace is not None:
                trace["lookup_done"]=time.monotonic_ns()
            from .managed_gate import FrameRejected, SCOPE
            from .managed_grasp_dispatch import PARAMETERS
            token = SCOPE.set((task_name, invocation))
            parameter_token = PARAMETERS.set(data)
            try:
                if trace is not None:
                    trace["callback_begin"]=time.monotonic_ns()
                record = self.handler.execute(task_name, data, invocation, digest)
            except FrameRejected as error:
                record = self.handler.failed(task_name, data, invocation, digest, "VISION_REJECTED", str(error))
            finally:
                PARAMETERS.reset(parameter_token)
                SCOPE.reset(token)
            if task_name in ("FollowRoute", "MoveToPosture") and record.command_id and not data.get("reason"):
                from .managed_navigation import ACTIVE, RouteFeedback
                if record.status in ACTIVE:
                    if self._route_feedback is not None:
                        self._route_feedback.close()
                    self._route_feedback = RouteFeedback(self, record)
                    self._route_feedback.worker.start()
            return record.to_dict()


__all__ = [
    "TASKS",
    "AbilityRole",
    "R1ProAbilityService",
]
