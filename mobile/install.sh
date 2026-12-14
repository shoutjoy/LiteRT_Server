#!/usr/bin/env bash
# One invocation installs the runtime, selected model, then starts the server.
set -euo pipefail
HERE="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
MODEL=e2b
START=yes
while (($#)); do
  case "$1" in
    --model) [[ $# -ge 2 ]] || { echo '--model e2b|e4b|skip'; exit 1; }; MODEL="$2"; shift 2 ;;
    --no-start) START=no; shift ;;
    *) echo '사용법: bash install.sh [--model e2b|e4b|skip] [--no-start]'; exit 1 ;;
  esac
done
case "$MODEL" in e2b|e4b|skip) ;; *) echo '지원 모델: e2b, e4b, skip'; exit 1 ;; esac
if [[ -z "${PREFIX:-}" || "$PREFIX" != *com.termux* ]]; then
  echo 'Android Termux에서 실행하세요. INSTALL.html의 설치 순서를 확인하세요.' >&2
  exit 1
fi
trap 'echo "설치가 중단되었습니다. 같은 설치 명령으로 다시 시도할 수 있습니다. 모델 접근 제한은 README.md를 확인하세요." >&2' ERR
echo '[1/4] 스마트폰 서버와 Ubuntu 런타임 설치'
bash "$HERE/mobile.sh" setup
if [[ "$MODEL" != skip ]]; then
  echo "[2/4] Gemma 4 ${MODEL^^} 다운로드·등록 (이미 받은 파일은 런타임에서 재사용)"
  bash "$HERE/mobile.sh" model "$MODEL"
else
  echo '[2/4] 모델 다운로드 생략'
fi
echo '[3/4] 설치 점검 및 접속 키 확인'
bash "$HERE/mobile.sh" doctor
echo '────────────────────────────────────────'
echo 'AI Jena 제공자: OpenAI 호환'
PORT="$(proot-distro login ubuntu --shared-tmp -- /root/litertlm-mobile/.venv/bin/python /root/litertlm-mobile/server.py --print-port)"
echo "같은 폰 Base URL: http://127.0.0.1:$PORT/v1"
echo '접속 키 (복사해서 AI Jena의 API Key에 입력):'
bash "$HERE/mobile.sh" key
echo '────────────────────────────────────────'
echo 'MDpro: https://mdproviewer.vercel.app/'
echo "다음 실행: bash \"$HERE/mobile.sh\" start"
if [[ "$START" == yes ]]; then
  echo '[4/4] 서버 시작 — 이 Termux 세션을 유지하세요. 종료는 Ctrl+C'
  trap - ERR
  bash "$HERE/mobile.sh" start
else
  echo '[4/4] 설치 완료 — 서버 자동 시작 생략'
fi
