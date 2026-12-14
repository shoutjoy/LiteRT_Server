#!/usr/bin/env bash
# Generated Install-Mobile.sh embeds the complete mobile application below.
set -euo pipefail
if [[ -z "${PREFIX:-}" || "$PREFIX" != *com.termux* ]]; then
  echo '이 파일은 Android Termux에서 실행합니다. 옆의 INSTALL.html을 먼저 여세요.' >&2
  exit 1
fi
[[ "$(uname -m)" == aarch64 ]] || { echo 'ARM64 Android 폰에서 실행하세요.'; exit 1; }
echo 'LiteRT-LM Mobile — 설치 파일 확인 및 준비'
pkg update -y
pkg install -y python
python - "$0" "$HOME/litertlm-phone" <<'PY'
import base64
import hashlib
import io
from pathlib import Path, PurePosixPath
import stat
import sys
import zipfile

carrier = Path(sys.argv[1]).read_bytes()
marker = b"\n#__LITERT_PAYLOAD__\n"
if marker not in carrier:
    raise SystemExit("빌드된 Install-Mobile.sh를 사용하세요. 원본 헤더만으로 설치할 수 없습니다.")
payload = base64.b64decode(carrier.split(marker, 1)[1].replace(b"\n", b""), validate=True)
if hashlib.sha256(payload).hexdigest() != "__PAYLOAD_SHA256__":
    raise SystemExit("설치 파일이 손상되었습니다. 다시 내려받으세요.")
target = Path(sys.argv[2]).resolve()
with zipfile.ZipFile(io.BytesIO(payload)) as archive:
    items = archive.infolist()
    if len(items) > 1000 or sum(item.file_size for item in items) > 50 * 1024 * 1024:
        raise SystemExit("예상 크기를 벗어난 설치 파일입니다.")
    for item in items:
        path = PurePosixPath(item.filename)
        if (not path.parts or path.parts[0] != "mobile" or path.is_absolute()
                or ".." in path.parts or "\\" in item.filename or ":" in item.filename
                or stat.S_ISLNK(item.external_attr >> 16)):
            raise SystemExit("잘못된 설치 경로입니다.")
        resolved = target.joinpath(*path.parts).resolve()
        if not resolved.is_relative_to(target):
            raise SystemExit("설치 경로가 대상 폴더를 벗어났습니다.")
    target.mkdir(parents=True, exist_ok=True)
    archive.extractall(target)
print("앱 파일 준비 완료:", target / "mobile")
PY
bash "$HOME/litertlm-phone/mobile/install.sh" "$@"
exit $?
#__LITERT_PAYLOAD__
