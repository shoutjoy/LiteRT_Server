"""Check install.sh orchestration with stub Termux commands; never installs apps."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bash", default="bash")
    args = parser.parse_args()
    results = {}
    with tempfile.TemporaryDirectory(prefix="mobile-install-flow-") as temporary:
        folder = Path(temporary)
        shutil.copy2(ROOT / "mobile/install.sh", folder / "install.sh")
        (folder / "mobile.sh").write_text('''#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$LITERT_INSTALL_TEST_LOG"
if [[ "$1" == model && "${LITERT_TEST_MODEL_FAIL:-}" == yes ]]; then exit 9; fi
if [[ "$1" == key ]]; then printf '%s\\n' 'disposable-test-key'; fi
''', encoding="utf-8")
        stub = folder / "proot-distro"
        stub.write_text('#!/usr/bin/env bash\nprintf "9381\\n"\n', encoding="utf-8")
        stub.chmod(0o755)
        log = folder / "actions.log"
        env = dict(os.environ, PREFIX="/data/data/com.termux/files/usr",
                   LITERT_INSTALL_TEST_LOG=log.as_posix())
        env["PATH"] = str(folder) + os.pathsep + env.get("PATH", "")
        command = [args.bash, "--noprofile", "--norc", (folder / "install.sh").as_posix()]
        result = subprocess.run(command, env=env, capture_output=True, text=True, encoding="utf-8")
        actions = log.read_text().splitlines() if log.exists() else []
        results["default_installs_model_then_starts"] = result.returncode == 0 and actions == ["setup", "model e2b", "doctor", "key", "start"]
        log.unlink(missing_ok=True)
        result = subprocess.run(command + ["--model", "skip", "--no-start"], env=env, capture_output=True, text=True, encoding="utf-8")
        actions = log.read_text().splitlines() if log.exists() else []
        results["skip_model_no_start"] = result.returncode == 0 and actions == ["setup", "doctor", "key"]
        log.unlink(missing_ok=True)
        result = subprocess.run(command + ["--model", "e4b"], env=dict(env, LITERT_TEST_MODEL_FAIL="yes"), capture_output=True, text=True, encoding="utf-8")
        actions = log.read_text().splitlines() if log.exists() else []
        results["failed_model_does_not_start_server"] = result.returncode != 0 and actions == ["setup", "model e4b"]
        log.unlink(missing_ok=True)
        result = subprocess.run(command + ["--model", "invalid"], env=env, capture_output=True, text=True, encoding="utf-8")
        results["invalid_model_rejected_before_install"] = result.returncode != 0 and not log.exists()
    print(json.dumps(results, indent=2))
    if not all(results.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
