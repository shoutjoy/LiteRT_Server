# LiteRT-LM Studio

## 기술문서 · Skill

설정·설치·모델·기기 연결·운영·빌드 방법은 **[Skill 기술문서 모음](Skill/README.md)**에서 확인하세요.
처음 사용하는 경우 **[빠른 시작](Skill/01_QUICK_START.md)**부터 진행합니다.

| 문서 | 내용 |
| --- | --- |
| [빠른 시작](Skill/01_QUICK_START.md) | PC / 스마트폰 구성 선택과 첫 실행 |
| [데스크톱 설치](Skill/02_DESKTOP_INSTALL.md) | Windows EXE, 소스 실행, macOS / Arch, 런타임·모델 설치 |
| [전체 설정](Skill/03_CONFIGURATION.md) | 기본값, 저장 경로, API 키, CORS, Backend, 로그·트레이 |
| [API · AI Jena 연결](Skill/04_API_CONNECTION.md) | Base URL, 인증, 모델 조회·채팅, 스트리밍 |
| [Android 설치](Skill/05_ANDROID_INSTALL.md) | Termux / Ubuntu 설치, 모델 등록, 실행·업데이트 |
| [네트워크 · 외부 연결](Skill/06_NETWORK.md) | Wi-Fi, 핫스팟, Tailscale, Cloudflare HTTPS |
| [운영 · 문제 해결](Skill/07_OPERATIONS.md) | 로그, 백업·복구, 오류별 점검 순서 |
| [개발 · 빌드 · 검증](Skill/08_BUILD_VALIDATION.md) | 플랫폼 동기화, 배포, CI, 검사와 미검증 범위 |

Python + Tkinter 기반 Windows / macOS / Arch Linux 로컬 서버 관리자입니다.
상단 오른쪽 **AI JENA 열기 →**로 경량 채팅 앱을 오른쪽 독립 창에 열 수 있습니다.
채팅 창에서 서버 시작·모델 조회·스트리밍 대화 및 다른 OpenAI 호환 서버 연결을 지원합니다.
추출 범위와 독립 실행 방법은 [`AI_JENA/README.md`](AI_JENA/README.md)를 확인하세요.
서버 시작·중지·재시작, 트레이 백그라운드 실행, CORS 설정, 내부 설치 콘솔,
Gemma 4 E2B/E4B 다운로드·등록, 공식 문서와 내장 가이드를 제공합니다.
공식 링크 6개는 `설치 & 모델` 탭에서 확인합니다.
`서버 & 연결` 탭에서 API 키 입력·생성·표시·복사를 지원합니다. 키를 설정하면
OpenAI 호환 API에 Bearer 인증을 적용합니다. 키 변경은 서버 재시작 후 적용됩니다.
`API 모델 목록 열기`는 실행 중인 서버에 인증하여 앱 내부에 목록을 표시하며,
서버가 꺼져 있으면 시작 안내를 표시합니다.
메인의 하드웨어 패널은 시스템 전체 CPU·RAM 및 감지 가능한 GPU·NPU 사용량을
2초마다 갱신하며 최근 2분을 그래프로 표시합니다. Windows는 GPU/NPU 성능 카운터를
사용하고 NVIDIA는 nvidia-smi도 지원합니다. NPU는 드라이버가 NPU/Compute Engine
성능 카운터를 제공해야 표시되며, 미지원 장치의 사용량을 0%로 대신 표시하지 않습니다.
macOS/Linux의 내장 GPU·NPU 수집은 아직 지원하지 않습니다.

## 스마트폰 서버 (Android / Termux)

GitHub ZIP을 받은 폰에서는 `mobile/INSTALL.html`을 먼저 여세요.
`Install-Mobile.sh`를 Termux로 공유한 뒤 한 줄 명령으로 서버·모델 설치와 시작을 진행할 수 있습니다.

스마트폰에서 LiteRT-LM을 실행하고 PC·다른 스마트폰 브라우저에서 접속하는 독립 구성은
[`mobile/`](mobile/README.md)에 있습니다. Termux + Ubuntu CPU 실행, 접속 키 인증,
웹 채팅·서버 제어, OpenAI 호환 API, Cloudflare Tunnel 접속을 제공합니다.

