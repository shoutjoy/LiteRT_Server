'use strict';
const $ = id => document.getElementById(id);
let key = '', history = [], pending = false, generation = 0;
let downloadPolling = false, downloadSubmitting = false, completedDownload = '';
function notice(message) { $('notice').textContent = message; }
async function api(path, body, auth = key) {
  const response = await fetch(path, {method: body === undefined ? 'GET' : 'POST',
    headers: {Authorization: `Bearer ${auth}`, 'Content-Type': 'application/json'},
    body: body === undefined ? undefined : JSON.stringify(body)});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error?.message || data.error || `HTTP ${response.status}`);
  return data;
}
function renderStatus(data) {
  $('state').textContent = {ready: '실행 중', starting: '준비 중', stopped: '중지됨'}[data.state];
  $('state').dataset.ready = data.state === 'ready';
  $('info').textContent = data.error || `CPU 모드 · 접속 포트 ${data.port} · 실행 ${Math.floor(data.uptime / 60)}분`;
  $('api').textContent = `외부 웹앱 Base URL: ${location.origin}/v1 · API Key: 입력한 접속 키`;
  $('start').disabled = data.external || data.state !== 'stopped';
  $('stop').disabled = data.external || data.state === 'stopped';
}
async function refresh() {
  const current = generation;
  const status = await api('/api/status');
  if (current !== generation) return;
  renderStatus(status);
  if (status.state !== 'ready') return;
  const models = await api('/v1/models');
  if (current !== generation) return;
  const selected = $('model').value;
  $('model').replaceChildren();
  for (const model of models.data || []) {
    const option = document.createElement('option');
    option.value = model.id; option.textContent = model.id;
    $('model').append(option);
  }
  if ([...$('model').options].some(option => option.value === selected)) $('model').value = selected;
}
$('connect').onsubmit = async event => {
  event.preventDefault(); key = $('key').value.trim();
  try {
    const data = await api('/api/status'); renderStatus(data);
    $('key').value = ''; $('login').hidden = true; $('console').hidden = false;
    notice('연결되었습니다.'); await refreshDownloads(); await refreshNetwork(); await refresh();
  } catch (error) { notice(error.message); }
};
async function copyValue(value) {
  try {
    if (!navigator.clipboard) throw new Error('clipboard unavailable');
    await navigator.clipboard.writeText(value);
    $('copy-output').hidden = true; $('copy-output').value = ''; notice('복사했습니다.');
  } catch (_) {
    $('copy-output').hidden = false; $('copy-output').value = value;
    $('copy-output').focus(); $('copy-output').select();
    notice('선택된 값을 복사하세요.');
  }
}
function renderNetwork(data) {
  $('addresses').replaceChildren();
  const entries = [{kind: 'current', web_url: location.origin, api_url: location.origin + '/v1'}, ...data.addresses];
  const seen = new Set();
  for (const entry of entries) {
    if (seen.has(entry.web_url)) continue;
    seen.add(entry.web_url);
    const card = document.createElement('div'); card.className = 'address-card';
    const title = document.createElement('strong');
    title.textContent = {local: '이 스마트폰에서 접속', current: '현재 접속 주소', wifi: 'Wi-Fi · 핫스팟', tailscale: 'Tailscale', public: '외부 HTTPS'}[entry.kind];
    if (['127.0.0.1', 'localhost', '[::1]'].includes(new URL(entry.web_url).hostname)) title.textContent = '이 기기 전용 · 다른 기기는 아래 주소 사용';
    if (entry.source === 'detected') title.textContent += ' · 자동 검색 후보';
    const web = document.createElement('p'); web.textContent = '웹 화면: ' + entry.web_url;
    const code = document.createElement('code'); code.textContent = entry.api_url;
    const button = document.createElement('button'); button.type = 'button'; button.className = 'secondary';
    button.textContent = 'Base URL 복사'; button.onclick = () => copyValue(entry.api_url);
    card.append(title, web, code, button); $('addresses').append(card);
  }
  for (const kind of ['wifi', 'tailscale', 'public']) $(kind === 'public' ? 'public-address' : `${kind}-address`).value = data.saved[kind] || '';
  $('network-warning').textContent = data.listen_host === '127.0.0.1'
    ? '현재 서버가 이 스마트폰 내부 접속으로 제한되어 있습니다. settings.json의 host를 0.0.0.0으로 바꾸고 전체 서버를 재시작하세요.'
    : data.addresses.some(item => item.kind === 'wifi') ? '' : 'Wi-Fi 주소를 자동으로 찾지 못했습니다. 스마트폰 설정에서 확인해 아래에 입력하세요.';
}
async function refreshNetwork() {
  const current = generation;
  const data = await api('/api/network');
  if (current === generation && key) renderNetwork(data);
}
$('network-refresh').onclick = () => refreshNetwork().then(() => notice('접속 주소를 갱신했습니다.')).catch(error => notice(error.message));
$('network-settings').onsubmit = async event => {
  event.preventDefault();
  const current = generation;
  try {
    const data = await api('/api/network', {wifi: $('wifi-address').value, tailscale: $('tailscale-address').value, public: $('public-address').value});
    if (current !== generation) return;
    renderNetwork(data); notice('접속 주소를 저장했습니다. 위 Base URL을 AI Jena에 입력하세요.');
  } catch (error) { notice(error.message); }
};
$('copy-key').onclick = () => copyValue(key);
function renderDownloads(data) {
  const active = ['downloading', 'cancelling'].includes(data.job.state);
  for (const item of data.models) {
    let row = [...$('download-models').children].find(element => element.dataset.size === item.size);
    if (!row) {
      row = document.createElement('div'); row.className = 'row spread download-row'; row.dataset.size = item.size;
      const label = document.createElement('span'), button = document.createElement('button'); button.type = 'button';
      button.onclick = () => startDownload(item.size); row.append(label, button); $('download-models').append(row);
    }
    const label = row.querySelector('span'), button = row.querySelector('button');
    label.textContent = `Gemma 4 ${item.size.toUpperCase()} · ${item.installed ? '설치됨' : '미설치'}`;
    button.textContent = item.installed ? '설치 완료' : `${item.size.toUpperCase()} 다운로드`;
    button.disabled = active || item.installed || downloadSubmitting;
  }
  $('disk-space').textContent = `남은 저장 공간: ${(data.free_bytes / 1024 ** 3).toFixed(1)} GiB · 모델 파일 외 임시 다운로드 공간도 필요합니다.`;
  $('download-progress').hidden = !active;
  $('download-cancel').disabled = !active || data.job.state === 'cancelling';
  const names = {idle: '다운로드 대기', downloading: '다운로드·등록 중', cancelling: '취소 중', cancelled: '다운로드 취소됨', completed: '모델 설치 완료', failed: '다운로드 실패'};
  $('download-state').textContent = (data.job.model ? data.job.model.toUpperCase() + ' · ' : '') + names[data.job.state] + (data.job.error ? ' · ' + data.job.error : '');
  $('download-logs').textContent = data.job.logs.join('\n');
  if (data.job.state === 'completed' && data.job.id !== completedDownload) {
    completedDownload = data.job.id;
    if (!pending) refresh().catch(error => notice(error.message));
  }
}
async function refreshDownloads() {
  if (downloadPolling) return;
  downloadPolling = true;
  const current = generation;
  try {
    const data = await api('/api/downloads');
    if (current === generation && key) renderDownloads(data);
  } finally { downloadPolling = false; }
}
async function startDownload(size) {
  if (downloadSubmitting) return;
  downloadSubmitting = true;
  const current = generation, token = $('hf-token').value.trim();
  $('hf-token').value = '';
  $('download-models').querySelectorAll('button').forEach(button => {button.disabled = true;});
  try {
    const data = await api('/api/downloads', {model: size, hf_token: token});
    if (current === generation && key) renderDownloads(data);
  } catch (error) { if (current === generation) notice(error.message); }
  finally { downloadSubmitting = false; if (key) refreshDownloads().catch(error => notice(error.message)); }
}
$('download-cancel').onclick = async () => {
  const current = generation;
  try { const data = await api('/api/downloads/cancel', {}); if (current === generation && key) renderDownloads(data); }
  catch (error) { notice(error.message); }
};
setInterval(() => {if (key && !$('console').hidden) refreshDownloads().catch(error => notice(error.message));}, 2000);
$('logout').onclick = () => {
  generation++; key = ''; history = []; $('messages').replaceChildren();
  $('addresses').replaceChildren(); $('copy-output').value = ''; $('copy-output').hidden = true;
  $('hf-token').value = ''; $('download-logs').textContent = ''; completedDownload = '';
  $('console').hidden = true; $('login').hidden = false;
  $('state').textContent = '연결 전'; $('state').dataset.ready = false; notice('연결을 해제했습니다.');
};
$('refresh').onclick = () => refresh().then(() => notice('상태를 갱신했습니다.')).catch(error => notice(error.message));
for (const action of ['start', 'stop']) $(action).onclick = async () => {
  try { renderStatus(await api(`/api/${action}`, {})); notice(action === 'start' ? '시작 요청을 보냈습니다.' : '서버를 중지했습니다.'); }
  catch (error) { notice(error.message); }
};
function bubble(role, text) {
  const item = document.createElement('div'); item.className = `message ${role}`;
  const label = document.createElement('strong'); label.textContent = role === 'user' ? '나' : 'AI';
  const content = document.createElement('p'); content.textContent = text;
  item.append(label, content); $('messages').append(item); item.scrollIntoView({block: 'nearest'});
}
$('clear').onclick = () => { if (!pending) {history = []; $('messages').replaceChildren(); notice('새 대화를 시작합니다.');} };
$('model').onchange = () => { history = []; $('messages').replaceChildren(); };
$('chat').onsubmit = async event => {
  event.preventDefault(); if (pending) return;
  const prompt = $('prompt').value.trim(), model = $('model').value;
  if (!prompt || !model) return notice('메시지와 등록된 모델을 확인하세요.');
  pending = true; $('send').disabled = true; $('clear').disabled = true; $('model').disabled = true;
  const current = generation, messages = [...history, {role: 'user', content: prompt}];
  if (!history.length) $('messages').replaceChildren();
  bubble('user', prompt); $('prompt').value = ''; notice('스마트폰에서 생성 중입니다. 첫 응답은 모델 로딩으로 오래 걸릴 수 있습니다.');
  try {
    const data = await api('/v1/chat/completions', {model, messages, max_tokens: Number($('tokens').value), stream: false});
    if (current !== generation) return;
    const answer = data.choices?.[0]?.message?.content;
    if (typeof answer !== 'string') throw new Error('응답에 텍스트가 없습니다.');
    history = [...messages, {role: 'assistant', content: answer}]; bubble('assistant', answer);
    notice(data.usage ? `입력 ${data.usage.prompt_tokens ?? '—'} · 출력 ${data.usage.completion_tokens ?? '—'} 토큰` : '응답 완료');
  } catch (error) { if (current === generation) {notice(error.message); $('prompt').value = prompt;} }
  finally { pending = false; $('send').disabled = false; $('clear').disabled = false; $('model').disabled = false; }
};
setInterval(() => { if (key && !$('console').hidden && !pending) refresh().catch(error => notice(error.message)); }, 10000);
