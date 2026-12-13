"""Build native artifacts into dist/windows, dist/mac or dist/linux."""
from pathlib import Path
from datetime import datetime
import json
import os
import platform
import shutil
import subprocess
import sys
import zipfile

from bridge import sync, fingerprint

ROOT = Path(__file__).resolve().parents[1]


def source_kits(native):
    paths = []
    for folder in ("apps", "tools", "docs", ".github", "tests", "AI_JENA"):
        paths.extend(p for p in (ROOT / folder).rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    paths.extend(ROOT / name for name in ("README.md", "requirements.txt", "requirements-build.txt", "build.sh", "build.bat", "bridge-watch.bat"))
    for target in ("windows", "mac", "linux"):
        if target == native:
            continue
        folder = ROOT / "dist" / target
        folder.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(folder / f"LiteRTLMStudio-{target}-source.zip", "w", zipfile.ZIP_DEFLATED) as archive:
            for path in paths:
                archive.write(path, path.relative_to(ROOT).as_posix())
        command = "build.bat" if target == "windows" else "sh build.sh"
        (folder / "BUILD-HERE.txt").write_text(f"This is a source build kit, not a native executable.\nExtract the ZIP on {target}, install uv and Python with Tk, then run: {command}\nNative output: dist/{target}\nGitHub Actions also builds this OS automatically on push.\n", encoding="utf-8")


def main():
    sync()
    target = {"Windows": "windows", "Darwin": "mac", "Linux": "linux"}[platform.system()]
    output = ROOT / "dist" / target
    output.mkdir(parents=True, exist_ok=True)
    staging = ROOT / "build/staged/windows" if target == "windows" else output
    staging.mkdir(parents=True, exist_ok=True)
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", "LiteRTLMStudio",
            "--paths", str(ROOT / "apps" / target), "--add-data", f"{ROOT / 'docs'}{os.pathsep}docs",
            "--paths", str(ROOT), "--hidden-import", "AI_JENA.host",
            "--add-data", f"{ROOT / 'AI_JENA/web'}{os.pathsep}AI_JENA/web",
            "--collect-submodules", "pystray", "--distpath", str(staging), "--workpath", str(ROOT / "build" / target),
            "--specpath", str(ROOT / "build")]
    args += ["--onedir"] if target == "mac" else ["--onefile"]
    subprocess.run(args + [str(ROOT / "apps" / target / "main.py")], check=True, cwd=ROOT)
    executable_name = "LiteRTLMStudio"
    if target == "windows":
        def publish(name):
            destination = output / name
            try:
                os.replace(staging / name, destination)
            except PermissionError:
                destination = output / f"{Path(name).stem}-{datetime.now():%Y%m%d-%H%M%S}{Path(name).suffix}"
                os.replace(staging / name, destination)
                print(f"Existing EXE is in use; published {destination.name}")
            return destination.name
        executable_name = publish("LiteRTLMStudio.exe")
        (output / "start.bat").write_text(f'@echo off\ncd /d "%~dp0"\nif not exist "{executable_name}" exit /b 1\nstart "" "%~dp0{executable_name}"\n', encoding="ascii")
        subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
                        "--name", "LiteRTLM-Launcher", "--distpath", str(staging), "--workpath", str(ROOT / "build/launcher"),
                        "--specpath", str(ROOT / "build"), str(ROOT / "tools/launcher.py")], check=True, cwd=ROOT)
        publish("LiteRTLM-Launcher.exe")
    else:
        script = output / ("start.command" if target == "mac" else "start.sh")
        command = 'open "$HERE/LiteRTLMStudio.app"' if target == "mac" else 'exec "$HERE/LiteRTLMStudio"'
        script.write_text('#!/bin/sh\nHERE="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"\n' + command + '\n', encoding="utf-8")
        script.chmod(0o755)
    shutil.copytree(ROOT / "docs", output / "docs", dirs_exist_ok=True)
    (output / "build-info.json").write_text(json.dumps({"platform": platform.platform(), "architecture": platform.machine(), "source_sha256": fingerprint(), "executable": executable_name}, indent=2), encoding="utf-8")
    source_kits(target)
    print(f"Built {output}")


if __name__ == "__main__":
    main()
