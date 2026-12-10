"""No network, VM, credential or private image access."""
import copy, json, tempfile, unittest
from pathlib import Path
from unittest import mock
import opt1_prereg_r3_gate as g
import opt1_prereg_r3_live as l
class Case(unittest.TestCase):
 def setUp(self):
  self.scope={'scene':'scene','instance':'inst','pilot':'pilot'}
  self.run='a'*32
  self.d={}
  for i,k in enumerate(('grasp_planning','manipulator_motion')):
   pid=15+i; epoch=str(i+1)*32;n='abi-'+str(i)
   ident=dict(pid=pid,start_ticks=0,method='posix-owner+fd+exe+cmdline',inode=[1,5+i],epoch=epoch)
   self.d[k]=dict(identity_verified=ident,pid=pid,start_ticks=0,run_nonce=self.run,epoch=epoch,ability_instance_id=n,iid_sha=g.hashlib.sha256(n.encode()).hexdigest(),typed_hash='b'*64,raw_hash='c'*64,path_hash='d'*64,scene_hash=g.hashlib.sha256(b'scene').hexdigest(),sdk_sha='e'*64,asset_sha='f'*64,asset_hash='f'*64,port=25100+i,model=[29,88,38,626],af_registered=True,typed_prepared=True,cache_reuse=True,seq=9,ack_ns=100,factory_ns=4,factory_cpu_ns=3,prep_start_ns=10,prep_end_ns=60,first_hb_ns=70,bound_ns=80)
 def result(self,d):return g.validate_roles(dict(self.scope,roles=d),self.scope,self.run)
 def test_fallback_only_pinned_star_and_actual_lease(self):
  self.assertTrue(self.result(self.d))
  for k,v in [('method','ticks'),('pid',0),('epoch','X'),('inode',[11,0]),('start_ticks',2)]:
   d=copy.deepcopy(self.d);d['grasp_planning']['identity_verified'][k]=v
   with self.subTest(k=k), self.assertRaises(RuntimeError):self.result(d)
 def test_reject_stale_live_or_replaced(self):
  for k,v in [('run_nonce','wrong'),('af_registered',False),('typed_prepared',False),('cache_reuse',False),('seq',0),('ack_ns',3),('scene_hash','0'*64),('typed_hash','no')]:
   d=copy.deepcopy(self.d);d['manipulator_motion'][k]=v
   with self.subTest(k=k), self.assertRaises(RuntimeError):self.result(d)
 def test_two_independent_role_holders(self):
  d=copy.deepcopy(self.d);d['manipulator_motion'].update(d['grasp_planning'])
  with self.assertRaises(RuntimeError):self.result(d)
 def test_positive_ticks_require_independent_lease_as_well(self):
  d=copy.deepcopy(self.d);r=d['grasp_planning'];r['start_ticks']=r['identity_verified']['start_ticks']=123
  with self.assertRaises(RuntimeError):self.result(d)
  r['identity_verified']['method']+='+ticks';self.assertTrue(self.result(d))
 def test_both_ack_fields_for_both_roles(self):
  a=self.result(self.d);d=copy.deepcopy(self.d)
  for k in d:d[k]['seq']+=1;d[k]['ack_ns']+=1
  self.assertTrue(g.advanced(a,self.result(d)))
  for k in d:
   for field in ('seq','ack_ns'):
    t=copy.deepcopy(d);t[k][field]=self.d[k][field]
    self.assertFalse(g.advanced(a,self.result(t)))
 def test_identity_changed_must_abort_not_retry(self):
  a=self.result(self.d);d=copy.deepcopy(self.d);d['manipulator_motion']['identity_verified']['inode'][1]+=1
  with self.assertRaises(RuntimeError):g.advanced(a,self.result(d))
 def test_rewound_heartbeat_abort(self):
  a=self.result(self.d);d=copy.deepcopy(self.d);d['grasp_planning']['seq']-=1
  with self.assertRaises(RuntimeError):g.advanced(a,self.result(d))
 def test_no_resource_exception_without_explicit_permit(self):
  for bad in ({},{'wsl_min_mib':1,'windows_min_mib':4096},{'wsl_min_mib':5632,'windows_min_mib':1000}):
   with self.assertRaises(RuntimeError):l.limits({'resource_policy':bad})
  self.assertEqual((6000,4096),l.limits({'resource_policy':{'wsl_min_mib':6000,'windows_min_mib':4096}}))
 def test_missing_release_never_starts_boot(self):
  with tempfile.TemporaryDirectory() as n:
   p=Path(n)
   with mock.patch.object(g,'G',p),mock.patch.object(g,'RELEASE',p/'missing'),mock.patch.object(l,'G',p),mock.patch.object(l.subprocess,'run',side_effect=AssertionError('no boot')):
    with self.assertRaises(FileNotFoundError):l.boot()
    self.assertFalse((p/'boot-attempted.json').exists())
if __name__=='__main__':unittest.main(verbosity=2)
