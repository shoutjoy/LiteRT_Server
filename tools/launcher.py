"""Small Windows EXE that starts the adjacent batch file."""
import ctypes
from pathlib import Path
import subprocess
import sys


def main():
    folder = Path(sys.executable).resolve().parent
    batch = folder / "start.bat"
    if not batch.is_file():
        ctypes.windll.user32.MessageBoxW(None, f"파일이 없습니다: {batch}", "LiteRT-LM Studio", 16)
        return 1
    # cmd quoting is fixed; all paths come from the launcher location.
    result = subprocess.run(["cmd.exe", "/d", "/c", "start.bat"], cwd=str(folder), creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        ctypes.windll.user32.MessageBoxW(None, "start.bat 실행에 실패했습니다.", "LiteRT-LM Studio", 16)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
