# Android 서버 설치와 업데이트

[문서 목록](README.md) · [모바일 원문 가이드](../mobile/README.md)

## 준비

대상은 Android ARM64(`aarch64`) 스마트폰입니다.
Termux + Ubuntu(PRoot)에서 CPU로 추론하며 APK나 GPU/NPU 가속 구현은 포함하지 않습니다.
Termux 배포 경로는 기존 [모바일 가이드의 설치 안내](../mobile/README.md#1-스마트폰으로-내려받기)를 참고하세요.
모델 다운로드 공간 외에도 Ubuntu·Python 의존성과 로딩용 메모리가 필요합니다.
현재 Android 실기기에서 설치·추론 성공은 검증되지 않았습니다.

## PC에서 ZIP 만들기

프로젝트 루트에서 Python 3.10 이상으로 실행합니다. 별도 패키지 설치 없이 표준 라이브러리로 패키징합니다.

```powershell
python mobile/package.py
```

결과는 `mobile/dist/LiteRTLM-Mobile.zip`과 SHA256 파일입니다.
`mobile/build.bat` 또는 `sh mobile/build.sh`도 사용할 수 있습니다.
모델·접속 키·사용자 설정·로그는 ZIP에 포함되지 않습니다.

## 스마트폰 설치

ZIP을 스마트폰 Download 폴더에 복사하고 Termux에서 실행합니다.

```bash
termux-setup-storage
pkg update -y
pkg install -y unzip
mkdir -p ~/litertlm-phone
unzip ~/storage/downloads/LiteRTLM-Mobile.zip -d ~/litertlm-phone
cd ~/litertlm-phone/mobile
bash mobile.sh setup
bash mobile.sh doctor
```

`setup`은 Ubuntu를 준비하고 `/root/litertlm-mobile`에 앱과 가상환경을 설치합니다.
런타임은 `litert-lm==0.20.1`입니다. 이후 명령도 압축을 푼 `mobile` 폴더에서 실행합니다.
공유 저장소 `/sdcard`에서 가상환경을 직접 실행하지 않습니다.

## 모델·실행

```bash
bash mobile.sh model e2b
# 더 큰 모델이 필요하고 기기 여유가 있으면: bash mobile.sh model e4b
bash mobile.sh models
bash mobile.sh key
bash mobile.sh start
```

서버 폰 브라우저에서 `http://127.0.0.1:9381`을 열고 키로 로그인합니다.
모델을 선택하고 짧은 대화의 실제 답변을 확인합니다.
다운로드 접근 제한이 있으면 모델 이용 약관과 계정 권한을 확인합니다.
필요한 Hugging Face 인증은 `bash mobile.sh shell`로 들어간 Ubuntu 셸에서 설정하고 모델을 등록합니다.

이미 받은 파일은 Termux에서 다음처럼 가져옵니다.

```bash
bash mobile.sh import ~/storage/downloads/example.litertlm my-model
```

이름은 영문·숫자로 시작하며 영문·숫자·밑줄·하이픈만 사용합니다.
가져오기는 파일을 Ubuntu 내부에 복사하므로 추가 공간이 필요합니다.
같은 가져오기 파일명이 이미 있으면 다른 이름을 지정합니다.

## 자주 쓰는 명령

| 명령 | 역할 |
| --- | --- |
| `bash mobile.sh doctor` | 아키텍처·런타임 로딩·버전·모델 목록 검사 |
| `bash mobile.sh key` | 접속 키 표시 |
| `bash mobile.sh links` | 접속 주소 안내 |
| `bash mobile.sh wifi 실제IP` | Wi-Fi / 테더링 주소 저장 |
| `bash mobile.sh tailscale` | Tailscale 안내와 IP 입력 |
| `bash mobile.sh https https://자신의도메인` | 고정 HTTPS 접속 주소 저장 |
| `bash mobile.sh tunnel` | 두 번째 세션에서 임시 HTTPS 터널 실행 |
| `bash mobile.sh shell` | Ubuntu 셸·설정·로그 작업 |

모델 다운로드는 Termux 명령으로 수행합니다. 웹 다운로드·모델 삭제 전용 기능은 없습니다.

## 종료와 업데이트

웹 화면의 중지는 추론 서버만 멈춥니다. 웹 게이트웨이는 남아 다시 시작할 수 있습니다.
전체 종료는 `start`를 실행한 Termux 세션에서 Ctrl+C입니다. 터널 세션도 별도로 종료합니다.
재부팅 후에는 `bash mobile.sh start`를 다시 실행합니다. 자동 부팅 서비스는 포함하지 않습니다.

업데이트 전 전체 서버를 종료하고 설정·모델을 백업합니다.
새 ZIP을 별도 폴더에 풀고 새 `mobile` 폴더에서 `bash mobile.sh setup`을 실행합니다.
기존 가상환경·모델 레지스트리·설정은 유지하면서 앱 파일을 갱신합니다.
Android 배터리 최적화를 해제해도 OS 강제 종료·발열·메모리 부족은 별도 확인이 필요합니다.
