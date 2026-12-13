from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import sys
import threading
import time
import unittest
import urllib.request
import urllib.error
import base64
import io
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from AI_JENA.host import ChatHost, endpoint
from AI_JENA.services import extract_document, public_json, SearchParser
from unittest.mock import patch
from AI_JENA.services import web_search


class Backend(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        if self.headers.get('Authorization') != 'Bearer secret':
            self.send_response(401)
            self.end_headers()
            return
        raw = json.dumps({'data': [{'id': 'fixture-model'}]}).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.last_body = body
        self.send_response(200)
        if body.get('stream'):
            self.send_header('Content-Type', 'text/event-stream')
            self.end_headers()
            self.wfile.write(b'data: {"choices":[{"delta":{"content":"hello"}}]}\n\n')
            self.wfile.flush()
            time.sleep(.5)
            self.wfile.write(b'data: [DONE]\n\n')
        else:
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"choices":[{"message":{"content":"hello"}}]}')


class ChatTests(unittest.TestCase):
    def setUp(self):
        self.upstream = ThreadingHTTPServer(('127.0.0.1', 0), Backend)
        threading.Thread(target=self.upstream.serve_forever, daemon=True).start()
        self.base = f'http://127.0.0.1:{self.upstream.server_port}/v1'
        self.starts = []
        self.host = ChatHost(lambda: {'url': self.base, 'key': 'secret', 'state': '실행 중'}, lambda: self.starts.append(True)).start()
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def tearDown(self):
        self.host.close()
        self.upstream.shutdown()
        self.upstream.server_close()

    def post(self, path, payload=None, token=None, origin=None):
        headers = {'Content-Type': 'application/json', 'X-Jena-Token': self.host.token if token is None else token}
        if origin:
            headers['Origin'] = origin
        return self.opener.open(urllib.request.Request(self.host.origin + path, json.dumps(payload or {}).encode(), headers), timeout=4)

    def test_auth_static_and_secret_isolation(self):
        with self.post('/local') as response:
            self.assertNotIn('secret', response.read().decode())
        for kwargs in ({'token': 'wrong'}, {'origin': 'http://evil.invalid'}):
            with self.assertRaises(urllib.error.HTTPError) as e:
                self.post('/models', **kwargs)
            self.assertEqual(e.exception.code, 403)
        for asset in ('/', '/app.js', '/style.css', '/jena-base.css', '/marked.min.js'):
            with self.opener.open(self.host.origin + asset) as response:
                self.assertGreater(len(response.read()), 0)
        with self.assertRaises(urllib.error.HTTPError):
            self.opener.open(self.host.origin + '/../../README.md')

    def test_local_and_custom_models_and_start(self):
        for target in ({}, {'local': False, 'url': self.base, 'key': 'secret'}):
            with self.post('/models', target) as response:
                self.assertEqual(json.load(response)['data'][0]['id'], 'fixture-model')
        with self.post('/start'):
            self.assertEqual(self.starts, [True])

    def test_stream_first_event_arrives_before_backend_finishes(self):
        payload = {'model': 'fixture-model', 'messages': [{'role': 'user', 'content': 'hi'}], 'stream': True, 'max_tokens': 32}
        started = time.monotonic()
        with self.post('/chat', {'payload': payload}) as response:
            self.assertIn(b'hello', response.readline())
            self.assertLess(time.monotonic() - started, .4)
            self.assertIn(b'[DONE]', response.read())
        self.assertEqual(self.upstream.last_body, payload)

    def test_json_response_and_upstream_auth_error(self):
        with self.post('/chat', {'payload': {'model': 'fixture-model', 'messages': [], 'stream': False}}) as response:
            self.assertEqual(json.load(response)['choices'][0]['message']['content'], 'hello')
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.post('/models', {'local': False, 'url': self.base, 'key': 'wrong'})
        self.assertEqual(e.exception.code, 401)

    def test_invalid_endpoint(self):
        for value in ('file:///tmp/x', 'http://user:pass@localhost/v1', 'https://host/v1?token=x'):
            with self.assertRaises(ValueError):
                endpoint(value)

    def test_vision_and_thinking_forward_unchanged(self):
        image = 'data:image/png;base64,' + base64.b64encode(b'image').decode()
        payload = {'model':'E4B', 'thinking':True, 'messages':[{'role':'user','content':[{'type':'text','text':'describe'},{'type':'image_url','image_url':{'url':image}}]}, {'role':'assistant','content':'fixture'}, {'role':'user','content':'follow up'}]}
        with self.post('/chat', {'payload':payload}) as response:
            self.assertEqual(response.status, 200)
            response.read()
        self.assertEqual(self.upstream.last_body, payload)

    def test_document_extraction_and_public_api_allowlist(self):
        for url in ('http://api.openalex.org/works', 'https://localhost/works', 'https://api.openalex.org:443/works', 'https://api.crossref.org/private'):
            with self.assertRaises(ValueError):
                public_json(url)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as z:
            z.writestr('word/document.xml','<document><p><t>Example text</t></p></document>')
        with self.post('/extract', {'name':'sample.docx','data':base64.b64encode(buffer.getvalue()).decode()}) as response:
            self.assertIn('Example text', json.load(response)['text'])
        self.assertEqual(extract_document('text.md',base64.b64encode('한글'.encode()).decode())['text'],'한글')
        parser = SearchParser()
        parser.feed('<a class="result__a" href="https://example.com">Example</a><a class="result__snippet">Evidence</a>')
        self.assertEqual(parser.results[0],{'title':'Example','url':'https://example.com','abstract':'Evidence'})

    def test_local_image_generation_explains_capability(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.post('/images', {'payload':{'model':'E2B','prompt':'draw'}})
        self.assertIn('이미지 이해', json.loads(e.exception.read())['error'])

    def test_exclusive_port_and_reload_url(self):
        with self.assertRaises(OSError):
            ChatHost(lambda: {}, port=self.host.server_port)
        self.assertIn('?session=', self.host.url)
        self.assertTrue(self.host.url.endswith('#' + self.host.token))

    def test_search_fallback_and_pdf_text_extraction(self):
        rss = b'<rss><channel><item><title>Real title</title><link>https://example.org/paper</link><description>Public evidence</description></item></channel></rss>'
        with patch('AI_JENA.services.urllib.request.urlopen', side_effect=[io.BytesIO(b'captcha'), io.BytesIO(rss)]):
            result = web_search('public topic', 1)
        self.assertEqual(result['engine'], 'Bing RSS')
        self.assertEqual(result['results'][0]['title'], 'Real title')
        self.assertTrue(result['warnings'])
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, NameObject, DictionaryObject
        writer = PdfWriter()
        page = writer.add_blank_page(width=200, height=200)
        font = DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
        page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):writer._add_object(font)})})
        stream = DecodedStreamObject()
        stream.set_data(b'BT /F1 12 Tf 10 100 Td (PDF example) Tj ET')
        page[NameObject('/Contents')] = writer._add_object(stream)
        output = io.BytesIO()
        writer.write(output)
        self.assertIn('PDF example', extract_document('sample.pdf',base64.b64encode(output.getvalue()).decode())['text'])


if __name__ == '__main__':
    unittest.main()
