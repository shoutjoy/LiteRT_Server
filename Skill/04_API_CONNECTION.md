# OpenAI 호환 API · AI Jena 연결

[문서 목록](README.md) · [네트워크 연결](06_NETWORK.md)

## 클라이언트 입력값

AI Jena 등 클라이언트에서 **OpenAI 호환** 제공자를 선택하고 다음 값을 입력합니다.
UI의 제공자 이름은 클라이언트 버전에 따라 다를 수 있습니다.

| 항목 | PC 서버 | Android 서버 |
| --- | --- | --- |
| 같은 서버 기기의 Base URL | `http://127.0.0.1:9379/v1` | `http://127.0.0.1:9381/v1` |
| 다른 기기의 Base URL | `http://PC의실제IP:9379/v1` | `http://폰의실제IP:9381/v1` |
| API Key | 앱에서 저장한 키 | `bash mobile.sh key` 출력 |
| Model | 모델 목록에 나온 정확한 ID | 모델 목록에 나온 정확한 ID |

`0.0.0.0`은 서버의 수신 설정입니다. 접속 주소에는 실제 IP를 사용합니다.
서버를 실행한 뒤 모델 목록부터 확인하세요. 데스크톱 기본 모델 파일명과 모바일 기본 별칭은 다릅니다.
모바일 E2B 설치 명령은 `gemma4-e2b` 별칭을 사용하지만, 최종 선택은 목록 응답을 기준으로 합니다.

PC 키가 비어 있고 클라이언트가 입력을 요구하면 `local` 같은 임의 값을 사용할 수 있습니다.
키를 설정한 PC 서버와 모든 모바일 서버에는 정확한 키가 필요합니다.

## PowerShell 연결 예제

PowerShell에서 실행합니다. 실제 키는 프롬프트에 입력하고, URL과 모델은 자신의 환경에 맞게 바꿉니다.

```powershell
$apiBase = 'http://127.0.0.1:9379/v1'
$connectionKey = Read-Host '서버 API 키'
$apiHeaders = @{ Authorization = "Bearer $connectionKey" }
$modelList = Invoke-RestMethod -Uri "$apiBase/models" -Headers $apiHeaders
$modelList.data | Select-Object id
```

목록에서 확인한 모델 ID로 요청합니다.

```powershell
$selectedModel = Read-Host '목록에 표시된 모델 ID'
$chatBody = @{
    model = $selectedModel
    messages = @(@{ role = 'user'; content = '안녕하세요' })
    max_tokens = 64
    stream = $false
} | ConvertTo-Json -Depth 6
$chatResult = Invoke-RestMethod -Uri "$apiBase/chat/completions" `
    -Method Post -Headers $apiHeaders -ContentType 'application/json; charset=utf-8' `
    -Body ([System.Text.Encoding]::UTF8.GetBytes($chatBody))
$chatResult.choices[0].message.content
```

모바일에서는 `$apiBase`를 실제 스마트폰 주소의 `:9381/v1`로 바꿉니다.
키가 있는 서버에서 브라우저 주소창으로 `/v1/models`를 열면 인증 헤더가 없어 401이 발생할 수 있습니다.
데스크톱의 **API 모델 목록 열기** 버튼은 현재 실행 서버의 키를 사용해 내부 창에 표시합니다.

## 웹 클라이언트와 CORS

데스크톱 서버를 외부 웹앱에서 직접 호출하려면 해당 웹앱의 정확한 origin을 CORS 목록에 추가합니다.
AI Jena 웹앱 `https://mdproviewer.vercel.app`도 데스크톱에서는 추가가 필요합니다.
모바일에서는 이 출처를 기본으로 항상 허용합니다. 다른 웹앱은 모바일 `origins` 배열에 추가합니다.

HTTPS 웹앱에서 HTTP 서버 호출은 브라우저의 혼합 콘텐츠·로컬 네트워크 접근 정책에 막힐 수 있습니다.
이 경우 CORS 수정만으로 해결되지 않으며 [HTTPS 연결](06_NETWORK.md)을 사용합니다.

## 스트리밍과 토큰

일반 LAN 및 고정 터널은 SSE 전달을 지원합니다. 클라이언트에서 스트리밍을 켤 수 있습니다.
Cloudflare 임시 Quick Tunnel 경로는 프로젝트 사용 지침에 따라 `stream:false`로 사용합니다.
정확한 사용량은 런타임 응답의 `usage`가 있을 때만 표시합니다.
스트리밍 사용량을 요청하려면 `stream_options: {"include_usage": true}`를 추가합니다.
조각 수는 토큰 수와 다르며 원시 tokenizer ID는 표시하지 않습니다.

모바일 게이트웨이는 `/v1/models`, `/v1/chat/completions`, `/v1/embeddings`를 전달합니다.
임베딩은 등록 모델 자체가 지원해야 합니다. 모든 OpenAI API 기능을 구현한 것으로 가정하지 마세요.

## 프로젝트 내부 AI_JENA 폴더

`AI_JENA/host.py`에는 loopback 채팅 중계 코드가 있지만 현재 데스크톱 UI와 빌드에는 연결되어 있지 않습니다.
현재 폴더에는 HTML이 참조하는 `app.js`, `style.css`, `jena-base.css`도 없어 완성된 접속 경로로 안내하지 않습니다.
위 연결 절차는 외부 AI Jena의 OpenAI 호환 설정 또는 다른 API 클라이언트를 대상으로 합니다.
