"""Exercise the actual validated navigation stop payload and its physical confirmation."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import sys
from r1pro_abilities.task_models import FollowRouteInput
from r1pro_abilities.handlers import navigation
p=Path(sys.argv[1]).resolve()
spec=importlib.util.spec_from_file_location(navigation.__package__+".candidate_nav",p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Store:
    def register_terminal(self,task,digest,status,result,*args,**kwargs):return result
    def get_by_id(self,*args):return None
class Hold:
    def __init__(self,confirmed):self.confirmed=confirmed;self.calls=0
    def hold(self):self.calls+=1;return SimpleNamespace(in_hold=self.confirmed)
for reason in ["","operator stop"]:
    for confirmed in (True,False):
        safety=Hold(confirmed)
        handler=m.NavigationHandler.__new__(m.NavigationHandler);handler.sdk=SimpleNamespace(safety=safety);handler.executions=Store()
        def unexpected(*args):raise AssertionError("validated stop reached route execution")
        handler._follow_route=unexpected
        payload=FollowRouteInput(reason=reason,mode="safe").model_dump(exclude_none=True)
        result=handler.execute("FollowRoute",payload,"owned-invocation","digest")
        assert safety.calls==1 and result["safe"] is confirmed
        assert result["physical_state"]==("hold" if confirmed else "unknown")
normal=FollowRouteInput(route_ref="verified-route",navigation_purpose="transit",maximum_speed_mps=.15,minimum_clearance_m=.05).model_dump()
handler._follow_route=lambda *args:"route"
assert handler.execute("FollowRoute",normal,"id","digest")=="route"
print("PASS: four validated stops, including unconfirmed hold, and one ordinary route")
