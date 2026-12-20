from pathlib import Path
import hashlib
def stage_stream(overlay):
    path=overlay/'plugin_mujoco/runtime_clearance_submit.py'
    assert hashlib.sha256(path.read_bytes()).hexdigest()=='f36daa8c18b0d56370ba3ff40a565ee49cd5295d44cd93947c4e43594235d83c'
    before=path.read_text()
    assert before.count('        response = self.capture(instance,robot,generation,command)\n        with self.lock:\n            item["ready"] = True\n        return response')==1
    after=before.replace('        response = self.capture(instance,robot,generation,command)\n        with self.lock:\n            item["ready"] = True\n        return response','        from .runtime_clearance_pair import StreamPair\n        return StreamPair(self,instance,robot,generation,command,key,item)')
    assert hashlib.sha256(after.encode()).hexdigest()=='73c5248fb971406ee9b15d3bf8c427252c9b653024510d0138522929f4faddc5'
    compile(after,str(path),'exec')
    path.write_text(after)
    assert path.read_text()==after
    return hashlib.sha256(path.read_bytes()).hexdigest()
