"""Compatibility command: AI integration now uses asynchronous jobs (phase 5)."""
from pathlib import Path
import runpy

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).with_name("verify-ai-async.py")), run_name="__main__")
