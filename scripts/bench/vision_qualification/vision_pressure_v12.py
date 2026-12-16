import time
from native_matched_motion import read,save
def enable_pressure(owners, client, guest, trial, cfg, spec, audit):
    """Activate the matched four loads after reset, outside the original timers."""
    import threading
    from s4_buffer_host import BatchPlanning,CpuContention
    from vision_buffer_samples import ObservedBufferPressure as BufferPressure
    from s4_studio_browser import StudioBrowser
    from native_s4_design_chain import pressure_streams
    ref=read(trial.parent/spec["reference_workflow"]/"fixed-result.json")
    assert ref["passed"] and ref["group"]==spec["group"] and ref["batch_size"]==spec["batch_size"]==24
    snap=client.get_mujoco_snapshot()
    assert snap["generation"]==client.generation and snap["instance_id"]==client.instance_id
    active=threading.Event()
    loads=[BufferPressure(guest,trial,reuse_pending=True),
           BatchPlanning(guest,trial,snap,client.instance_id,client.robot_id,ref,24),
           CpuContention(guest,trial)]
    for item in loads:
        item.activation=active
        owners.enter_context(item)
    owners.enter_context(StudioBrowser(client,cfg['port'],trial,client.instance_id))
    deadline=time.monotonic()+60
    active.set()
    for item in loads:
        item.wait_ready(deadline)
    while not all(pressure_streams(trial).values()):
        if time.monotonic()>deadline:
            raise TimeoutError("Missing a live pressure sampler")
        time.sleep(.1)
    audit["pressure_ready_ns"]=time.monotonic_ns()
    save(trial/'pressure-ready.json',dict(generation=client.generation,scene=client.instance_id,
        after_reset_ns=audit["reset_done_ns"],ready_ns=audit["pressure_ready_ns"]))

def finish_pressure(trial,audit):
    """Observe the trailing sampler bracket without changing any measurement."""
    from native_s4_design_chain import pressure_streams
    limit=time.monotonic()+15
    while time.monotonic()<limit:
        streams=pressure_streams(trial)
        if all(v and v[-1].get("host_request_ns",v[-1]["host_received_ns"])>=audit["end_ns"] for v in streams.values()):
            break
        time.sleep(.25)
