"""Contracts shared by the Semantic Skill Worker and the local actuator bridge."""

SKILL = "starry-control"
VERSION = "0.3.0"
COMPATIBLE_VERSIONS = ("0.1.0", "0.2.0", VERSION)
# Position fields in the guest wire format are bounded integers.
WIRE_POSITION_LIMIT = 1000000
MOTION_TIMEOUT_SECONDS = 300

# R1 Pro tote-gripper MuJoCo joint range and calibrated clamp travel,
# expressed in the integer units sent over the guest protocol.
LEFT_JOINT_RANGE = (-4450, 1309)
LEFT_GRIPPER_RANGE = (0, 39)


def validate_control(data):
    if not isinstance(data, dict) or set(data) - {"action", "value"}:
        raise ValueError("only action and value are accepted")
    action, value = data.get("action"), data.get("value")
    if action in ("hold", "center_green"):
        if value is not None:
            raise ValueError("this action has no value")
        return action, None

    if type(value) is not int:
        raise ValueError("motion value must be an integer")
    if action == "move_base" and abs(value) <= 2 * WIRE_POSITION_LIMIT:
        return action, value
    if action == "turn_base" and abs(value) <= WIRE_POSITION_LIMIT:
        return action, value
    if action == "left_joint" and LEFT_JOINT_RANGE[0] <= value <= LEFT_JOINT_RANGE[1]:
        return action, value
    if action == "left_gripper" and LEFT_GRIPPER_RANGE[0] <= value <= LEFT_GRIPPER_RANGE[1]:
        return action, value
    raise ValueError("unsupported action or value outside the wire or robot travel limits")


def validate_execution(data):
    """Validate a Skill input and return action, value and decision backend."""
    if not isinstance(data, dict) or set(data) - {"action", "value", "backend"}:
        raise ValueError("only action, value and backend are accepted")
    backend = data.get("backend", "starry")
    if backend not in ("starry", "linux"):
        raise ValueError("backend must be starry or linux")
    control = {key: data[key] for key in ("action", "value") if key in data}
    action, value = validate_control(control)
    return action, value, backend
