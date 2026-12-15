# Mobile 검증 기록

검사일: 2026-12-14 (한국 시간). 개발 호스트: Windows.

2026-12-16 추가: 모바일 진단 명령·웹 모델 다운로드를 포함한 HTTP 테스트 15개 통과.
사용자가 제공한 Android 화면에서 런타임 import와 E2B 모델 다운로드·등록 성공을 확인했습니다.
같은 폰의 브라우저 HTTP 접속은 실패 보고가 있어 원인을 확인 중이며, 서버가 실제 응답하는지는 추가 확인이 필요합니다.

| 항목 | 결과 | 범위 |
| --- | --- | --- |
| 전체 Python 테스트 | 44개 통과 | 현재 작업 폴더의 데스크톱·메트릭·모바일·게이트웨이·단일 설치 파일 검사 |
| 모바일 HTTP 검증 | 15개 통과 | 실제 소켓 + 가짜 추론 백엔드. 기존 검사 및 웹 다운로드 인증·고정 모델 명령·중복 차단·설치 확인·토큰 비노출·실패·프로세스 취소 |
| 실제 LiteRT-LM 0.20.1 서버 | 7개 검사 통과 | 준비 확인, 인증된 모델 목록, 웹 상태, 웹 중지·시작, 새 PID, 종료 정리 |
| JavaScript | `node --check` 통과 | 문법 검사 |
| Bash | `bash -n` 통과 | Termux 런처 및 Ubuntu 설치 스크립트 문법 |
| Chrome 웹앱 | 로그인·접속 주소 검색·Tailscale/HTTPS 주소 저장 확인 | PC 화면 및 390×844 모바일 폭. 실제 폰이 아닌 브라우저 크기 변경 검사, 콘솔 JS 오류 없음 |
| Android ARM64 / PRoot | 일부 사용자 증거 확인 | 2026-12-16 화면에 런타임 설치·import 성공. HTTP 접속·신호 전달·화면 꺼짐 지속 실행은 미확인 |
| 실제 모델 생성 | 미검증 | 모델 가중치를 내려받거나 실제 추론하지 않음 |
| 다른 기기 LAN / Cloudflare | 미검증 | 실제 폰 Wi-Fi 및 외부 터널 연결 필요 |
| GitHub Actions | 워크플로 추가, 미실행 | GitHub 저장소는 shoutjoy/LiteRT_Server. 워크플로의 클라우드 실행 결과는 별도 확인 필요 |
| 모바일 독립 빌드 | 통과 | `mobile/build.bat` 실행, ZIP 임시 추출 후 상위 프로젝트 없이 재빌드, 파일 내용 일치·ZIP 무결성·SHA256 확인 |
| 단일 설치 파일 | 3개 검사 통과 | 실제 내장 Python 추출기로 전체 파일 추출·손상 거부·경로 탈출 거부 |
| 설치 진행 순서 | 4개 검사 통과 | 가짜 Termux 명령으로 setup→model→doctor→key→start, 생략 옵션, 실패 중단 검사. 실제 패키지를 설치하는 검사는 아님 |
| 설치 시작 페이지 | Chrome에서 확인 | E4B 선택 시 명령 변경 및 설치 명령 복사 성공. Android 앱 열기·공유 메뉴는 실기기 미검증 |
| 웹 모델 다운로드 UI | Chrome에서 확인 | 모의 다운로드로 E2B·E4B 각각 버튼 실행→완료→두 모델의 채팅 목록 갱신 확인. 실제 가중치 다운로드 검사는 아님 |

실제 런타임 검사 결과: 프로젝트 `artifacts/mobile-runtime-check.json`.

재검사 명령 (프로젝트 루트):

```bash
python -m unittest discover -s tests -v
node --check mobile/web/app.js
bash -n mobile/mobile.sh mobile/scripts/install-runtime.sh
python tools/check_mobile_runtime.py --cli /path/to/litert-lm
python mobile/package.py
```

독립 배포 빌드는 `mobile/build.bat` 또는 `mobile/build.sh`에서 실행하며 결과물은
`mobile/dist/LiteRTLM-Mobile.zip`입니다. ZIP에는 자체 빌드 도구를 포함합니다.
분리 빌드 검사는 ZIP을 임시 폴더에 풀고 상위 프로젝트 없이 `mobile/package.py`를 다시 실행해 확인합니다.

스마트폰 인수 검사:

1. 새 Termux에서 ZIP 설치와 `setup`, `doctor` 성공을 확인합니다.
2. E2B 등 모델을 등록하고 localhost에서 실제 답변을 생성합니다.
3. 다른 기기의 Wi-Fi 브라우저에서 키 인증 후 실제 답변을 생성합니다.
4. 외부 웹앱의 허용 origin·Base URL·키·모델 ID를 설정해 호출합니다.
5. Cloudflare 주소에서 `stream:false`로 실제 답변을 받습니다.
6. 웹 중지·재시작, Ctrl+C 전체 종료, 화면 꺼짐 후 재접속을 확인합니다.

실제 Android 추론 성공과 브라우저·모의 HTTP 검증을 구분해야 합니다.

MDpro 허용은 신규·기존 설정 및 인증 실패·모델 오류 응답에서 검사했습니다.
`https://mdproviewer.vercel.app`의 모든 CORS 프리플라이트와 Bearer 인증 호출을 허용합니다.
Tailscale IP·HTTPS 주소 저장은 외부 연결 성공 검사가 아닙니다.
임시 터널의 로그 URL 추출은 검사했으며, 실제 cloudflared 실행·외부 접속은 아직 검사하지 않았습니다.
`Install-Mobile.sh`는 앱을 내장한 생성 파일입니다. Termux 공유 메뉴→파일 저장→사용자 명령 실행 흐름의 Android 실기기 검증은 남아 있습니다.
