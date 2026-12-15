#!/usr/bin/env bash
# Invoke with bash: Android shared storage and ZIP downloads do not preserve +x.
set -euo pipefail
HERE="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
APP=/root/litertlm-mobile
DISTRO=ubuntu
ACTION="${1:-help}"
if (($#)); then shift; fi
need_termux() {
  if [[ -z "${PREFIX:-}" || "$PREFIX" != *com.termux* ]]; then
    echo 'Android Termux 터미널에서 실행하세요. PC 개발 검사는 python mobile/server.py를 사용하세요.' >&2
    exit 1
  fi
}
inside() { proot-distro login "$DISTRO" --shared-tmp -- "$@"; }
app_python() { inside "$APP/.venv/bin/python" "$APP/server.py" "$@"; }
need_install() {
  command -v proot-distro >/dev/null || { echo '먼저 bash mobile.sh setup'; exit 1; }
  inside test -x "$APP/.venv/bin/litert-lm" || { echo '먼저 bash mobile.sh setup'; exit 1; }
}
case "$ACTION" in
  setup)
    need_termux
    [[ "$(uname -m)" == aarch64 ]] || { echo '이 설치 경로는 ARM64 Android 전용입니다.' >&2; exit 1; }
    pkg update -y
    pkg install -y proot-distro tar
    # A successful login is the authoritative installed-distro check.
    if ! inside true 2>/dev/null; then proot-distro install "$DISTRO"; fi
    inside mkdir -p "$APP"
    # Copy only shipped files. Keep the existing venv, model registry and settings.
    tar -C "$HERE" -cf - server.py requirements.txt web scripts README.md VALIDATION.md | inside tar -xf - -C "$APP"
    inside bash "$APP/scripts/install-runtime.sh"
    echo '설치 완료. bash mobile.sh model e2b → bash mobile.sh key → bash mobile.sh start'
    ;;
  start)
    need_termux; need_install
    command -v termux-wake-lock >/dev/null && termux-wake-lock || true
    trap 'command -v termux-wake-unlock >/dev/null && termux-wake-unlock || true' EXIT
    app_python "$@"
    ;;
  key)
    need_termux; need_install; app_python --show-key
    ;;
  check)
    need_termux; need_install; app_python --diagnose
    ;;
  links)
    need_termux; need_install; app_python --connections
    ;;
  wifi|tailscale|https)
    need_termux; need_install
    KIND="$ACTION"
    if [[ "$KIND" == https ]]; then KIND=public; fi
    if [[ "$KIND" == tailscale ]]; then
      echo '1. 서버 폰과 PC/다른 폰에 Android/PC용 Tailscale 앱을 설치하세요: https://tailscale.com/download'
      echo '2. 같은 계정/네트워크에 연결하고 서버 폰의 100.x.x.x 주소를 복사하세요.'
      echo '3. 아래에 붙여넣으세요. Ubuntu에 Tailscale을 설치할 필요가 없습니다.'
    fi
    ADDRESS="${1:-}"
    if [[ -z "$ADDRESS" ]]; then read -rp '서버 스마트폰의 IP 또는 URL: ' ADDRESS; fi
    [[ -n "$ADDRESS" ]] || { echo '주소를 입력하지 않아 취소했습니다.'; exit 1; }
    app_python --set-address "$KIND" "$ADDRESS"
    echo 'AI Jena에서는 OpenAI 호환 제공자와 위 Base URL, bash mobile.sh key의 키를 사용하세요.'
    ;;
  model)
    need_termux; need_install
    MODEL="${1:-e2b}"
    case "$MODEL" in
      e2b|e4b)
        SIZE="${MODEL^^}"
        inside "$APP/.venv/bin/litert-lm" import \
          "--from-huggingface-repo=litert-community/gemma-4-${SIZE}-it-litert-lm" \
          "gemma-4-${SIZE}-it.litertlm" "gemma4-${MODEL}"
        ;;
      *) echo '사용법: bash mobile.sh model e2b|e4b' >&2; exit 1 ;;
    esac
    ;;
  import)
    need_termux; need_install
    [[ $# -eq 2 ]] || { echo '사용법: bash mobile.sh import /sdcard/Download/model.litertlm model-name'; exit 1; }
    # Copy a user-selected file to private executable storage before registering.
    [[ -f "$1" && "$1" == *.litertlm ]] || { echo '.litertlm 모델 파일이 없습니다.'; exit 1; }
    [[ "$2" =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]] || { echo '모델 이름은 영문·숫자·밑줄·하이픈만 사용하세요.'; exit 1; }
    inside mkdir -p /root/litertlm-model-import
    inside test ! -e "/root/litertlm-model-import/$2.litertlm" || { echo '동일 이름의 가져오기 파일이 있습니다. 다른 모델 이름을 지정하세요.'; exit 1; }
    inside bash -c 'cat > "$1"' _ "/root/litertlm-model-import/$2.litertlm" < "$1"
    inside "$APP/.venv/bin/litert-lm" import "/root/litertlm-model-import/$2.litertlm" "$2"
    ;;
  models)
    need_termux; need_install; inside "$APP/.venv/bin/litert-lm" list
    ;;
  doctor)
    need_termux; need_install
    echo "Android architecture: $(uname -m)"
    inside "$APP/.venv/bin/python" -c 'import platform; import litert_lm; print("Runtime import OK:", platform.platform())'
    inside "$APP/.venv/bin/litert-lm" --version
    inside "$APP/.venv/bin/litert-lm" list
    echo '설정·로그: bash mobile.sh shell → /root/.litertlm-mobile/'
    ;;
  tunnel)
    need_termux; need_install
    command -v cloudflared >/dev/null || pkg install -y cloudflared
    command -v python >/dev/null || pkg install -y python
    # This must run in a second Termux session while `start` remains active.
    PORT="$(app_python --print-port)"
    exec python "$HERE/scripts/tunnel.py" "$PORT"
    ;;
  tunnel-named)
    need_termux
    command -v cloudflared >/dev/null || pkg install -y cloudflared
    [[ -n "${TUNNEL_TOKEN:-}" ]] || { echo 'Cloudflare의 터널 토큰을 TUNNEL_TOKEN 환경 변수로 설정하세요.'; exit 1; }
    exec cloudflared tunnel --no-autoupdate run
    ;;
  shell)
    need_termux; need_install
    inside bash -c 'export PATH=/root/litertlm-mobile/.venv/bin:$PATH; cd /root/litertlm-mobile; exec bash'
    ;;
  *)
    cat <<'HELP'
