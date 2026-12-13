# Wi-Fi · Tailscale · HTTPS 연결

[문서 목록](README.md) · [API 입력값](04_API_CONNECTION.md)

## 주소 선택

| 상황 | 접속 주소 예시 | 조건 |
| --- | --- | --- |
| 서버 자신 | `http://127.0.0.1:9379` 또는 `:9381` | 서버 프로세스 실행 |
| 같은 Wi-Fi | `http://192.168.0.25:9381` | 실제 서버 IP, 외부 수신 허용 |
| 핫스팟 / USB 테더링 | 연결 후 할당된 사설 IP | 양쪽 기기 사이 통신 가능 |
| Tailscale | `http://100.x.x.x:9381` | 양쪽 VPN 연결과 접근 정책 허용 |
| Cloudflare | `https://발급된주소` | 별도 터널 프로세스 유지 |

IP는 예시입니다. API Base URL에는 `/v1`을 붙입니다.
`127.0.0.1`은 현재 접속 기기 자신을 뜻합니다.

## 데스크톱 LAN 공개

1. PC 앱에서 호스트를 `0.0.0.0`으로 설정하고 API 키를 저장한 뒤 서버를 재시작합니다.
2. `ipconfig` 등으로 PC의 실제 LAN IP를 확인합니다.
3. 방화벽에서 사용하는 네트워크에 대해 앱 또는 TCP 포트(기본 `9379`) 접근을 허용합니다.
4. 다른 기기의 클라이언트에 `http://PC의IP:9379/v1`과 키를 입력합니다.
5. 웹앱에서 직접 호출하면 웹앱 origin을 CORS에 추가합니다.

게스트 Wi-Fi와 AP 클라이언트 격리는 같은 공유기에 연결돼 있어도 기기 간 통신을 막을 수 있습니다.

## Android Wi-Fi / 테더링

기본 게이트웨이는 `0.0.0.0:9381`에서 수신합니다.
서버 폰에서 `start`를 실행한 뒤 브라우저의 **다른 기기 · AI Jena 연결** 화면을 엽니다.
자동 검색 주소를 사용하고 실패하면 Android Wi-Fi 설정에 표시되는 IP를 저장합니다.

```bash
bash mobile.sh wifi 192.168.0.25
bash mobile.sh links
```

핫스팟·USB 테더링도 실제 할당된 IP를 같은 입력란에 저장합니다.
연결 방식만으로 모든 기기에서 서버 폰에 도달하는 것은 아니므로 브라우저 접속을 확인합니다.

## Tailscale

서버 Android에는 Android용 Tailscale 앱을, 접속 PC·폰에도 해당 플랫폼 앱을 설치합니다.
같은 tailnet에 연결하고 서버 폰의 `100.x.x.x` 주소를 확인합니다.
Ubuntu 내부에 Tailscale 데몬을 추가 설치하는 절차는 필요하지 않습니다.

```bash
bash mobile.sh tailscale
bash mobile.sh links
```

웹 연결 화면에서 IP를 저장해도 됩니다. 조직 접근 정책이 `9381` 포트를 허용해야 합니다.
데스크톱 서버도 외부 수신과 방화벽을 허용한 상태에서 PC의 Tailscale IP를 사용할 수 있지만,
앱에 전용 Tailscale 설치·로그인 기능은 없습니다.
HTTP 주소는 HTTPS 웹앱의 브라우저 정책에 막힐 수 있습니다.

## Android 임시 Cloudflare 터널

서버 `start` 세션을 유지하고 두 번째 Termux 세션의 `mobile` 폴더에서 실행합니다.

```bash
bash mobile.sh tunnel
```

현재 게이트웨이 포트를 읽고 cloudflared를 실행해 발급 URL을 자동 저장합니다.
웹 화면에서 **주소 새로고침** 후 `https://....trycloudflare.com/v1`을 복사합니다.
API 키는 기존 모바일 접속 키와 같습니다. 임시 터널에서는 스트리밍을 끄고 `stream:false`로 사용합니다.
주소는 재실행 시 바뀔 수 있습니다. 터널 프로세스가 종료되면 해당 경로로 접속할 수 없습니다.

## Android 고정 Cloudflare 터널

사용자 Cloudflare 계정에서 터널·공개 호스트 이름을 만들고 서비스 URL을
`http://localhost:9381`로 지정합니다. 포트를 바꿨다면 실제 게이트웨이 포트를 사용합니다.
발급한 커넥터 토큰을 두 번째 Termux 세션에서 입력합니다.

```bash
read -rsp 'Tunnel token: ' TUNNEL_TOKEN; echo
export TUNNEL_TOKEN
bash mobile.sh tunnel-named
```

웹 연결 화면 또는 별도 Termux 세션에서 `bash mobile.sh https https://자신의도메인`으로 접속 안내 주소를 저장합니다.
임시 터널과 달리 고정 주소는 직접 등록합니다. 프로젝트가 계정·DNS를 자동 설정하지 않습니다.
모바일 명령은 PC용 터널 설치 도구가 아닙니다.

## 연결 확인 순서

서버 자신의 웹 화면·모델 조회 → 같은 Wi-Fi의 다른 기기 → Tailscale 또는 HTTPS → 외부 웹앱 순서로 확인합니다.
CORS·API 키·주소 저장은 실제 네트워크 개통을 대신하지 않습니다.
모바일 키는 웹 서버 제어 권한도 제공하므로 신뢰하는 사용자에게 전달합니다.
HTTP LAN 통신에는 TLS 암호화가 없습니다. 외부 접속에는 HTTPS 경로를 사용합니다.
