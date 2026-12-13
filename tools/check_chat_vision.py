"""Real E2B/E4B image understanding + follow-up check through the chat relay."""
from pathlib import Path
import base64
import io
import json
import socket
import sys
import tempfile
import time
import urllib.request
from unittest.mock import patch
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'apps/windows')]
from litert_manager.core import Engine
from AI_JENA.host import ChatHost


def main():
    image = Image.new('RGB', (240, 240), 'white')
    ImageDraw.Draw(image).rectangle((45, 45, 195, 195), fill='red')
    image.save(ROOT / 'artifacts/vision-fixture.png')
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    data_url = 'data:image/png;base64,' + base64.b64encode(buffer.getvalue()).decode()
    result = {}
    with tempfile.TemporaryDirectory() as folder, patch('litert_manager.core.executable', return_value=str(ROOT / '.runtime-check/Scripts/litert-lm.exe')):
        engine = Engine(folder)
        host = ChatHost(lambda: {'url':engine.api_url, 'key':engine.api_key, 'state':engine.state}).start()
        try:
            with socket.socket() as sock:
                sock.bind(('127.0.0.1', 0))
                port = sock.getsockname()[1]
            engine.start('127.0.0.1', port, [], 'cpu', 'vision-check-key')
            deadline = time.monotonic() + 35
            while engine.state == '시작 중' and time.monotonic() < deadline:
                time.sleep(.2)
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            for size in ('E2B', 'E4B'):
                history = [{'role':'user', 'content':[{'type':'text','text':'Name the color and shape shown in this image. Answer in one short sentence.'}, {'type':'image_url','image_url':{'url':data_url}}]}]
                result[size] = {}
                for step in ('image', 'followup'):
                    payload = {'model':f'gemma-4-{size}-it.litertlm','messages':history,'stream':False,'max_tokens':64,'reasoning_effort':'none'}
                    request = urllib.request.Request(host.origin + '/chat', json.dumps({'payload':payload}).encode(), {'Content-Type':'application/json','X-Jena-Token':host.token})
                    started = time.monotonic()
                    try:
                        with opener.open(request, timeout=240) as response:
                            data = json.load(response)
                        text = data['choices'][0]['message']['content']
                        result[size][step] = {'text':text,'seconds':round(time.monotonic()-started,2),'usage':data.get('usage')}
                        history.extend([{'role':'assistant','content':text},{'role':'user','content':'What was the color in the image I attached earlier? One word only.'}])
                        print(size, step, text, flush=True)
                    except Exception as e:
                        detail = e.read().decode(errors='replace') if hasattr(e,'read') else str(e)
                        result[size][step] = {'error':detail}
                        print(size, step, detail, flush=True)
                        break
                (ROOT / 'artifacts/chat-vision-runtime.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        finally:
            host.close()
            engine.shutdown()
    if any('error' in step for values in result.values() for step in values.values()):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