`mobile/build.bat` 또는 `python mobile/package.py`로 `mobile/dist/LiteRTLM-Mobile.zip`을 생성합니다.
스마트폰에 ZIP을 내려받아 압축을 풀고 `mobile` 폴더에서
`bash mobile.sh setup` → `bash mobile.sh model e2b` → `bash mobile.sh start`로 실행합니다.
실제 Android 기기·모델 추론·터널 연결은 아직 실기기 검증 전입니다.

## Windows 실행

`dist/windows/LiteRTLM-Launcher.exe` → `start.bat` → `LiteRTLMStudio.exe` 순서로 실행합니다.
`start.bat` 또는 `LiteRTLMStudio.exe`를 직접 실행해도 됩니다.
기존 EXE가 실행 중인 상태에서 빌드하면 날짜가 붙은 새 EXE를 만들고 start.bat을 새 파일에 연결합니다.
최신 직접 실행 파일명은 dist/windows/build-info.json의 executable 항목에서 확인하세요.
배포할 때는 dist/windows 폴더 전체를 복사하세요. 대상 PC에 Python은 필요하지 않습니다.
LiteRT-LM 런타임과 모델은 앱의 설치 버튼으로 별도 설치합니다.

창 상단의 **닫기(X)를 누르면 시스템 트레이로 보내기** 체크박스로 닫기 동작을 선택합니다.
기본값은 해제입니다. 앱을 다시 실행하면 새 관리자를 만들지 않고 기존 창을 표시합니다.
체크하면 서버를 계속 실행하며 트레이로 이동하고, 해제하면 서버를 중지한 뒤 앱을 종료합니다.
선택은 즉시 저장되며 다음 실행에도 유지됩니다. 트레이 아이콘의 `창 열기`로 복원하거나
`서버 중지 후 종료`로 완전히 종료할 수 있습니다.

## 빌드

Windows: `build.bat`
macOS / Arch: `sh build.sh`

결과는 각각 `dist/windows`, `dist/mac`, `dist/linux`에 생성됩니다.
현재 OS의 실행 파일을 만들고, 다른 OS 폴더에는 해당 OS에서 빌드할 소스 ZIP을 자동 생성합니다.
PyInstaller는 교차 컴파일을 지원하지 않으므로 각 OS에서 네이티브 빌드합니다.
Windows에서 실행한 빌드는 Windows EXE를 만듭니다.
`.github/workflows/build.yml`은 GitHub push 또는 수동 실행 시 Windows, macOS, Linux와 Arch 네이티브 빌드를 수행하고 아티팩트로 저장합니다.
워크플로를 실제 실행하려면 이 프로젝트를 GitHub 저장소에 업로드해야 합니다.
macOS 앱은 코드서명/공증되지 않았습니다. 배포 시 서명·공증을 별도로 구성하세요.
Mac runner의 아키텍처와 빌드 OS 정보는 build-info.json에 기록됩니다. Intel/Apple Silicon은 해당 아키텍처에서 별도 빌드하세요.

## 자동 동기화 브릿지

정본은 `apps/windows/`입니다. 공통 기능을 수정하면 다른 플랫폼 폴더를 자동 생성합니다.

```sh
python tools/bridge.py                  # 즉시 동기화
python tools/bridge.py --watch          # 변경 감시 및 자동 동기화
python tools/bridge.py --watch --build  # 동기화 후 현재 OS 빌드
python tools/bridge.py --check          # 플랫폼 간 불일치 검사
```

Windows에서는 `bridge-watch.bat`를 실행하면 됩니다.
모든 빌드 전에 자동 동기화하며, 플랫폼 폴더의 별도 복사본은 직접 편집하지 않습니다.
OS 차이는 공통 코드의 platform 분기로 처리합니다.
로컬 감시만으로 다른 컴퓨터에서 빌드가 실행되지는 않습니다. GitHub push가 3개 OS CI를 시작합니다.

## 소스 실행 및 검사

```sh
python -m pip install -r requirements.txt
python apps/windows/main.py
python -m unittest discover -s tests -v
```

macOS는 `apps/mac/main.py`, Arch는 `apps/linux/main.py`를 사용합니다.
가이드: [docs/GUIDE.md](docs/GUIDE.md)
검증 및 남은 제한: [docs/VALIDATION.md](docs/VALIDATION.md)

공식 정보: [설치](https://developers.google.com/edge/litert-lm/cli/installation), [서버](https://developers.google.com/edge/litert-lm/cli/openai_server).
