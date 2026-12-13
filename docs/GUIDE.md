# LiteRT-LM Studio 사용 가이드

1. 설치 & 모델 → uv + LiteRT-LM 설치 / 복구
2. Gemma 4 E2B 또는 E4B 설치 (Hugging Face에서 내려받아 로컬 레지스트리에 등록)
3. 서버 & 연결 → 호스트·포트·CORS·Backend 선택 → 서버 시작
4. 실행 중 표시가 나오면 http://127.0.0.1:9379/v1 을 API base URL로 사용

## Windows 설치 명령

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
uv tool install litert-lm
```

앱은 검증 기준 버전인 litert-lm==0.20.1로 설치합니다.
설치, 다운로드, 테스트 출력은 내부 콘솔에서 확인할 수 있습니다.
앱의 콘솔은 명령 실행 로그를 보여줍니다. 임의 셸 명령 입력 기능은 없습니다.

## macOS / Arch Linux 설치

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
uv tool install litert-lm
```

소스 앱 실행에는 Python 3.10 이상, Tk와 requirements.txt가 필요합니다.
Arch: sudo pacman -S python tk curl
macOS Homebrew Python 사용 시 Python 버전과 맞는 python-tk 패키지를 설치하세요.
Mac 앱은 메뉴 막대, Arch 앱은 데스크톱의 시스템 트레이를 사용합니다.
GNOME/Wayland에서는 AppIndicator/트레이 확장이 필요할 수 있습니다.
트레이 준비 실패 시 창을 유지하여 서버 제어를 잃지 않도록 합니다.

## 모델 설치

```sh
litert-lm import --from-huggingface-repo=litert-community/gemma-4-E2B-it-litert-lm gemma-4-E2B-it.litertlm
litert-lm import --from-huggingface-repo=litert-community/gemma-4-E4B-it-litert-lm gemma-4-E4B-it.litertlm
litert-lm list
```

모델 저장소는 기본적으로 ~/.litert-lm 입니다. 모델은 앱/EXE에 포함하지 않습니다.
수 GB의 디스크 공간과 다운로드 시간이 필요합니다. 실패 시 콘솔 오류를 확인하고 재시도하세요.

## GPU 테스트

```sh
litert-lm run --from-huggingface-repo=litert-community/gemma-4-E2B-it-litert-lm gemma-4-E2B-it.litertlm --backend=gpu --prompt="What is the capital of France?"
```

앱의 E2B 테스트 버튼은 이미 등록한 로컬 모델을 사용합니다.
GPU 지원은 OS·GPU·드라이버와 LiteRT-LM 빌드에 따라 다릅니다. 오류 시 CPU를 선택하고 재시작하세요.

## 서버와 CORS

```sh
litert-lm serve --host 127.0.0.1 --port 9379 --cors-origin http://127.0.0.1:8765 --cors-origin http://localhost:8765
```

CORS는 브라우저의 접속 origin을 허용합니다. 한 줄에 하나씩 http(s)://호스트:포트 형식으로 입력하세요.
경로와 끝의 슬래시는 넣지 않습니다. 빈 목록은 CORS 허용 origin 없음입니다.
0.0.0.0은 LAN 공개 주소입니다. API 키를 설정하면 Bearer 인증을 적용합니다.
Backend는 앱 전용 engine.json의 default.backend로 적용하고 serve --config로 전달합니다.
기존 ~/.litert-lm/config.json 파일은 수정하지 않습니다.
서버는 등록된 모델을 요청 시 동적으로 로드합니다. 모델 설치가 끝나도 첫 추론에는 시간이 걸립니다.

## OpenAI 호환 API

GET http://127.0.0.1:9379/v1/models
POST http://127.0.0.1:9379/v1/chat/completions

