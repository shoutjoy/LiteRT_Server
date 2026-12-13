# 개발 · 빌드 · 검증

[문서 목록](README.md) · [데스크톱 검증 기록](../docs/VALIDATION.md) · [모바일 검증 기록](../mobile/VALIDATION.md)

아래 명령은 별도 안내가 없으면 프로젝트 루트에서 실행합니다.

## 소스 구조

| 위치 | 역할 |
| --- | --- |
| `apps/windows` | 데스크톱 공통 소스 정본 |
| `apps/mac`, `apps/linux` | 브릿지가 생성하는 플랫폼 사본 |
| `tools/bridge.py` | 동기화·감시·불일치 검사 |
| `tools/build.py` | 현재 OS 네이티브 앱 및 다른 OS용 소스 ZIP 생성 |
| `mobile` | 독립 Termux 서버·웹앱·ZIP 빌드 |
| `AI_JENA` | 미연결 채팅 UI·relay 코드. 현재 자산 불완전 |
| `tests`, `tools/check_*.py`, `tools/smoke_ui.py` | 자동 검사와 실행 환경 검사 |
| `docs`, `mobile/VALIDATION.md`, `artifacts` | 기존 가이드·검증 기록·검사 산출물 |
| `Skill` | 이번에 정리한 기술문서와 색인 |

## 플랫폼 동기화

`apps/windows`를 수정하고 OS 차이는 공통 코드의 platform 분기로 처리합니다.
생성된 mac/Linux 사본을 직접 수정하면 다음 동기화에서 덮어쓸 수 있습니다.

```bash
python tools/bridge.py
python tools/bridge.py --check
python tools/bridge.py --watch
python tools/bridge.py --watch --build
```

Windows의 `bridge-watch.bat`도 감시를 시작합니다.
모든 데스크톱 빌드는 먼저 동기화합니다. 로컬 감시는 다른 컴퓨터의 빌드를 시작하지 않습니다.
현재 감시 지문은 정본 Python 코드와 `docs/*.md`를 대상으로 하며 `Skill/` 변경은 감시하지 않습니다.

## 데스크톱 빌드

uv를 먼저 준비한 뒤 Windows에서는 `build.bat`, macOS/Linux에서는 `sh build.sh`를 실행합니다.
빌드 스크립트가 `.venv`와 `requirements-build.txt` 의존성을 준비합니다.
이미 빌드 환경을 준비했다면 해당 가상환경 Python으로 `python tools/build.py`를 실행할 수도 있습니다.

결과는 `dist/windows`, `dist/mac`, `dist/linux`입니다.
현재 OS만 네이티브 실행 파일을 만들며 다른 OS 폴더에는 소스 빌드 ZIP을 생성합니다.
PyInstaller 교차 컴파일은 지원하지 않으므로 각 OS·아키텍처에서 빌드합니다.
Windows 배포는 결과 폴더 전체를 복사하고 `build-info.json`의 실행 파일명을 확인합니다.
macOS 앱은 별도 서명·공증 구성이 필요하며 현재 빌드는 이를 제공하지 않습니다.

현재 `tools/build.py`는 `docs`를 내장·복사하지만 `Skill`은 포함하지 않습니다.
다른 OS용 소스 ZIP도 전체 프로젝트의 백업은 아닙니다.
현재 ZIP 수집 대상에는 `AI_JENA`, `mobile`, `Skill`이 포함되지 않습니다.

## 모바일 독립 패키지

```bash
python mobile/package.py
```

또는 `mobile` 폴더에서 `build.bat` / `sh build.sh`를 실행합니다.
`mobile/dist/LiteRTLM-Mobile.zip`과 `.sha256`이 생성됩니다.
ZIP에는 자체 빌드 스크립트가 있어 프로젝트 상위 폴더 없이 다시 패키징할 수 있습니다.
이 작업은 APK 컴파일·런타임 설치·모델 다운로드를 수행하지 않습니다.

## 검사

소스 실행 의존성을 설치한 Python에서 수행합니다.

```bash
python -m unittest discover -s tests -v
python tools/bridge.py --check
node --check mobile/web/app.js
bash -n mobile/mobile.sh mobile/scripts/install-runtime.sh
```

Windows에서 마지막 명령은 Bash를 사용할 수 있는 환경이 필요합니다.
UI 검사는 일반 데스크톱 세션에서 `python tools/smoke_ui.py`로 실행합니다.
패키지 검사 `python tools/check_packaged.py`는 Windows 빌드와 실제 데스크톱 환경이 필요합니다.
두 검사는 화면·프로세스·트레이에 영향을 줄 수 있으므로 실행 환경을 구분합니다.

데스크톱 런타임 검사는 프로젝트의 `.runtime-check/Scripts/litert-lm.exe`를 고정 경로로 사용합니다.
해당 가상환경에 `litert-lm==0.20.1`을 설치한 Windows 환경에서 실행합니다.
모바일 런타임 검사에는 설치된 CLI 경로를 `--cli`로 전달합니다.

```bash
python tools/check_runtime.py
python tools/check_mobile_runtime.py --cli /path/to/litert-lm
```

이 스크립트들은 실제 서버 HTTP·상태·인증 등을 검사하지만 모델 가중치 추론 성공을 검증하지 않습니다.
`artifacts` 파일은 해당 실행 시점의 결과이며 이후 코드의 성공을 자동 보장하지 않습니다.

## CI와 미검증 범위

`.github/workflows/build.yml`에는 Windows·macOS·Ubuntu·Arch 빌드,
`.github/workflows/mobile.yml`에는 모바일 문법 검사·테스트·ZIP 생성이 정의되어 있습니다.
실제 GitHub 저장소에 업로드한 뒤 workflow 실행과 아티팩트 생성 여부를 확인해야 합니다.
현재 작업 폴더에는 Git 저장소·원격 주소가 없습니다.
push 실행은 각 workflow의 `paths` 조건을 따르므로 README·Skill 문서만 바꾸면 자동 실행되지 않습니다.

기존 기록상 실제 Android 설치·추론, 다른 기기의 Wi-Fi·Tailscale·Cloudflare 연결,
macOS/Arch 네이티브 앱·GPU 호환성 등은 추가 검증이 필요합니다.
검사 개수·결과·실행 날짜의 원문은 위 검증 기록을 참고합니다.
이번 문서 정리는 해당 실행 검사를 새로 수행하거나 EXE·ZIP을 재빌드하지 않습니다.