LiteRT-LM Mobile — Android ARM64 / Termux
bash mobile.sh setup                 Ubuntu + CPU 런타임 설치 / 앱 파일 업데이트
bash mobile.sh model e2b             Gemma 4 E2B 다운로드·등록 (e4b도 가능)
bash mobile.sh import FILE NAME      로컬 .litertlm 파일 등록
bash mobile.sh models                등록 모델 조회
bash mobile.sh key                   PC·스마트폰용 접속 키 확인
bash mobile.sh check                 실행 중 서버의 CORS·인증·모델·준비 상태 진단
bash mobile.sh links                 Wi-Fi/Tailscale/HTTPS 접속 주소 확인
bash mobile.sh wifi IP               Wi-Fi/핫스팟 IP 등록
bash mobile.sh tailscale [IP]        Tailscale 간편 설정 안내·주소 등록
bash mobile.sh https URL             고정 HTTPS 접속 주소 등록
bash mobile.sh start                 서버 실행 (중지: Ctrl+C)
bash mobile.sh doctor                런타임 설치 확인
bash mobile.sh tunnel                임시 HTTPS 실행·주소 자동 등록 (별도 세션)
bash mobile.sh tunnel-named          TUNNEL_TOKEN으로 고정 터널 실행
bash mobile.sh shell                 Ubuntu 설정·로그·CLI 작업
HELP
    ;;
esac
