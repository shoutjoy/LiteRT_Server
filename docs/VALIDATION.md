# 검증 기록 (2026-12-14)

## API 모델 목록 및 키 설정 수정

- 모델 목록 버튼은 브라우저 대신 앱 내부에서 실행 서버의 주소·키로 조회합니다.
  서버 중지 상태에는 시작 안내를 표시합니다. 설정 편집만으로 실행 서버의 접속 정보가 바뀌지 않습니다.
- API 키 입력·생성·표시·복사·저장, gateway Bearer 인증을 추가했습니다.
  빈 키는 기존 인증 없는 동작을 유지하며, 키 변경은 재시작 후 적용됩니다.
- unittest 23개 통과: 키 검증, 미인증 GET/POST 거부, 올바른 키의 JSON/SSE 전달,
  실행 서버의 키로 모델 조회, 중지 후 조회 안내 및 기존 회귀 검사.
- 실제 LiteRT-LM 0.20.1로 인증 모델 조회, 누락·오류 키의 401,
  허용/미허용 CORS origin, Authorization preflight, 종료 검사를 통과했습니다.
  이번 검사는 모델 로딩·추론을 수행하지 않았습니다.
- Tk UI 검사: 키 마스킹·저장·복사, 동적 API 주소, 중지 시 안내,
  모델 목록 대화상자 및 기존 화면 동작 통과. 이번 실행은 트레이 검사를 생략했습니다.
- 키는 로컬 settings.json에 평문으로 저장하며, 명령줄·요청 인증 헤더를 로그에 기록하지 않습니다.

## 확인한 동작

- Windows x64 / Python 3.10.11에서 PyInstaller로 GUI EXE와 배치 실행 EXE 빌드.
- 빌드된 런처 EXE → start.bat → GUI EXE 실행, 창 닫기 시 트레이 유지 확인.
- 자동 검사 10개 통과: CORS 입력 검증, backend 설정 및 다중 origin 명령 생성,
  실제 테스트 프로세스의 준비·중복 시작 방지·중지·재시작, 포트 점유 거부,
  설치 실패 시 다음 명령 중단, 작업 취소, 3개 플랫폼 소스 동기화.
- API 관찰 계층의 JSON/SSE 전달, 입력·출력·usage 로그 저장,
  분할 UTF-8 스트림, 기록 옵션 해제, 인증 헤더 기록 제외를 테스트 서버로 확인.
- 메인 화면의 공식 링크 6개 버튼에서 정확한 URL을 브라우저 열기 함수에 전달하는지 확인.
- 실제 Windows 데스크톱에서 Tk 창, 내장 가이드, 설정 저장, 시스템 트레이 숨김·복원 확인.
- 격리 환경에 실제 litert-lm 0.20.1 설치 후 --version 및 serve --help 확인.
- 실제 LiteRT-LM 서버: /v1/models 응답, 두 CORS origin 허용,
  미등록 origin의 허용 헤더 부재, OPTIONS preflight, 서버 중지 확인.
  이 검사는 모델 가중치를 다운로드하지 않고 수행했습니다.

검사 결과 JSON과 화면: artifacts/ 폴더.
재검사: tools/smoke_ui.py, tools/check_runtime.py, tools/check_packaged.py.
데스크톱/트레이 검사는 일반 Windows 데스크톱 세션에서 실행해야 합니다.

## 아직 확인하지 않은 항목

- Gemma E2B/E4B 대용량 다운로드 완료, GPU 모델 로딩 및 실제 추론.
- 새 PC에서 공식 uv 설치 스크립트부터 시작하는 전체 설치 과정.
- macOS/Arch Linux 네이티브 실행 및 시스템 트레이, GPU 호환성.
- GitHub Actions 원격 실행. 현재 프로젝트에는 workflow 정의를 제공했습니다.

dist/mac과 dist/linux에는 타 OS에서 네이티브 빌드할 수 있는 소스 ZIP을 제공합니다.
현재 Windows 호스트에서는 macOS .app 또는 Linux 바이너리를 생성하지 않았습니다.
GitHub Actions 또는 각 OS에서 build.sh를 실행해야 네이티브 결과가 생성됩니다.

## 공식 확인 근거

- https://developers.google.com/edge/litert-lm/cli/installation
- https://developers.google.com/edge/litert-lm/cli/openai_server
- https://developers.google.com/edge/litert-lm/cli/configuration
- https://pypi.org/project/litert-lm/0.20.1/
- 공식 PyPI wheel의 litert_lm_cli/commands/serve/module.py에서
  --cors-origin multiple=True, --config, host/port 옵션을 확인했습니다.
