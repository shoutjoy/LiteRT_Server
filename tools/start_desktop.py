"""Run the selected desktop source app in an isolated dependency environment."""
from pathlib import Path
import os
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

def main():
    target = {"Windows": "windows", "Darwin": "mac", "Linux": "linux"}[platform.system()]
    try:
        import tkinter
    except ImportError:
        raise SystemExit("Python with Tk is required. Windows: install Python with Tcl/Tk. macOS: brew install python-tk. Debian/Ubuntu: sudo apt install python3-tk python3-venv. Arch: sudo pacman -S python tk")
    env = ROOT / ".venv-desktop"
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        subprocess.run([sys.executable, "-m", "venv", str(env)], check=True)
    requirement = ROOT / "requirements.txt"
    stamp = env / "requirements-installed.txt"
    if not stamp.exists() or stamp.read_bytes() != requirement.read_bytes():
        subprocess.run([str(python), "-m", "pip", "install", "-r", str(requirement)], check=True)
        stamp.write_bytes(requirement.read_bytes())
    process_env = os.environ.copy()
    process_env["PYTHONPATH"] = str(ROOT) + os.pathsep + process_env.get("PYTHONPATH", "")
    return subprocess.call([str(python), str(ROOT / "apps" / target / "main.py")], cwd=ROOT, env=process_env)

if __name__ == "__main__":
    raise SystemExit(main())
