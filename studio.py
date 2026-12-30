"""python studio.py   opens Voice Studio in the browser. Options: --port=7860, --idle=120 (seconds before the graphics card is freed), --no-window"""
import subprocess, sys
from pathlib import Path
H = Path(__file__).resolve().parent; PY = H/"qwen/Scripts/python.exe"
if not PY.exists(): sys.exit("Run  python update.py base  first. It installs what the studio needs.")
try:
    while (c := subprocess.run([str(PY), str(H/"studio/studio.py"), *sys.argv[1:]]).returncode) == 75: pass   # 75: the studio asked to be started again, after an update
    sys.exit(c)
except KeyboardInterrupt: pass
