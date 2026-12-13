"""Bounded document extraction and public search for the chat-only app."""
import base64
import io
import json
from html.parser import HTMLParser
from pathlib import Path
import urllib.request
from urllib.parse import urlsplit, parse_qs, urlencode, unquote
import zipfile
import xml.etree.ElementTree as ET


def public_json(url):
    u = urlsplit(url)
    if u.scheme != 'https' or u.netloc not in ('api.openalex.org', 'api.crossref.org') or u.path != '/works' or u.fragment:
        raise ValueError('허용된 학술검색 API 주소가 아닙니다.')
    request = urllib.request.Request(url, headers={'Accept': 'application/json', 'User-Agent': 'AI-JENA-Chat/1.0'})
    with urllib.request.urlopen(request, timeout=20) as response:
        raw = response.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError('학술검색 응답 크기 초과')
    return json.loads(raw)


class SearchParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.results = []
        self.current = None
        self.capture = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get('class', '').split()
        if tag == 'a' and 'result__a' in classes:
            url = attrs.get('href', '')
            if 'uddg=' in url:
                url = parse_qs(urlsplit(url).query).get('uddg', [''])[0]
            if urlsplit(url).scheme in ('http', 'https'):
                self.current = {'title': '', 'url': url, 'abstract': ''}
                self.results.append(self.current)
                self.capture = 'title'
        elif self.current and 'result__snippet' in classes:
            self.capture = 'abstract'

    def handle_data(self, data):
        if self.current and self.capture:
            self.current[self.capture] += data

    def handle_endtag(self, tag):
        if tag == 'a':
            self.capture = None


def web_search(query, count=5):
    query = str(query).strip()[:500]
    if not query:
        raise ValueError('검색어를 입력하세요.')
    url = 'https://html.duckduckgo.com/html/?' + urlencode({'q': query})
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 AI-JENA-Chat/1.0'})
    parser = SearchParser()
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            html = response.read(2 * 1024 * 1024).decode('utf-8', errors='replace')
        parser.feed(html)
    except (OSError, ValueError):
        pass
    limit = max(1, min(20, int(count)))
    results = parser.results[:limit]
    engine, warnings = 'DuckDuckGo', []
    if not results:
        url = 'https://www.bing.com/search?' + urlencode({'q': query, 'format': 'rss'})
        request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 AI-JENA-Chat/1.0'})
        with urllib.request.urlopen(request, timeout=15) as response:
            root = ET.fromstring(response.read(2 * 1024 * 1024))
        results = [{'title': item.findtext('title', ''), 'url': item.findtext('link', ''), 'abstract': item.findtext('description', '')}
                   for item in root.findall('./channel/item') if urlsplit(item.findtext('link', '')).scheme in ('http', 'https')][:limit]
        engine = 'Bing RSS'
        warnings = ['DuckDuckGo 결과를 가져오지 못해 Bing RSS를 사용했습니다. 검색 결과의 주제 관련성과 원문을 확인하세요.']
    if not results:
        raise ValueError('웹 검색 결과가 없습니다. 검색어를 바꾸거나 학술검색을 사용하세요.')
    return {'results': results, 'warnings': warnings, 'engine': engine}


def extract_document(name, encoded):
    raw = base64.b64decode(encoded, validate=True)
    if len(raw) > 12 * 1024 * 1024:
        raise ValueError('문서 파일은 12MB 이하로 첨부하세요.')
    suffix = Path(name).suffix.lower()
    if suffix == '.pdf':
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(raw))
        if reader.is_encrypted and not reader.decrypt(''):
            raise ValueError('암호화 PDF는 해제 후 첨부하세요.')
        if len(reader.pages) > 150:
            raise ValueError('PDF는 150페이지 이하로 나누어 첨부하세요.')
        pieces = []
        has_text = False
        for i, page in enumerate(reader.pages):
            extracted = page.extract_text() or ''
            has_text = has_text or bool(extracted.strip())
            pieces.append(f'[페이지 {i+1}]\n' + extracted)
            if sum(map(len, pieces)) > 500000:
                raise ValueError('추출 텍스트가 너무 큽니다. 문서를 나누어 첨부하세요.')
        text = '\n\n'.join(pieces)
        if not has_text:
            raise ValueError('텍스트가 없는 스캔 PDF입니다. 페이지를 이미지로 첨부해 비전 분석하세요.')
    elif suffix in ('.docx', '.pptx', '.xlsx'):
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            if sum(x.file_size for x in archive.infolist()) > 50 * 1024 * 1024:
                raise ValueError('압축 해제 크기가 너무 큽니다.')
            if suffix == '.docx':
                names = ['word/document.xml']
            elif suffix == '.pptx':
                names = sorted(n for n in archive.namelist() if n.startswith('ppt/slides/slide') and n.endswith('.xml'))
            else:
                names = (['xl/sharedStrings.xml'] if 'xl/sharedStrings.xml' in archive.namelist() else []) + sorted(n for n in archive.namelist() if n.startswith('xl/worksheets/sheet') and n.endswith('.xml'))
            texts = []
            shared = []
            for filename in names:
                tree = ET.fromstring(archive.read(filename))
                if suffix == '.xlsx' and filename.endswith('sharedStrings.xml'):
                    shared = [''.join(el.itertext()) for el in tree]
                    continue
                lines = []
                if suffix == '.xlsx':
                    for cell in tree.iter():
                        if cell.tag.rsplit('}', 1)[-1] == 'c':
                            value = ''.join(el.text or '' for el in cell.iter() if el.tag.rsplit('}', 1)[-1] in ('v', 't'))
                            if cell.attrib.get('t') == 's' and value.isdigit() and int(value) < len(shared):
                                value = shared[int(value)]
                            lines.append(cell.attrib.get('r', '') + ': ' + value)
                else:
                    lines = [el.text for el in tree.iter() if el.tag.rsplit('}', 1)[-1] == 't' and el.text]
                texts.append(f'[{filename}]\n' + '\n'.join(lines))
            text = '\n\n'.join(texts)
    else:
        text = raw.decode('utf-8-sig', errors='replace')
    if len(text) > 500000:
        raise ValueError('추출 텍스트는 50만 글자 이하로 나누어 첨부하세요.')
    return {'kind': 'text', 'name': str(name)[:200], 'text': text}
