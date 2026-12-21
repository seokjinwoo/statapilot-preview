"""Isolated bootstrap for the Windows installer."""
from pathlib import Path
import os
import runpy
import sys

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
os.chdir(root)
if os.name == 'nt' and '--desktop' not in sys.argv:
    import ctypes
    ctypes.windll.kernel32.SetConsoleTitleW('StataPilot - Ctrl+C to stop')
try:
    runpy.run_path(str(root / 'server.py'), run_name='__main__')
except Exception:
    import traceback
    traceback.print_exc()
    if sys.stdin.isatty():
        input('Press Enter to close.')
    raise SystemExit(1)
