# 빠른 시작

[문서 목록](README.md)

## 구성 선택

| 구성 | 서버 실행 위치 | 관리 화면 | 기본 API 주소 |
| --- | --- | --- | --- |
| 데스크톱 | Windows / macOS / Linux PC | Tkinter 앱 | `http://127.0.0.1:9379/v1` |
| 모바일 | Android ARM64 + Termux + Ubuntu | 스마트폰·PC 브라우저 | 서버 폰에서 `http://127.0.0.1:9381/v1` |

다른 기기에서는 `127.0.0.1` 대신 서버 기기의 실제 IP 또는 HTTPS 주소를 사용합니다.
iPhone은 브라우저 접속 기기로 사용할 수 있습니다. 제공 설치 스크립트의 스마트폰 서버 대상은 Android입니다.

## PC에서 시작

1. Windows 배포본의 `dist/windows/LiteRTLM-Launcher.exe` 또는 `start.bat`을 실행합니다.
2. **설치 & 모델**에서 **uv + LiteRT-LM 설치 / 복구**를 실행합니다.
3. E2B 또는 E4B 모델을 다운로드·등록합니다. 처음에는 작은 E2B로 시작합니다.
4. **서버 & 연결**에서 호스트·포트·Backend·API 키를 설정합니다. GPU 오류가 나면 CPU로 바꿉니다.
5. 서버를 시작하고 **실행 중** 표시를 확인한 뒤 **API 모델 목록 열기**로 모델 ID를 확인합니다.
6. 클라이언트에 Base URL `http://127.0.0.1:9379/v1`, 동일 API 키, 조회된 모델 ID를 입력합니다.

소스 실행이나 다른 OS는 [데스크톱 설치](02_DESKTOP_INSTALL.md)를 참고하세요.
첫 모델 로딩에는 시간이 걸릴 수 있습니다. 모델 목록 조회 성공만으로 실제 추론이 확인되지는 않습니다.

## Android에서 시작

먼저 [Android 설치](05_ANDROID_INSTALL.md)에 따라 Termux와 ZIP 압축 해제를 완료합니다.
압축을 푼 `mobile` 폴더에서 실행합니다.

```bash
bash mobile.sh setup
bash mobile.sh doctor
bash mobile.sh model e2b
bash mobile.sh key
bash mobile.sh start
```

서버 폰에서 `http://127.0.0.1:9381`을 열고 접속 키로 로그인합니다.
모델을 선택해 짧은 질문에 실제 답변이 오는지 확인합니다.
다른 기기는 [네트워크 연결](06_NETWORK.md)에 따라 주소를 선택합니다.
Android 실기기 설치·추론·외부 연결은 기존 기록에서 미검증 상태입니다.

## 첫 연결 확인

1. 서버의 모델 목록을 조회합니다.
2. 목록의 정확한 모델 ID로 짧은 비스트리밍 채팅을 보냅니다.
3. 다른 기기 연결이 필요하면 같은 Wi-Fi에서 먼저 확인합니다.
4. 외부 웹앱에는 필요한 CORS origin을 설정하고, HTTPS 연결이 필요하면 터널을 사용합니다.

요청 예제와 AI Jena 입력값은 [API 연결](04_API_CONNECTION.md)에 있습니다.
