"""Attach measured tool state to the existing feedback record without polling."""
from contextlib import contextmanager


@contextmanager
def load_evidence(trace, policy, accepted):
    captured = []
    try:
        yield captured
    finally:
        trace.info["load_policy"] = {
            key: getattr(policy, key)
            for key in (
                "minimum_hook_force_n", "minimum_clamp_force_n", "minimum_support_ratio",
                "maximum_tangential_speed_m_s", "maximum_force_ratio", "stable_duration_s",
                "acquisition_timeout_s", "sample_interval_s",
            )
        }
        trace.info["load_samples"] = [
            {
                "sample_start_ns": round(now * 1e9),
                "accepted": bool(accepted(check)),
                "sensor_fault": check.sensor_fault,
                "overloaded": check.overloaded,
                "slipping": check.slipping,
                "reasons": list(check.reasons),
                "tools": {
                    ref: None if value is None else {
                        key: getattr(value, key) for key in (
                            "hook_contact", "clamp_contact", "hook_force_n", "clamp_force_n",
                            "hook_support_ratio", "hook_tangential_speed_m_s", "sensor_fault",
                        )
                    }
                    for ref, value in check.tool_states.items()
                },
            }
            for now, check in captured
        ]
