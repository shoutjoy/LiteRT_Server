# 데스크톱 설치

[문서 목록](README.md) · [전체 설정](03_CONFIGURATION.md)

## Windows 배포본

`dist/windows` 폴더 전체를 대상 PC에 복사합니다. 대상 PC에 Python은 필요하지 않습니다.
`LiteRTLM-Launcher.exe` → `start.bat` → GUI 실행 파일 순서로 실행됩니다.
`start.bat` 또는 GUI EXE를 직접 실행할 수도 있습니다.
기존 EXE가 사용 중인 상태로 빌드하면 날짜가 붙은 새 파일이 생길 수 있으므로
직접 실행 파일명은 `dist/windows/build-info.json`의 `executable` 값으로 확인합니다.

실행 파일에는 모델과 LiteRT-LM 런타임이 포함되지 않습니다.
앱의 **설치 & 모델**에서 런타임 설치와 모델 등록을 각각 수행합니다.

## 소스 실행

Python 3.10 이상과 Tk가 필요합니다. 아래 명령은 프로젝트 루트에서 실행합니다.

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe apps/windows/main.py
```

macOS / Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python apps/mac/main.py
# Linux에서는 마지막 명령을 다음으로 변경
# .venv/bin/python apps/linux/main.py
```

Arch는 `sudo pacman -S python tk curl`로 시스템 의존성을 준비합니다.
macOS Homebrew Python은 사용 중인 Python 버전에 맞는 `python-tk` 패키지가 필요합니다.
트레이는 macOS 메뉴 막대와 Linux 데스크톱 트레이를 사용하며,
GNOME/Wayland 환경에는 트레이 확장이 필요할 수 있습니다.

## uv와 런타임

앱의 설치 버튼은 uv를 찾고, 없으면 설치한 뒤 `litert-lm==0.20.1`을 설치·업그레이드합니다.
수동으로 같은 버전을 설치하려면 다음 명령을 사용합니다.

Windows PowerShell:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
uv tool install --upgrade litert-lm==0.20.1
```

macOS / Linux:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv tool install --upgrade litert-lm==0.20.1
```

새 터미널에서 `uv --version`, `litert-lm --version`으로 확인합니다.
앱은 PATH 외에 사용자 홈의 `.local/bin`, `.cargo/bin`에서도 실행 파일을 찾습니다.
설치 로그는 내부 콘솔에서 확인합니다. 콘솔에는 임의 셸 명령 입력 기능이 없습니다.

## 모델 다운로드·등록

앱의 E2B/E4B 설치 버튼 또는 아래 CLI를 사용합니다.

```bash
litert-lm import --from-huggingface-repo=litert-community/gemma-4-E2B-it-litert-lm gemma-4-E2B-it.litertlm
litert-lm import --from-huggingface-repo=litert-community/gemma-4-E4B-it-litert-lm gemma-4-E4B-it.litertlm
litert-lm list
```

기본 모델 저장소는 `~/.litert-lm`입니다. 다운로드 공간과 로딩용 메모리가 필요합니다.
접근 제한 오류는 모델 저장소의 이용 약관·계정 접근 권한을 확인합니다.
서버는 등록된 모델을 요청 시 로드하므로 설치 후 첫 요청은 느릴 수 있습니다.
GPU 사용 가능 여부는 OS·드라이버·런타임에 따라 다릅니다. 실패하면 CPU로 변경하고 서버를 재시작합니다.

수동 CLI로 별도 서버를 실행하면 앱의 트래픽 기록·키 인증 계층을 거치지 않습니다.
일반 사용에서는 앱의 서버 시작 버튼을 사용하세요.
