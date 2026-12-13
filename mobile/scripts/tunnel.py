"""Run native Termux cloudflared and register its HTTPS URL with the guest app."""
import argparse
import re
import shutil
import subprocess


def find_tunnel_url(line):
    match = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com\b", line, re.I)
    return match.group(0).lower() if match else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", type=int)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        raise SystemExit("Invalid gateway port")
    executable = shutil.which("cloudflared")
    if not executable:
        raise SystemExit("pkg install cloudflared")
    # Start after the authenticated gateway is running; no public exposure at setup.
    proc = subprocess.Popen([executable, "tunnel", "--url", f"http://127.0.0.1:{args.port}"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    registered = None
    try:
        with proc.stdout:
            for line in proc.stdout:
                print(line, end="", flush=True)
                url = find_tunnel_url(line)
                if url and url != registered:
                    command = ["proot-distro", "login", "ubuntu", "--shared-tmp", "--",
                               "/root/litertlm-mobile/.venv/bin/python", "/root/litertlm-mobile/server.py",
                               "--set-address", "public", url]
                    try:
                        result = subprocess.run(command, capture_output=True, text=True, timeout=15)
                        if result.returncode:
                            print("자동 주소 등록 실패. 웹 화면의 HTTPS 주소 입력란에 다음 주소를 저장하세요:", url, flush=True)
                        else:
                            registered = url
                            print(f"\nAI Jena Base URL: {url}/v1\n웹 콘솔에서 '주소 새로고침'을 누르세요. 임시 터널은 스트리밍을 끄고 사용하세요.\n", flush=True)
                    except (OSError, subprocess.TimeoutExpired):
                        print("HTTPS 주소를 웹 콘솔에 직접 입력하세요:", url, flush=True)
        return proc.wait()
    except KeyboardInterrupt:
        return 0
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        if registered:
            print("터널이 종료되었습니다. 등록된 HTTPS 주소는 이제 연결되지 않을 수 있습니다.", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
