#!/usr/bin/env python3
"""Run the platform checks against the independent native Guest."""

import os
from pathlib import Path
import sys


if __name__ == "__main__":
    scripts = Path(__file__).resolve().parent
    guest_dir = os.environ.get("EMBODIED_NATIVE_GUEST_DIR") or str(scripts.parent / "build/native-guest")
    port = os.environ.get("EMBODIED_NATIVE_PORT") or "13101"
    env = dict(os.environ, EMBODIED_GUEST_DIR=guest_dir, EMBODIED_STUDIO_PORT=port)
    os.execve(sys.executable, [
        sys.executable, str(scripts / "verify_platform.py"), "--runtime-url", "http://127.0.0.1:8036",
        *sys.argv[1:],
    ], env)
