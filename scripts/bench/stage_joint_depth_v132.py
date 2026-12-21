from pathlib import Path
from hashlib import sha256

def digest(p):
    return sha256(p.read_bytes()).hexdigest()

def stage_joint(overlay):
    root=Path(overlay)/'plugin_mujoco'
    app=root/'api/app.py'
    assert digest(app)=='5b0cdb3142f68126c0b622f0440c4eafc9cdaa4cebce498032864c1b5d2384fc'
    original=app.read_text()
    anchor='        metadata = frame.metadata\n        return Response(\n            content=frame.payload,'
    assert original.count(anchor)==1
    change="""        metadata = frame.metadata
        response_type = Response
        if staged is not None and staged["payload"].type == "joint_trajectory":
            from functools import partial
            from plugin_mujoco.runtime_joint_depth_v132 import JointFrameResponse
            response_type = partial(JointFrameResponse, motion_command, metadata.sequence)
        return response_type(
            content=frame.payload,"""
    new=original.replace(anchor,change)
    assert new.replace(change,anchor)==original
    mod=Path(__file__).with_name('runtime_joint_depth_v132.py')
    assert digest(mod)=='91439c117d79490a6068fffdc52c868ec7ed80e6e0463f64f8788a80c0e33e73'
    dest=root/mod.name
    compile(new,str(app),'exec')
    compile(mod.read_text(),str(dest),'exec')
    with dest.open('xb') as f:f.write(mod.read_bytes())
    app.write_text(new)
    assert app.read_text()==new and digest(dest)==digest(mod)
    return dict(app=digest(app),response=digest(dest))
