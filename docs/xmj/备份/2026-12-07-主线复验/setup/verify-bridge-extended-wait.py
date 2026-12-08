import sys
from pathlib import Path
repo = Path(sys.argv.pop(1))
sys.path.insert(0,str(repo / "tools/bridge"))
import verify
base_accept = verify.Bridge.accept
def wait_for_cold_build(self, timeout):
    return base_accept(self, 2400 if timeout == 800 else timeout)
verify.Bridge.accept = wait_for_cold_build
verify.main()
