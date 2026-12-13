"""Loopback chat UI with a same-origin OpenAI-compatible relay."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import http.client
import json
import secrets
import socket
import threading
from urllib.parse import urlsplit
from .services import public_json, web_search, extract_document


def endpoint(value):
    u = urlsplit(value.strip().rstrip('/'))
    if u.scheme not in ('http', 'https') or not u.hostname or u.username or u.password or u.query or u.fragment:
        raise ValueError('http(s) API 주소를 입력하세요. 예: http://127.0.0.1:9379/v1')
    _ = u.port
    return u


class ChatHost(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def server_bind(self):
        # Windows SO_REUSEADDR can send requests to an older manager process.
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def __init__(self, local_config, start_local=None, assets=None, port=0):
        self.local_config = local_config
        self.start_local = start_local
        self.assets = assets or Path(__file__).parent / 'web'
        self.token = secrets.token_urlsafe(32)
        super().__init__(('127.0.0.1', port), Handler)
        self.origin = f'http://127.0.0.1:{self.server_port}'
        self.url = self.origin + '/?session=' + self.token[:12] + '#' + self.token

    def start(self):
        threading.Thread(target=self.serve_forever, daemon=True).start()
        return self

    def close(self):
        self.shutdown()
        self.server_close()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, status, payload):
        raw = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.headers.get('Host') != self.server.origin.split('//')[1]:
            return self.reply(403, {'error': 'Invalid host'})
        name = self.path.split('?')[0]
        files = {('/' if name == 'index.html' else '/' + name): name for name in ('index.html', 'app.js', 'style.css', 'jena-base.css', 'marked.min.js', 'storage.js', 'chat-core.js', 'connection.js', 'academic-search.js')}
        if name not in files:
            return self.reply(404, {'error': 'Not found'})
        raw = (self.server.assets / files[name]).read_bytes()
        self.send_response(200)
        mime = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8'}
        self.send_header('Content-Type', mime[Path(files[name]).suffix])
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        if self.headers.get('Host') != self.server.origin.split('//')[1] or not secrets.compare_digest(self.headers.get('X-Jena-Token', ''), self.server.token):
            return self.reply(403, {'error': '인증되지 않은 요청'})
        if self.headers.get('Origin') not in (None, self.server.origin):
            return self.reply(403, {'error': 'Invalid origin'})
        sent = False
        connection = None
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 32 * 1024 * 1024:
                return self.reply(413, {'error': '요청 크기 초과'})
            data = json.loads(self.rfile.read(length))
            if self.path == '/academic-fetch':
                return self.reply(200, public_json(data['url']))
            if self.path == '/search':
                return self.reply(200, web_search(data['query'], data.get('count', 5)))
            if self.path == '/extract':
                return self.reply(200, extract_document(data['name'], data['data']))
            if self.path == '/local':
                config = dict(self.server.local_config())
                config.pop('key', None)
                return self.reply(200, config)
            if self.path == '/start':
                if not self.server.start_local:
                    raise ValueError('독립 실행에서는 서버 관리자에서 서버를 시작하세요.')
                self.server.start_local()
                return self.reply(200, {'status': '서버 시작 요청 완료'})
            if self.path not in ('/models', '/chat', '/images'):
                return self.reply(404, {'error': 'Not found'})
            if data.get('local', True):
                if self.path == '/images':
                    raise ValueError('LiteRT-LM은 이미지 이해 모델입니다. 이미지 생성은 /images/generations 지원 서버를 선택하세요. 분석은 파일 첨부로 사용하세요.')
                cfg = self.server.local_config()
                if cfg.get('state') != '실행 중':
                    raise ValueError('LiteRT-LM 서버를 시작하고 실행 중 표시를 확인하세요.')
                base, key = cfg['url'], cfg['key']
            else:
                base, key = data['url'], data.get('key', '')
            u = endpoint(base)
            cls = http.client.HTTPSConnection if u.scheme == 'https' else http.client.HTTPConnection
            connection = cls(u.hostname, u.port, timeout=300 if self.path == '/chat' else 10)
            headers = {'Content-Type': 'application/json'}
            if key:
                headers['Authorization'] = 'Bearer ' + key
            route = {'/models': '/models', '/chat': '/chat/completions', '/images': '/images/generations'}[self.path]
            body = None
            if self.path in ('/chat', '/images'):
                payload = data['payload']
                if not payload.get('model') or (self.path == '/chat' and not isinstance(payload.get('messages'), list)):
                    raise ValueError('모델과 대화 내용을 확인하세요.')
                body = json.dumps(payload, ensure_ascii=False).encode()
            connection.request('GET' if body is None else 'POST', u.path.rstrip('/') + route, body=body, headers=headers)
            response = connection.getresponse()
            self.send_response(response.status)
            self.send_header('Content-Type', response.getheader('Content-Type', 'application/json'))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Connection', 'close')
            self.end_headers()
            sent = True
            self.close_connection = True
            while chunk := response.read1(8192):
                self.wfile.write(chunk)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            if not sent:
                self.reply(400, {'error': str(e)})
        finally:
            if connection:
                connection.close()


if __name__ == '__main__':
    import argparse
    import webbrowser
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8766)
    args = parser.parse_args()
    host = ChatHost(lambda: {'url': 'http://127.0.0.1:9379/v1', 'key': '', 'state': '실행 중'}, port=args.port)
    print(host.url, flush=True)
    webbrowser.open(host.url)
    try:
        host.serve_forever()
    except KeyboardInterrupt:
        host.server_close()
