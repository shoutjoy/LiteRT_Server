"""Create a phone-installable source ZIP without models, keys or local state."""
from pathlib import Path
import base64
import hashlib
import io
import zipfile

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "dist"


def source_files():
    files = [ROOT / name for name in ("server.py", "mobile.sh", "requirements.txt", "README.md", "VALIDATION.md",
                                     "package.py", "build.bat", "build.sh", ".gitignore", ".gitattributes", "install.sh", "INSTALL.html")]
    files += sorted(path for path in (ROOT / "scripts").iterdir() if path.suffix in (".sh", ".py"))
    files += sorted(path for path in (ROOT / "web").iterdir() if path.is_file())
    return files


def archive_bytes(entries):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries:
            if name.endswith(".sh"):
                data = data.replace(b"\r\n", b"\n")
            info = zipfile.ZipInfo(name)
            info.external_attr = (0o100755 if name.endswith(".sh") else 0o100644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    return output.getvalue()


def package():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / "LiteRTLM-Mobile.zip"
    entries = [("mobile/" + file.relative_to(ROOT).as_posix(), file.read_bytes()) for file in source_files()]
    payload = archive_bytes(entries)
    header = (ROOT / "scripts/portable-header.sh").read_text(encoding="utf-8")
    header = header.replace("__PAYLOAD_SHA256__", hashlib.sha256(payload).hexdigest())
    portable = header.rstrip().encode() + b"\n" + base64.encodebytes(payload)
    # Source ZIP downloads also contain the standalone file. Never embed itself.
    (ROOT / "Install-Mobile.sh").write_bytes(portable)
    (OUTPUT / "Install-Mobile.sh").write_bytes(portable)
    target.write_bytes(archive_bytes(entries + [("mobile/Install-Mobile.sh", portable)]))
    for file in (target, OUTPUT / "Install-Mobile.sh"):
        digest = hashlib.sha256(file.read_bytes()).hexdigest()
        (OUTPUT / (file.name + ".sha256")).write_text(f"{digest}  {file.name}\n", encoding="ascii")
    print(target)
    print(OUTPUT / "Install-Mobile.sh")
    return target


if __name__ == "__main__":
    package()