서버 & 연결 탭에서 API 키를 입력하거나 `키 생성`을 누르고 설정을 저장한 뒤 서버를 시작하세요.
실행 중 키를 바꾸면 재시작해야 적용됩니다. `표시`로 키를 확인하고 `복사`로 클라이언트에 입력할 수 있습니다.
API 키는 앱의 로컬 settings.json에 평문으로 저장됩니다. 키를 비워두면 인증 없이 사용할 수 있습니다.
클라이언트는 Base URL에 위 /v1 주소, API 키에 앱에서 설정한 동일한 값을 입력합니다.
HTTP 요청에는 `Authorization: Bearer 설정한키` 헤더를 추가합니다. 누락되거나 다른 키는 HTTP 401입니다.
키가 비어 있고 클라이언트가 키 입력을 요구하면 임의의 값(예: local)을 입력해도 됩니다.

`API 모델 목록 열기`는 앱 내부 창에서 실행 중인 서버의 모델 목록을 조회합니다.
서버가 중지되었거나 아직 준비 중이면 안내를 표시합니다. 먼저 `서버 시작` 후 `실행 중`을 확인하세요.
설정을 편집 중이어도 이 버튼은 현재 실행 중인 서버의 주소와 키로 조회합니다.
모델이 없으면 설치 & 모델 탭에서 모델을 등록하세요.
브라우저 주소창에 /v1/models를 직접 입력하면 인증 헤더가 없어 키 설정 시 401이 발생합니다.

```json
{"model":"gemma-4-E2B-it.litertlm","messages":[{"role":"user","content":"Hello"}],"max_tokens":64}
```

## 닫기와 종료

창의 X 버튼: 트레이 옵션이 켜져 있으면 창을 숨기고 서버를 유지합니다.
트레이 메뉴의 창 열기: 앱을 다시 표시합니다.
서버 중지 후 앱 종료: 앱이 시작한 서버와 진행 작업의 자식 프로세스를 중지합니다.
트레이 옵션이 꺼져 있으면 X 버튼으로 서버와 앱이 함께 종료됩니다.
설정 변경은 저장 후 서버 재시작 시 적용됩니다.

## 공식 링크

메인 페이지의 공식 링크 영역에서 각 주소 오른쪽의 브라우저 열기 버튼을 누르세요.

## 콘솔 · 토큰 · 로그 파일

앱의 API 주소로 들어온 요청의 model/messages/input과 응답 content/tool_calls,
서버 usage(입력·출력·합계 토큰 수)를 실행 콘솔에 표시하고 logs/studio.log에 저장합니다.
스트리밍 응답은 생성되는 조각마다 표시합니다. 조각 개수가 토큰 수를 의미하지는 않습니다.
정확한 토큰 수는 서버가 반환한 usage 값만 표시합니다.
스트리밍 클라이언트는 stream_options: {"include_usage": true}를 요청에 넣어야 usage를 받을 수 있습니다.
원시 tokenizer ID는 API가 제공하지 않으므로 표시하지 않습니다.
입력·출력 토큰/내용 기록 체크를 끄면 요청·응답 내용과 usage 기록을 중지합니다.
대화 내용이 로컬 파일에도 저장되므로 필요한 경우 이 옵션을 끄세요. 인증 헤더는 기록하지 않습니다.
로그 파일 탭에서 최근 로그를 읽고, 새로고침하거나 파일·폴더를 외부 프로그램으로 열 수 있습니다.
로그는 파일당 5MB, 백업 3개로 순환 보관합니다. 기록 옵션을 꺼도 기존 로그는 유지됩니다.
API 트래픽 관찰을 위해 지정 포트는 앱이 수신하고 LiteRT-LM은 내부 loopback 포트에서 실행됩니다.
앱을 통해 시작한 서버로 들어온 요청만 기록됩니다. 다른 프로그램에서 따로 실행한 서버는 관찰하지 않습니다.

홈페이지: https://developers.google.com/edge/litert-lm
설치: https://developers.google.com/edge/litert-lm/cli/installation
서버: https://developers.google.com/edge/litert-lm/cli/openai_server
설정: https://developers.google.com/edge/litert-lm/cli/configuration
소스: https://github.com/google-ai-edge/LiteRT-LM
uv: https://docs.astral.sh/uv/
