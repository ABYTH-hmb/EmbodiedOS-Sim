"""At a trial boundary, run the stock matched guest and the three-second Opt1 qualification serially."""
import json
from pathlib import Path
import subprocess
import sys
from advance import owned_boot, work
from matrix import phase, run_log

bench=Path("build/bench")
stock=Path("/tmp/eos-linux014-qualified/install")
def main():
    # The foreground Linux short-prompt block has finished, including workflow cleanup.
    results=sorted((bench/"L0-design-short").glob("round-*/result.json"))
    assert len(results)==5
    run_log("Linux-short-visible",work/"visible_token.py",*results,"--linux",stock)
    run_log("Linux-short-summary",work/"summarize_s3.py",bench/"L0-design-short")
    run_log("Linux-pause-at-boundary",work/"stock_control.py","stop")
    try:
        if not (bench/"D2-Board-Linux-stock014-r3").exists():
            try:run_log("Board-stock-os-release",work/"board_stock.py","3")
            except RuntimeError:phase("Board-os-release-setup-error")
        guest=Path("/tmp/eos-kw-opt1-3-r4")
        if not guest.exists():
            run_log("Opt1-3s-stage4",work/"stage.py","opt1","3","4")
            run_log("Opt1-3s-stop-dispatch4",work/"stage_stop.py",guest)
        phase("Opt1-3s-qualification")
        proc,record=owned_boot(guest)
        try:
            if record["status"]!="completed":raise RuntimeError("Opt1 three-second S3 requires diagnosis")
            try:run_log("Opt1-verified-load",work/"with_load.py","--guest",guest,"--out",bench/"D2-opt1-3s-guest-load-check","--",sys.executable,"-c","import time;time.sleep(8)")
            except RuntimeError:phase("Opt1-guest-load-check-needs-review")
            run_log("Opt1-loaded-stop-check",work/"supplement_loaded_stop.py",bench/"D2-opt1-3s-loaded-stop-check","--guest",guest,"--rounds","1")
            run_log("Opt1-loaded-stop-metrics",work/"hold_metrics.py",bench/"D2-opt1-3s-loaded-stop-check")
        finally:
            run_log("Opt1-3s-qualification-release",work/"release.py",guest)
            proc.wait(timeout=40)
    finally:run_log("Linux-resume-after-qualification",work/"stock_control.py","start")
    phase("matched-qualification-complete")
if __name__=="__main__":main()
