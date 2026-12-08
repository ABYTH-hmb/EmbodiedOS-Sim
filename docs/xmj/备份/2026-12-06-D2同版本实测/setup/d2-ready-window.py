import runpy
import sys
from pathlib import Path

script=Path(sys.argv.pop(1)).resolve()
sys.argv[0]=str(script)
sys.path.insert(0,str(script.parent))
import common
ensure_ready=common.SemanticClient.ensure_ready

def recover_ready(self,variant='layout_smoke',seed=7,wait_sec=600.0):
 return ensure_ready(self,variant=variant,seed=seed,wait_sec=wait_sec)

common.SemanticClient.ensure_ready=recover_ready
runpy.run_path(str(script),run_name='__main__')
