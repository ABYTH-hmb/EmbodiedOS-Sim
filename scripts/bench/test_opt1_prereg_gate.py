"""Pure operator regressions; never opens network, QEMU, global runtime nor original credentials."""
import copy,json,tempfile,unittest
from pathlib import Path
from unittest import mock
import opt1_prereg_gate as g,opt1_prereg_live as l,opt1_prereg_evidence as e
class Cases(unittest.TestCase):
 def setUp(self):
  self.ids={'scene':'s1','instance':'r1','pilot':'p1'}
  self.roles={n:dict(pid=10+i,start_ticks=50+i,ability_instance_id='a'+str(i),typed_hash='a'*64,af_registered=True,cache_reuse=True,typed_prepared=True) for i,n in enumerate(('grasp_planning','manipulator_motion'))}
 def check(self,c):return g.validate_roles(dict(self.ids,roles=c),self.ids)
 def test_two_real_independent_roles_required(self):
  self.assertEqual(set(self.check(self.roles)),set(self.roles))
  for name in self.roles:
   c=copy.deepcopy(self.roles);del c[name]
   with self.assertRaises(RuntimeError):self.check(c)
 def test_ack_typed_identity_prep_and_reuse(self):
  for k,v in [('pid',1),('start_ticks',0),('ability_instance_id',''),('typed_hash','x'),('typed_hash','a'*63),('af_registered',False),('cache_reuse',False),('typed_prepared',False)]:
   with self.subTest(k=k):
    c=copy.deepcopy(self.roles);c['manipulator_motion'][k]=v
    with self.assertRaises(RuntimeError):self.check(c)
 def test_duplicate_pid_or_framework_instance(self):
  for k in ('pid','ability_instance_id'):
   c=copy.deepcopy(self.roles);c['manipulator_motion'][k]=c['grasp_planning'][k]
   with self.assertRaises(RuntimeError):self.check(c)
 def test_scope_difference_and_role_starttime_replacement(self):
  for key in self.ids:
   j=dict(self.ids,roles=self.roles);j[key]='old'
   with self.assertRaises(RuntimeError):g.validate_roles(j,self.ids)
  a=self.check(self.roles)
  for k,v in [('pid',123),('start_ticks',321),('ability_instance_id','replacement'),('typed_hash','b'*64)]:
   c=copy.deepcopy(self.roles);c['grasp_planning'][k]=v;self.assertNotEqual(a,self.check(c))
 def test_no_release_does_not_create_boot_cmd(self):
  with tempfile.TemporaryDirectory() as name:
   with mock.patch.object(g,'RELEASE',Path(name)/'missing'), mock.patch.object(g,'G',Path(name)), mock.patch.object(l,'G',Path(name)), mock.patch.object(l.subprocess,'run',side_effect=AssertionError('must never start')):
    with self.assertRaises(FileNotFoundError):l.boot()
    self.assertFalse((Path(name)/'boot-attempted.json').exists())
 def test_running_pose_on_pallet_is_not_success(self):
  with tempfile.TemporaryDirectory() as name:
   p=Path(name);q=p/'exp_a';q.mkdir()
   (q/'result.json').write_text(json.dumps({'s3_live_ai':{'status':'running','tasks':[],'physical':{'sample_count':100,'end_tote_pos_m':[0,0,.32],'end_place_err_xy_mm':1208.,'end_grippers_released':True}}}))
   with mock.patch.object(l,'G',p),mock.patch.object(l,'O',p):l.timeline()
   j=json.loads((p/'timeline.json').read_text());self.assertFalse(j['physical_acceptance']);self.assertIsNone(j['boot_to_s3_gate_s'])
 def test_capacity_pair_exact_floor(self):
  q=dict(mem_available_mib=5632,windows_available_mib=4096,win_wsl_capture_span_s=5.,psi_avg10={"some":.10,"full":0.},pswpin=5,pswpout=6,oom_kill=0)
  self.assertTrue(l.eligible(q,q))
  for k,v in [('mem_available_mib',5631),('windows_available_mib',4095),('pswpout',7),('pswpin',6),('oom_kill',1),('win_wsl_capture_span_s',16),('psi_avg10',{'some':.11,'full':0})]:
   t=dict(q);t[k]=v;self.assertFalse(l.eligible(q,t),k)
 def test_sustained_pressure_condition_before_prompt(self):
  a=dict(windows_available_mib=4500,memory_kib={'MemAvailable':2048*1024},psi=['some avg10=0.00','full avg10=0.00'],vm_counters={'pswpin':0,'pswpout':0})
  self.assertFalse(l.stressed(a,a));self.assertTrue(l.stressed(a,dict(a,windows_available_mib=500)));self.assertTrue(l.stressed(a,dict(a,windows_available_mib=None)))
 def test_monotonic_startup_coverage(self):
  with tempfile.TemporaryDirectory() as name:
   p=Path(name);(p/'boot-attempted.json').write_text('{"monotonic_ns":100}');(p/'runner-ended.json').write_text('{"monotonic_ns":2000000100}')
   (p/'private-gate.jsonl').write_text('{"phase":"RESET_CONFIRMED_BEFORE_TIMER","monotonic_ns":1000000100}\n')
   with mock.patch.object(l,'G',p),mock.patch.object(l,'O',p):l.timeline()
   t=json.loads((p/'timeline.json').read_text());self.assertEqual(t['boot_to_s3_gate_s'],1.);self.assertEqual(t['boot_through_bench_return_s'],2.)
if __name__=='__main__':unittest.main(verbosity=2)
