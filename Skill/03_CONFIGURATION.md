# 전체 설정과 저장 위치

[문서 목록](README.md) · [API 연결](04_API_CONNECTION.md)

## 데스크톱 설정

**서버 & 연결**에서 설정을 저장하고 서버를 시작하거나 재시작합니다.

| 항목 / 저장 필드 | 기본값 | 의미 |
| --- | --- | --- |
| 호스트 `host` | `127.0.0.1` | 같은 PC만 접근. `localhost`, `0.0.0.0`도 선택 가능 |
| 포트 `port` | `9379` | 공개 API 포트, 1~65535 범위 |
| Backend `backend` | `gpu` | `gpu` 또는 `cpu` |
| 허용 출처 `origins` | `http://127.0.0.1:8765` 및 `http://localhost:8765` | 줄바꿈으로 구분한 origin 문자열 |
| API 키 `api_key` | 빈 문자열 | 비어 있으면 인증 없음. 설정하면 Bearer 인증 |
| 트레이 `tray` | `true` | X 버튼으로 창을 숨기고 서버 유지 |
| 내용 기록 `capture_tokens` | `true` | 요청·응답 내용과 usage 기록 |

API 키는 공백 없는 ASCII 영문·숫자·기호, 최대 512자입니다.
키 입력·생성·표시·복사를 지원하며 로컬 설정 파일에 평문으로 저장합니다.
키·호스트·포트·CORS·Backend 변경은 실행 중 서버를 재시작해야 반영됩니다.
내용 기록과 트레이 옵션은 저장 시 적용됩니다. 기존 로그는 자동 삭제되지 않습니다.

CORS는 브라우저에서 요청을 보내는 웹페이지의 출처입니다.
`https://example.com` 또는 `http://localhost:8765`처럼 입력하고 경로·끝 슬래시·쿼리를 넣지 않습니다.
빈 목록은 허용 출처가 없다는 의미입니다. CORS 설정은 네트워크 연결이나 인증을 대신하지 않습니다.

## 데스크톱 데이터 경로

| OS | 기본 데이터 폴더 |
| --- | --- |
| Windows | `%LOCALAPPDATA%\LiteRTLMStudio` |
| macOS | `~/Library/Application Support/LiteRTLMStudio` |
| Linux | `~/.config/LiteRTLMStudio` |

| 파일 | 용도 |
| --- | --- |
| `settings.json` | UI 설정과 API 키 |
| `engine.json` | 앱이 생성하는 `default.backend` 런타임 설정 |
| `logs/studio.log` | 실행 로그와 기록을 켠 API 내용·usage |

`engine.json`은 서버 시작 시 생성되므로 Backend는 UI에서 변경합니다.
기존 `~/.litert-lm/config.json`은 앱이 수정하지 않습니다.
지정 공개 포트는 앱 게이트웨이가 받고 추론 서버는 별도 임시 loopback 포트에서 실행합니다.
클라이언트에는 내부 포트 대신 공개 포트를 입력합니다.

## Android 설정

Termux에서 `bash mobile.sh shell`로 Ubuntu에 들어가 설정 파일을 수정합니다.
전체 서버를 Ctrl+C로 종료한 상태에서 편집하고, 다시 `bash mobile.sh start`로 실행합니다.

| 필드 | 기본값 / 조건 |
| --- | --- |
| `host` | `0.0.0.0`; `127.0.0.1`도 허용 |
| `port` | 게이트웨이 `9381`, 정수 1024~65535 |
| `upstream_port` | 내부 추론 서버 `9380`, 정수 1024~65535, 공개 포트와 달라야 함 |
| `api_key` | 최초 실행 시 생성, 최소 24자 ASCII 문자열 |
| `origins` | origin 문자열 배열. `https://mdproviewer.vercel.app`은 항상 허용 |
| `backend` | `cpu`만 허용 |

PC의 `origins`는 줄바꿈 문자열이고 모바일은 JSON 배열입니다. 설정 파일을 서로 복사하지 마세요.
모바일에서 키를 비워두면 설정 검증에 실패합니다.
`origins: []`인 기존 설정도 시작할 때 AI Jena 기본 출처가 추가됩니다.
현재 모바일 CPU 엔진은 4개 스레드를 사용하도록 코드에서 생성하며, 스레드 수는 일반 설정 필드가 아닙니다.

| Ubuntu 내부 경로 | 용도 |
| --- | --- |
| `/root/litertlm-mobile` | 설치된 서버 코드·웹 자산·가상환경 |
| `/root/.litertlm-mobile/settings.json` | 키·포트·CORS 설정 |
| `/root/.litertlm-mobile/connections.json` | 저장한 Wi-Fi·Tailscale·HTTPS 주소, 키는 포함하지 않음 |
| `/root/.litertlm-mobile/runtime.log` | 런타임 로그 |
| `/root/.litert-lm` | 기본 모델 저장소 |
| `/root/litertlm-model-import` | 로컬 파일 가져오기에 사용한 모델 사본 |

개발용 직접 실행은 `LITERT_MOBILE_DATA` 환경 변수 또는 `server.py --data-dir`로 데이터 경로를 바꿀 수 있습니다.
접속 주소를 저장해도 네트워크·VPN·터널은 자동 연결되지 않습니다.
