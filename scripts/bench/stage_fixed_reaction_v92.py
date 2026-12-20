"""S2 controller candidate. Reuse the verified S3 joint feedback code without changing the plant."""
import hashlib,json,ast
from pathlib import Path
import stage_arm_reaction as feedback
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stage(w,overlay,job):
    assert job['group']=='Opt1+Opt2' and job['scenario']=='S2' and job['protocol']=='postcompare-fixed-v92a'
    assert job['load'] in ('idle','S4') and job['seed_image']==read(w/'ce-validation/fixed-locate-channel-v92/joint/seal.json')['top_sha256']
    config=w/'ce-validation/reviews/carry-reaction-v1-candidate/controller.json'
    assert sha(config)==job['controller_sha256']
    cfg=read(config)
    assert cfg["controller"]["adapter"]==sha(Path(feedback.__file__))
    assert cfg['controller']==read(w.parent/cfg['observed']/'runtime-clearance-version.json')['arm_reaction']
    assert cfg['controller']['stationary_torso_fraction']==0.95 and cfg['controller']['time_constant']=='one_tool_sample_period'
    for name,d in cfg['proof'].items():assert sha(w.parent/name)==d
    path=overlay/'plugin_mujoco/native/backend.py'
    assert sha(path)==cfg['controller']['original'] and not path.with_name('exp_d_step_trace.py').exists()
    assert path.resolve().parent.parent.parent==overlay.resolve()
    evidence=feedback.stage(overlay)
    assert sha(path)==cfg['controller']['after'] and evidence==cfg['controller']
    return evidence
