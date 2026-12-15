# LiteRT-LM Mobile — 스마트폰을 AI 서버로

Android ARM64 스마트폰에 Termux + Ubuntu(PRoot)를 설치하고, 스마트폰 CPU에서
LiteRT-LM을 실행합니다. PC와 다른 스마트폰은 브라우저 또는 OpenAI 호환 웹앱으로 접속합니다.
PC용 Tkinter·EXE 구성과 독립적인 폴더입니다. APK가 아니라 **Termux 서버 + 반응형 웹앱**입니다.
iPhone은 접속용으로 사용할 수 있으며, 이 설치 스크립트의 서버 대상은 Android입니다.

## GitHub ZIP을 받은 뒤 설치 시작

1. [GitHub 소스 ZIP](https://github.com/shoutjoy/LiteRT_Server/archive/refs/heads/main.zip)을 내려받아 압축을 풉니다.
2. `LiteRT_Server-main/mobile/INSTALL.html`을 브라우저로 엽니다. 설치 순서와 명령 복사 버튼이 있습니다.
3. Termux를 설치하고 한 번 실행해 초기 준비를 마칩니다.
4. 파일 관리자에서 `mobile/Install-Mobile.sh`를 **공유 → Termux**로 보내고,
   파일 이름을 유지한 채 **OPEN DIRECTORY / 디렉터리 열기**를 선택합니다.
5. 설치 페이지의 **설치 명령 복사**를 눌러 Termux에 한 번 붙여넣고 Enter를 누릅니다.

```bash
bash "$HOME/downloads/Install-Mobile.sh" --model e2b
```

단일 설치 파일은 모바일 앱 전체를 포함합니다. GitHub에서 파일을 추가로 받거나 GitHub 토큰을 폰에 넣지 않아도 됩니다.
폰 안의 `~/litertlm-phone/mobile`로 앱을 준비한 뒤 Ubuntu·런타임 설치 → 모델 다운로드 → 접속 키 표시 → 서버 시작까지 진행합니다.
Termux·Ubuntu 패키지 및 모델을 내려받는 인터넷 연결은 필요합니다.
E4B는 `--model e4b`, 모델을 나중에 설치하려면 `--model skip`, 설치만 하려면 `--no-start`를 사용합니다.
기존 서버가 실행 중이라면 Ctrl+C로 종료한 뒤 업데이트하세요.

ZIP 열기만으로 Termux 명령을 자동 실행할 수는 없습니다. 파일 공유는 설치 파일을 저장하고 터미널을 여는 동작이며,
실제 설치 시작은 위 명령의 사용자 실행이 필요합니다. 기기마다 메뉴 이름·HTML 열기 방식이 다를 수 있습니다.
`INSTALL.html`을 열 수 없더라도 위 파일 공유와 한 줄 명령으로 설치할 수 있습니다.
다음부터는 아래 명령으로 서버만 다시 실행합니다.

```bash
bash "$HOME/litertlm-phone/mobile/mobile.sh" start
```

전체 소스 폴더를 이미 Termux 홈으로 옮겼다면 해당 `mobile` 폴더에서 `bash install.sh`도 가능합니다.

## 빠른 연결 — AI Jena · Wi-Fi · Tailscale

`https://mdproviewer.vercel.app`은 **항상 허용되는 기본 출처**입니다.
신규 설치와 기존 `origins: []` 설정 모두 자동 적용됩니다. 다른 출처를 추가해도 이 주소는 계속 허용됩니다.
인증·모델 오류 응답에도 CORS 헤더를 보내며, 접속 키 인증은 계속 필요합니다.

1. 서버 폰에서 `bash mobile.sh start`로 실행하고 `http://127.0.0.1:9381`에 접속합니다.
2. 로그인 후 **다른 기기 · AI Jena 연결** 화면에서 접속 방식을 선택합니다.
3. **Base URL 복사**와 **접속 키 복사**를 사용해 AI Jena의 OpenAI 호환 설정에 넣고 등록된 모델을 선택합니다.

| 접속 방식 | 할 일 |
| --- | --- |
| 같은 스마트폰 | localhost 주소 사용 |
| 같은 Wi-Fi | 자동 검색된 Wi-Fi 주소 사용. 검색이 막히면 폰 설정의 IP를 입력·저장 |
| 핫스팟 / USB 테더링 | 두 기기를 연결한 뒤 해당 사설 IP를 Wi-Fi 입력란에 저장 |
| Tailscale | 양쪽 기기에 Tailscale 앱 설치 → 같은 계정/네트워크 연결 → 서버 폰의 `100.x.x.x`를 웹 화면에 저장 |
| 외부 HTTPS | 별도 Termux 세션에서 `bash mobile.sh tunnel` → 웹 화면에서 **주소 새로고침** → HTTPS Base URL 복사 |

Tailscale은 **Android용 앱을 서버 폰에 설치**합니다. Ubuntu 안에 데몬을 설치하거나 공유기를 설정할 필요가 없습니다.
접속하는 PC·다른 폰에도 Tailscale이 연결되어 있어야 하며, 조직의 접근 정책은 접속 포트를 허용해야 합니다.
웹 화면 대신 아래 명령으로도 주소를 등록할 수 있습니다.

```bash
bash mobile.sh tailscale          # 안내 후 서버 폰의 IP 붙여넣기
bash mobile.sh wifi 192.168.0.25   # 예시 IP. 실제 IP로 변경
bash mobile.sh links              # 접속 주소와 AI Jena Base URL 확인
```

**서버의 CORS 허용과 네트워크 연결 가능 여부는 다릅니다.** 서버는 AI Jena를 항상 허용하지만
브라우저가 HTTPS→HTTP 연결을 차단하거나 Tailscale이 끊긴 경우에는 요청이 서버에 도달하지 않습니다.
AI Jena에서 HTTP 주소가 차단되면 자동 등록된 HTTPS 주소를 사용하세요.
임시 Cloudflare 터널에서는 AI Jena의 스트리밍을 끕니다. 고정 터널은 웹 입력란 또는
`bash mobile.sh https https://자신의도메인`으로 주소를 저장합니다.
저장한 주소는 연결 안내이며 터널 실행·Tailscale 로그인·외부 연결 성공을 대신하지 않습니다.

## 지원 기능

연결에 실패하면 서버를 실행한 Termux 세션은 유지하고, 별도 세션에서 설치 폴더로 이동해
`bash mobile.sh check`를 실행합니다. 실제 HTTP OPTIONS·인증된 모델 목록·추론 서버 상태를 검사하며 접속 키는 출력하지 않습니다.
`cors_ok`는 서버의 MDpro 허용, `gateway_ok`는 인증과 API 응답, `runtime_ready`는 추론 서버 준비 상태입니다.
모두 정상인데 MDpro에서만 실패하면 MDpro 사이트의 로컬 네트워크 접근 권한, 저장된 키, 연결 오류 상세를 확인하세요.
`http://127.0.0.1:9381`에 직접 들어가 로그인하는 방법으로 브라우저·서버 연결도 먼저 확인할 수 있습니다.
직접 페이지 열기도 실패한다면 CORS 검사 이전에 서버 접속부터 확인해야 합니다.
서버 실행 세션을 유지한 채 새 Termux 세션에서 다음을 실행하세요. 접속 키는 필요 없습니다.

```bash
curl --noproxy '*' -i --max-time 5 http://127.0.0.1:9381/
```

`200 OK`이면 폰 안에서 게이트웨이는 응답합니다. 연결 거부/시간 초과이면 서버 종료·주소·포트·폰의 실행 상태부터 확인합니다.
Termux에서는 응답하지만 브라우저에서만 실패한다면 정확한 `http://` 주소와 브라우저의 오류 상세를 확인합니다.
MDpro에서만 실패할 때에는 사이트의 로컬/루프백 네트워크 접근 허용과 저장된 접속 키를 확인하세요.

| 기능 | 사용 방법 |
| --- | --- |
| Gemma 4 E2B / E4B 다운로드·등록 | 웹 콘솔의 **모델 다운로드** 버튼 또는 Termux 명령 |
| 내려받은 `.litertlm` 모델 등록 | Termux: `bash mobile.sh import 파일경로 모델이름` |
| 등록 모델 조회 | 웹 모델 선택 목록 또는 `bash mobile.sh models` |
| 서버 상태·시작·중지 | 웹 콘솔. 전체 프로세스 시작은 `bash mobile.sh start`, 전체 종료는 Ctrl+C |
| 모델 선택·대화·토큰 사용량 | 웹 콘솔. 사용량은 런타임 응답에 있을 때 표시 |
| 다른 기기·외부 앱 접속 | Wi-Fi 자동 검색, 핫스팟·Tailscale·HTTPS 주소 저장·복사, OpenAI 호환 API |
| 외부 네트워크 접속 | Tailscale 앱 연결 안내, Cloudflare 임시 터널 실행·주소 자동 등록 및 고정 터널 |
| 설치 점검·로그·설정 | `doctor`, `shell` 명령 및 Ubuntu 내부 파일 |

웹 다운로드: `http://127.0.0.1:9381`에 접속 키로 로그인 → **모델 다운로드**에서 E2B 또는 E4B를 누릅니다.
한 번에 한 모델을 받으며 웹 화면에서 설치 상태·남은 저장 공간·로그·실패 사유를 확인하고 취소할 수 있습니다.
이미 등록된 모델은 다시 받지 않습니다. 완료 후 채팅 모델 목록이 갱신됩니다.
접근 제한으로 실패하면 Hugging Face에서 모델 접근 승인을 받은 계정의 토큰을 선택 입력할 수 있습니다.
토큰은 다운로드 프로세스에만 전달하고 설정 파일이나 명령줄에 저장하지 않습니다.
진행률 숫자가 런타임에서 제공되지 않으면 정확한 백분율 대신 진행 중 표시와 로그를 보여 줍니다.
브라우저를 닫아도 다운로드는 서버에서 계속 진행되지만, Termux 서버 전체를 종료하면 취소됩니다.
모델 삭제·자동 부팅·GPU/NPU 가속은 전용 기능으로 제공하지 않습니다.
Android에서 실제 모델 다운로드·추론 성공은 실기기 확인이 필요합니다.

## 독립 빌드와 배포

`mobile` 폴더만 복사해도 빌드·설치·실행할 수 있습니다. 상위 PC 앱 소스·Tkinter·빌드 도구를 참조하지 않습니다.
빌드는 Python 3.10 이상 표준 라이브러리만 사용하며 LiteRT-LM이나 모델을 PC에 설치하지 않습니다.

```bat
cd C:\CusorApps\10_AI_server\LiterrtLM_server\mobile
build.bat
```

Linux/macOS에서는 이 폴더에서 `sh build.sh`, 모든 OS에서는 `python package.py`를 실행할 수 있습니다.
현재 작업 디렉터리와 관계없이 결과물은 이 폴더의 `dist`에 생성됩니다.

```text
mobile/
  build.bat / build.sh / package.py
  mobile.sh / server.py / requirements.txt
  scripts/ / web/
  dist/
    LiteRTLM-Mobile.zip
    LiteRTLM-Mobile.zip.sha256
    Install-Mobile.sh
    Install-Mobile.sh.sha256
```

배포 ZIP에도 빌드 스크립트를 포함하여 압축을 푼 `mobile` 폴더에서 다시 빌드할 수 있습니다.
모델·접속 키·사용자 설정·로그·이전 dist 파일은 ZIP에 포함하지 않습니다.
이 빌드는 APK 컴파일이 아니라 Termux용 독립 설치 패키지 생성입니다.

## 1. 스마트폰으로 내려받기

권장: 공식 [Termux 설치 안내](https://github.com/termux/termux-app#installation)에 따라 Termux를 설치합니다.
처음에는 E2B 등 작은 모델로 시작하세요. 모델 크기 이상의 저장 공간과 로딩·추론용 메모리가 필요합니다.
설치 중 Ubuntu·Python 패키지 다운로드 공간도 추가로 필요합니다.

**ZIP 방법:** `mobile/dist/LiteRTLM-Mobile.zip`을 스마트폰 Download 폴더에 복사합니다.
Termux에서 아래 명령을 실행합니다. APK 설치나 루팅은 필요하지 않습니다.

```bash
termux-setup-storage
pkg update -y
pkg install -y unzip
mkdir -p ~/litertlm-phone
unzip ~/storage/downloads/LiteRTLM-Mobile.zip -d ~/litertlm-phone
cd ~/litertlm-phone/mobile
bash mobile.sh setup
```

**GitHub 소스 실행 방법:** 위의 ZIP 설치 흐름 대신 직접 clone할 수도 있습니다.

```bash
pkg install -y git
git clone https://github.com/shoutjoy/LiteRT_Server.git ~/litertlm-studio
cd ~/litertlm-studio/mobile
bash mobile.sh setup
```

GitHub의 **Code → Download ZIP**도 가능합니다. 압축을 Termux 홈에 풀고 해당 프로젝트의 `mobile` 폴더에서 시작하세요.
공유 저장소(`/sdcard`)에서 Python 가상환경을 실행하지 않습니다. 설치 파일은 Ubuntu의 `/root/litertlm-mobile`에 복사됩니다.

## 2. 모델 설치 → 서버 시작

```bash
bash mobile.sh doctor
bash mobile.sh model e2b
bash mobile.sh key
bash mobile.sh start
```

다운로드가 접근 제한으로 실패하면 모델 이용 약관을 확인하고 접근 승인을 받은 Hugging Face 계정을 사용하세요.
`bash mobile.sh shell`에서 `export HF_TOKEN=...` 후 `litert-lm import`를 실행할 수 있습니다.
토큰을 소스나 ZIP에 넣지 마세요.

이미 내려받은 모델도 등록할 수 있습니다.

```bash
bash mobile.sh import ~/storage/downloads/example.litertlm my-model
```

스마트폰 브라우저: **http://127.0.0.1:9381**

키를 입력하면 서버 상태·시작/중지·모델 목록·채팅을 사용할 수 있습니다.
웹 화면의 중지는 추론 서버를 중지합니다. 게이트웨이는 계속 실행되어 다시 시작할 수 있습니다.
전체 종료는 서버를 실행한 Termux 세션에서 **Ctrl+C**입니다. 모델 등록은 Termux에서 수행합니다.
재부팅 후에는 `bash mobile.sh start`로 다시 실행합니다. 자동 부팅 서비스는 포함하지 않았습니다.

## 3. PC와 다른 스마트폰에서 사용

서버 스마트폰의 **설정 → Wi-Fi → 현재 네트워크 → IP 주소**를 확인합니다.
같은 Wi-Fi의 PC 또는 다른 스마트폰에서 `http://스마트폰IP:9381`을 열고 접속 키를 입력합니다.
예: `http://192.168.0.25:9381`. 이 IP는 예시이며 실제 주소로 바꾸세요.

외부 웹앱·앱의 OpenAI 호환 제공자 설정:

| 항목 | 값 |
| --- | --- |
| Base URL | `http://스마트폰IP:9381/v1` |
| API Key | `bash mobile.sh key`의 접속 키 |
| Model | 웹 화면 또는 `bash mobile.sh models`에 표시된 모델 ID |

```bash
curl http://192.168.0.25:9381/v1/models \
  -H "Authorization: Bearer YOUR_CONNECTION_KEY"
curl http://192.168.0.25:9381/v1/chat/completions \
  -H "Authorization: Bearer YOUR_CONNECTION_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"gemma4-e2b","messages":[{"role":"user","content":"안녕"}],"stream":false}'
```

게이트웨이 경로: `/v1/models`, `/v1/chat/completions`, `/v1/embeddings`.
임베딩은 등록 모델 자체가 지원해야 합니다. 로컬 또는 고정 터널에서 스트리밍 API도 전달합니다.
HTTPS로 열린 외부 웹앱은 브라우저의 HTTP 혼합 콘텐츠·로컬 네트워크 접근 제한을 받을 수 있습니다.
이 경우 아래 Cloudflare HTTPS 주소를 사용하세요.

**AI Jena는 별도 CORS 설정이 필요 없습니다.** 다른 출처의 웹앱에서 직접 호출하려면 `bash mobile.sh shell`에서
`/root/.litertlm-mobile/settings.json`의 `origins`를 수정하고 전체 서버를 재시작합니다.
예: `"origins": ["https://my-web-app.example.com"]`. 경로 없이 정확한 origin을 입력하세요.
이 목록에서 AI Jena를 빼더라도 서버가 시작될 때 자동으로 다시 추가하고, 모든 API 응답에서 항상 허용합니다.
같은 주소의 내장 웹앱은 이 설정이 필요 없습니다. 와일드카드는 허용하지 않습니다.

## 4. Cloudflare: 다른 네트워크에서도 접속

서버 실행 세션을 유지한 상태에서 **두 번째 Termux 세션**을 열고 같은 `mobile` 폴더로 이동합니다.

```bash
bash mobile.sh tunnel
```

출력된 `https://....trycloudflare.com` 주소로 PC·다른 스마트폰에서 접속합니다.
현재 설정된 게이트웨이 포트를 사용하며, 발급 주소를 자동 저장합니다. 웹 콘솔의 **주소 새로고침**으로 확인합니다.
Base URL은 `https://....trycloudflare.com/v1`, API Key는 같은 접속 키입니다.
**Quick Tunnel은 SSE를 지원하지 않으므로 `stream:false`를 사용합니다.** 내장 채팅은 기본적으로 이 방식입니다.
임시 주소는 재실행할 때 바뀌고 서비스 보장이 없습니다.

고정 주소는 Cloudflare 대시보드에서 다음과 같이 설정합니다.

1. Cloudflare Tunnel을 생성하고 cloudflared 커넥터 토큰을 발급합니다.
2. 공개 호스트 이름을 지정하고 서비스 URL을 `http://localhost:9381`로 지정합니다.
3. 두 번째 Termux 세션에서 토큰을 환경 변수로 입력하고 실행합니다.

```bash
read -rsp 'Tunnel token: ' TUNNEL_TOKEN; echo
export TUNNEL_TOKEN
bash mobile.sh tunnel-named
```

이 프로젝트는 사용자의 Cloudflare 계정·도메인·DNS를 변경하거나 터널을 자동 게시하지 않습니다.
인증 키가 서버 시작·중지도 허용하므로 신뢰하는 사용자에게만 전달하세요.
Wi-Fi HTTP 통신에는 TLS 암호화가 없습니다. 외부 접속은 HTTPS 터널을 사용하세요.

## 5. 유지 관리

- Termux 배터리 최적화를 해제하고 Android가 백그라운드 프로세스를 종료하지 않도록 설정하세요.
  시작 시 wake-lock을 요청하고 종료 시 해제합니다. Android의 강제 종료까지 방지하지는 못합니다.
- 발열·배터리·메모리 부족으로 속도가 느려지거나 종료될 수 있습니다. 작은 모델과 짧은 대화로 시작하세요.
- 실행 파일·모델은 스마트폰에 있습니다. 추론에는 PC가 필요하지 않습니다. 다운로드와 터널에는 네트워크가 필요합니다.
- `bash mobile.sh shell`의 `/root/.litertlm-mobile/settings.json`: 접속 키·허용 출처·포트.
  `runtime.log`: 순환 로그. 원격 웹으로 로그를 공개하지 않습니다. 런타임 자체의 출력에는 모델 관련 정보가 포함될 수 있습니다.
- 기본 포트는 게이트웨이 `9381`, 비공개 추론 서버 `127.0.0.1:9380`입니다.
  게이트웨이 포트를 바꿨다면 임시 터널은 자동 적용합니다. 고정 Cloudflare 터널의 서비스 URL은 직접 바꾸세요.
- `/root/.litertlm-mobile/connections.json`: 웹에서 저장한 Wi-Fi·Tailscale·HTTPS 주소. 접속 키를 포함하지 않습니다.
- 모델·설정은 Ubuntu 홈에 남습니다. 앱 업데이트는 새 ZIP/소스를 받은 뒤 전체 서버를 종료하고
  `bash mobile.sh setup`을 다시 실행합니다. 실행 중인 파일을 덮어쓰지 마세요.
- GPU/NPU는 이 PRoot 경로에 포함하지 않았습니다. Android 네이티브 가속은 별도 APK 구현이 필요합니다.

## 검증 범위와 근거

공식 0.20.1 PyPI 배포에 Linux aarch64 wheel이 있어 Ubuntu ARM64 경로를 선택했습니다.
Android wheel도 존재하지만 Termux Python·의존성 호환성을 여기서 실기기로 확인하지 못했습니다.
PRoot는 Android 위에서 Linux 사용자 공간을 실행하는 경로이며, 특정 스마트폰에서의 추론 성공을 보장하는 근거는 아닙니다.

PC에서 실제 HTTP 요청으로 인증·CORS·응답 및 SSE 전달·실패 처리를 검사합니다.
실제 Android 설치, PRoot의 네이티브 라이브러리 로딩, 모델 다운로드·실제 추론, Wi-Fi·Cloudflare 외부 접속은
해당 스마트폰에서 추가 확인해야 합니다. PC 테스트용 가짜 응답은 AI 추론 검증이 아닙니다.

근거: [LiteRT-LM 설치](https://developers.google.com/edge/litert-lm/cli/installation),
[서버 API](https://developers.google.com/edge/litert-lm/cli/openai_server),
[런타임 배포 파일](https://pypi.org/pypi/litert-lm-api/0.20.1/json),
[Termux PRoot](https://github.com/termux/proot-distro),
[Cloudflare Quick Tunnel 제한](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/).
