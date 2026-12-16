"""Check a finished box against the scoped depth request and actual action receipt."""
import json
import sys
from pathlib import Path
w=Path("build/bench/D2-opt2-integration")
def read(path):
    return json.loads(path.read_text())

def locate_review(box,save=True):
 root=box.parent
 before=read(box/'before.json')
 events=[json.loads(x)for x in (box/'ability-invocations.jsonl').read_text().splitlines()if x.endswith('}')]
 invoked=[e for e in events if e['event']=='action.terminal' and e['ability_task']=='LocateObject']
 records=[]
 gates=[t for t in read(box/'gate-window.json')if t['task']=='LocateObject' and t['boundary']=='locate']
 for t in gates:
  actions=[r for r in invoked if r['invocation_id']==t['invocation']]
  valid=bool(actions and t.get("post_request_locate") and t.get("locate_depth_request")==t['invocation']+':locate' and 
        t.get('mode')=='kernel' and t.get('sensor')=='camera.depth' and t.get('generation')==before['generation'] and
        t.get("scene")==before["scene"] and t.get('buffer_released') and len(t.get('sha256',''))==64 and
        0<t['host_request_ns']<=t['host_capture_ns']<=t['host_serve_ns'] and
        0<t['guest_request_ns']<=t['capture_earliest_ns']<=t['capture_latest_ns']<=t['guest_receive_ns']<=t['check_ns'] and
        t['check_ns']-t['capture_earliest_ns']==t['age_upper_ns'])
  records.append(dict(invocation=t['invocation'],executions=sorted({a['execution']for a in actions}),skills=sorted({a['skill']for a in actions}),sequence=t.get('sequence'),verified_source=valid,upper_ns=t.get('age_upper_ns'),allowed=t['allowed'],hold_confirmed=t.get('hold_confirmed')))
 result=dict(trial=root.name,box=box.name,records=records,source_match=bool(records and all(r['verified_source']for r in records) and {r["invocation"]for r in records}=={e['invocation_id']for e in invoked}),all_fresh=bool(records and all(r['allowed'] and 0<=r['upper_ns']<=1_500_000_000 for r in records)))
 print('locate',result["source_match"],result["all_fresh"],[(i['sequence'],i['verified_source'],i['upper_ns'],i['allowed'],i["hold_confirmed"])for i in records])
 if save:
  dest=w/'ce-validation/reviews'/(root.name+'-'+box.name+'-locate.json')
  if dest.exists():assert read(dest)==result
  else:
   with dest.open('x') as fp:json.dump(result,fp,indent=2)
 return result

if __name__=="__main__":
 for arg in sys.argv[1:]:locate_review(Path(arg))
