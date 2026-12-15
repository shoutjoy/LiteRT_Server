"""Allowlisted, runnable source kits; no models, settings, credentials or logs."""
from pathlib import Path
import hashlib
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "dist/downloads"

def package():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for platform, label, launcher in (("windows", "Windows", "start.bat"), ("mac", "macOS", "start.command"), ("linux", "Linux", "start.sh")):
        paths = [ROOT / "requirements.txt", ROOT / "tools/start_desktop.py"]
        paths += list((ROOT / "apps" / platform).rglob("*.py"))
        paths += [ROOT / "apps" / platform / launcher]
        paths += list((ROOT / "docs").rglob("*.md"))
        paths += [p for p in (ROOT / "AI_JENA").rglob("*") if p.is_file() and (p.suffix in {".py", ".html", ".css", ".js", ".svg", ".png", ".ico", ".json"}) and "__pycache__" not in p.parts and p.name not in {"settings.json", "engine.json"}]
        destination = OUTPUT / ("LiteRTLM-" + label + ".zip")
        with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(set(paths)):
                if "__pycache__" in path.parts:
                    continue
                info = zipfile.ZipInfo(path.relative_to(ROOT).as_posix())
                info.external_attr = (0o100755 if path.suffix in {".sh", ".command"} else 0o100644) << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                data = path.read_bytes()
                if path.suffix in {".sh", ".command"}:
                    data = data.replace(b"\r\n", b"\n")
                archive.writestr(info, data)
            root_info = zipfile.ZipInfo(launcher)
            root_info.external_attr = (0o100755 if platform != "windows" else 0o100644) << 16
            archive.writestr(root_info, (ROOT / "apps" / platform / launcher).read_text().replace('..\\..', '.').replace('/../..', '/.'))
    subprocess.run([sys.executable, str(ROOT / "mobile/package.py")], check=True)
    for name in ("Install-Mobile.sh", "LiteRTLM-Mobile.zip"):
        shutil.copyfile(ROOT / "mobile/dist" / name, OUTPUT / name)
    files = sorted(p for p in OUTPUT.iterdir() if p.suffix in {".zip", ".sh"})
    (OUTPUT / "SHA256SUMS.txt").write_text("".join(hashlib.sha256(p.read_bytes()).hexdigest() + "  " + p.name + "\n" for p in files), encoding="ascii")
    return files

if __name__ == "__main__":
    for file in package():
        print(file)
