"""Create a phone-installable source ZIP without models, keys or local state."""
from pathlib import Path
import hashlib
import zipfile

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "dist"


def package():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / "LiteRTLM-Mobile.zip"
    files = [ROOT / name for name in ("server.py", "mobile.sh", "requirements.txt", "README.md", "VALIDATION.md",
                                     "package.py", "build.bat", "build.sh", ".gitignore")]
    files += sorted(path for path in (ROOT / "scripts").iterdir() if path.suffix in (".sh", ".py"))
    files += sorted(path for path in (ROOT / "web").iterdir() if path.is_file())
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in files:
            info = zipfile.ZipInfo("mobile/" + file.relative_to(ROOT).as_posix())
            info.external_attr = (0o100755 if file.suffix == ".sh" else 0o100644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, file.read_bytes())
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    (OUTPUT / (target.name + ".sha256")).write_text(f"{digest}  {target.name}\n", encoding="ascii")
    print(target)
    return target


if __name__ == "__main__":
    package()
