"""Windows source -> macOS/Arch mirrors, with optional build-on-change."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "apps/windows"


def files():
    return sorted(p for p in SOURCE.rglob("*.py") if "__pycache__" not in p.parts)


def fingerprint():
    digest = hashlib.sha256()
    for p in files() + sorted((ROOT / "docs").glob("*.md")) + sorted(p for p in (ROOT / "AI_JENA").rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        digest.update(str(p.relative_to(ROOT)).encode())
        digest.update(p.read_bytes())
    return digest.hexdigest()


def sync(check=False):
    mismatches = []
    sources = {p.relative_to(SOURCE): p for p in files()}
    for name in ("mac", "linux"):
        dest = ROOT / "apps" / name
        for rel, source in sources.items():
            target = dest / rel
            if not target.exists() or target.read_bytes() != source.read_bytes():
                mismatches.append(str(target.relative_to(ROOT)))
                if not check:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target)
        if dest.exists():
            for p in dest.rglob("*.py"):
                if "__pycache__" not in p.parts and p.relative_to(dest) not in sources:
                    mismatches.append(str(p.relative_to(ROOT)))
                    if not check:
                        p.unlink()
    if not check:
        record = {"source": "apps/windows", "targets": ["apps/mac", "apps/linux"], "sha256": fingerprint()}
        (ROOT / "tools/bridge-manifest.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return mismatches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--build", action="store_true", help="Rebuild the current OS after synchronization")
    args = parser.parse_args()
    if args.check:
        mismatch = sync(True)
        print("Bridge: " + (", ".join(mismatch) if mismatch else "all platforms synchronized"))
        raise SystemExit(bool(mismatch))
    previous = None
    while True:
        current = fingerprint()
        if current != previous:
            changed = sync()
            print(f"Bridge synchronized: {len(changed)} files", flush=True)
            previous = current
            if args.build:
                subprocess.run([sys.executable, str(ROOT / "tools/build.py")], check=True)
        if not args.watch:
            break
        time.sleep(1)


if __name__ == "__main__":
    main()
