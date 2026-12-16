"""F1 only. Fold command lookup into the host stop transaction for an acknowledged base command."""
from pathlib import Path
import ast
from stage_load_probe import sha

REVISION = "stop-atomic-v1"
API_HASH = "6bb5e239e303781f42fd4c581dd50dbf79e5c9c91f5d6fc851c9023c32ed2a06"

def sdk(body):
    from stage_stop_trace import once
    marker='                    decision["runtime_ack"] = True'
    body=once(body,marker,marker+'''
                    # Acknowledgement identifies a command. Only the host can tell whether it is active.
                    if (plan.kind is PlanKind.BASE and result.kind is plan.kind
                            and result.command_id == command_id and result.robot_id == self.robot_id
                            and result.generation == plan.generation
                            and result.status in (CommandState.ACCEPTED, CommandState.RUNNING)):
                        self._last_base_ack = result.model_copy(deep=True)''')
    start=body.index("    def stop(self, robot_id: str, command_id: str)")
    end=body.index("    def hold(",start)
    stop=body[start:end]
    stop=once(stop,'''            f1_at["get"] = f1_time.time_ns()
            before = self.command(robot_id, command_id)''','''            ack = getattr(self, "_last_base_ack", None)
            bound = (ack is not None and ack.command_id == command_id and ack.robot_id == robot_id
                     and ack.kind is PlanKind.BASE and ack.status in (CommandState.ACCEPTED, CommandState.RUNNING))
            if bound:
                f1_at["bound"] = f1_time.time_ns()
                before = ack
            else:
                # A different command, cold restart or missing ACK retains the original lookup.
                f1_at["get"] = f1_time.time_ns()
                before = self.command(robot_id, command_id)''')
    stop=once(stop,'''                "stop",
            )''','''                "stop-checked" if bound else "stop",
            )
            if bound:
                path += "?" + urllib.parse.urlencode({"expected_generation": before.generation})

            def verified(result):
                if bound and (result.robot_id != robot_id or result.command_id != command_id
                              or result.generation != before.generation or result.kind != before.kind):
                    raise BackendRequestError("stop response identity mismatch")
                return result''')
    stop=once(stop,'return self._command(self._json("POST", path, {}))',
              'return verified(self._command(self._json("POST", path, {})))')
    stop=once(stop,'                    return self.command(robot_id, command_id)',
              '                    f1_at["reconcile"] = f1_time.time_ns()\n                    return verified(self.command(robot_id, command_id))')
    result=body[:start]+stop+body[end:]
    ast.parse(result)
    return result

def runtime(body):
    from stage_stop_trace import once
    body=once(body,"def stop_command(self, robot_id: str, command_id: str) -> RobotCommand:",
              "def stop_command(self, robot_id: str, command_id: str, *, expected_generation: int | None = None) -> RobotCommand:")
    start=body.index("    def stop_command(")
    end=body.index("    def hold_robot(",start)
    stop=body[start:end]
    stop=once(stop,"            if command.status in {",'''            if expected_generation is not None:
                if (command.command_id != command_id or command.robot_id != robot_id
                        or command.scene_generation != expected_generation
                        or self.record.generation != expected_generation
                        or command.type != "base_trajectory"):
                    raise ConflictError("stop identity or generation mismatch")
                f1_at["validated"]=time.monotonic_ns()
                stop_scene=self.record.instance_id
            if command.status in {''')
    stop=once(stop,'dict(Part="stop_command",ID=command_id,At=f1_at)',
              'dict(Part="stop_command",ID=command_id,At=f1_at,robot=robot_id,generation=expected_generation,scene=stop_scene if expected_generation is not None else None)')
    result=body[:start]+stop+body[end:]
    ast.parse(result)
    return result

def host(instance, out):
    from stage_stop_trace import host_trace, once
    api=instance.parents[1]/"api/app.py"
    assert sha(api)==API_HASH
    base_hash=host_trace(instance,out)
    marker='    @robot.post("/robots/{robot_id}/hold", response_model=RobotOperationResult)'
    app=once(api.read_text(),marker,'''    @robot.post("/robots/{robot_id}/commands/{command_id}/stop-checked", response_model=RobotCommandStatus)
    def stop_checked(robot_id: str, command_id: str, expected_generation: int, request: Request) -> RobotCommand:
        return _active(request).stop_command(robot_id, command_id, expected_generation=expected_generation)

'''+marker)
    ast.parse(app)
    instance.write_text(runtime(instance.read_text()))
    api.write_text(app)
    return dict(atomic_api=sha(api),stop_trace=sha(instance),prior_trace=base_hash,atomic_builder=sha(Path(__file__)))
