"""Opt1 grasp recovery regression on a real (stock or patched) skill ZIP.
Run with the release's bundled robot Python. Uses only an in-memory journal;
will throw if the skill attempts any action other than locate or plan.
"""
import ast, asyncio, collections, json, pathlib, sys, zipfile
from argparse import ArgumentParser

def main():
    parser = ArgumentParser()
    parser.add_argument("archive", type=pathlib.Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.archive.resolve()))
    from scripts import skill, models, controller
    from semantic_robot_skill_sdk import ActionResult, Observation, Pose3D
    # Load only the two pure candidate fixture constructors from the published tests.
    with zipfile.ZipFile(args.archive) as z:
        tree=ast.parse(z.read("tests/test_grasp_object.py"))
    tree.body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in {"_pose","_candidate"}]
    obj="object://pallet/box-17"
    g=dict(Pose3D=Pose3D, GraspCandidate=models.GraspCandidate, OBJECT_REF=obj,
           TOOL_REFS=("component://tool/left","component://tool/right"))
    exec(compile(tree,"package_candidate_fixture","exec"),g)
    candidate=g["_candidate"]("synthetic-direct", x=.82, score=1.)
    inp=models.GraspObjectInput(target=models.TargetHint(object_ref=obj))
    class Crash(Exception): pass
    class Journal:
        def __init__(self,success_at=None,crash=False,fixed=True):
            self.keys={}; self.calls=collections.Counter(); self.stop=None; self.choices=0
            self.success_at=success_at; self.crash=crash; self.fixed=fixed; self.hits=0
        def latest_observation(self,*args,**kwargs): return None
        def observation(self,ref):
            return next((o for _,r in self.keys.values() for o in r.observations if o.id==ref),None)
        def checkpoint(self,state): self.saved=state.model_dump_json()
        def report(self,*args,**kwargs): pass
        def fail(self,code,message,*refs): self.stop=(code,message)
        async def request_agent(self,key,reason,ctx,schema):
            self.choices+=1
            return schema(action="restart_observation",reason="fixture: request fresh evidence",
                          expected_plan_revision=ctx["plan_revision"],evidence_refs=[])
        async def execute(self,key,action):
            assert action.type in {"perception.locate_object","grasp.generate_candidates"}, action.type
            if key in self.keys:
                inp,prior=self.keys[key]
                assert inp==action.model_dump_json(), "idempotency-key conflict"
                self.hits+=1
                return prior
            self.calls[action.type]+=1
            rev="scene-7" if self.fixed else "scene-"+str(self.calls["perception.locate_object"])
            if action.type=="perception.locate_object":
                value=dict(object_ref=obj,pose={**g["_pose"](.82,.0,.25,rev).model_dump(),"observed_at":"2026-12-08T12:00:00Z"},
                           extent_m=(.28,.18,.12),identity_confidence=.99)
                obs=Observation(kind="target_pose",source="synthetic",subject_ref=obj,revision=rev,value=value)
                result=ActionResult(status="succeeded",physical_effect="none",observations=[obs])
            elif self.calls[action.type]==self.success_at:
                obs=Observation(kind="grasp_candidates",source="synthetic",subject_ref=obj,revision=rev,
                                value={"target_revision":rev,"candidates":[candidate.model_dump()]})
                result=ActionResult(status="succeeded",physical_effect="none",observations=[obs])
            else:
                result=ActionResult(status="failed",error_code="GRASP_SITE_UNREACHABLE",
                                    error_message="synthetic exact reject",physical_effect="none")
            self.keys[key]=(action.model_dump_json(),result)
            if self.crash and action.type=="grasp.generate_candidates":
                self.crash=False
                raise Crash()
            return result
    def scenario(success=None,crash=False,fixed=True):
        ctx=Journal(success,crash,fixed); state=models.GraspObjectState(); ctrl=controller.DepalletizingGraspController()
        for _ in range(12):
            if ctx.stop or state.stage!="observe_target":break
            try: asyncio.run(skill._observe_target(ctx,ctrl,inp,state))
            except Crash: state=models.GraspObjectState.model_validate_json(ctx.saved)
        return {"locates":ctx.calls["perception.locate_object"],"plans":ctx.calls["grasp.generate_candidates"],
                "decisions":ctx.choices,"cache_hits":ctx.hits,"stage":state.stage,
                "error":ctx.stop[0] if ctx.stop else None,"message":ctx.stop[1] if ctx.stop else None}
    rows={k:scenario(*args) for k,args in {
        "stable_impossible":(None,False,True),"changing_impossible":(None,False,False),
        "worker_restart":(None,True,True),"late_success":(3,False,True),"first_success":(1,False,True)}.items()}
    print(json.dumps(rows,ensure_ascii=False,indent=2))
    for k in ["stable_impossible","changing_impossible","worker_restart"]:
        r=rows[k]
        assert (r["locates"],r["plans"],r["decisions"],r["error"])==(4,4,1,"GRASP_SITE_UNREACHABLE"),k
        assert "synthetic exact reject" in r["message"],k
    assert rows["worker_restart"]["cache_hits"]==1
    assert rows["late_success"]["stage"]=="approach" and rows["late_success"]["plans"]==3
    assert rows["first_success"]["stage"]=="approach" and rows["first_success"]["plans"]==1
if __name__=="__main__": main()
