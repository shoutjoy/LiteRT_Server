/* Chat-only reconstruction of AI JENA message and history operations. */
(function(root) {
  'use strict';
  const imagePattern = /^data:image\/(?:png|jpeg|webp|gif);base64,[A-Za-z0-9+/=\s]+$/i;
  function attachments(items) {
    return (Array.isArray(items) ? items : []).slice(0, 20).map(a => {
      if (a.kind === 'image' && imagePattern.test(a.dataUrl || '') && a.dataUrl.length <= 8 * 1024 * 1024)
        return {kind:'image', name:String(a.name || 'image').slice(0,200), dataUrl:a.dataUrl, type:String(a.type || 'image/png')};
      if (a.kind !== 'image' && typeof a.text === 'string') return {kind:'text', name:String(a.name || 'file').slice(0,200), text:a.text.slice(0,500000)};
      return null;
    }).filter(Boolean);
  }
  function normalizeMessage(m) {
    if (!m || !['user','assistant','system'].includes(m.role)) return null;
    let content = typeof m.content === 'string' ? m.content : '';
    const files = attachments(m.attachments);
    for (const image of Array.isArray(m.images) ? m.images : []) files.push(...attachments([{kind:'image',name:image.name || 'generated.png',dataUrl:image.dataUrl || (image.data?'data:'+(image.mimeType || 'image/png')+';base64,'+image.data:'')} ]));
    if (Array.isArray(m.content)) for (const part of m.content) {
      if (part.type === 'text') content += String(part.text || '');
      if (part.type === 'image_url') files.push(...attachments([{kind:'image', dataUrl:part.image_url?.url}]));
    }
    return {role:m.role, content:content.slice(0,2000000), attachments:files, reasoning:String(m.reasoning || '').slice(0,1000000), failed:!!m.failed, sources:Array.isArray(m.sources) ? m.sources : []};
  }
  function normalizeRecord(item, newId) {
    if (!item || !Array.isArray(item.messages)) throw new Error('대화 messages 배열이 없습니다.');
    const id = newId || String(item.id || crypto.randomUUID());
    return {id, title:String(item.title || '새 대화').slice(0,120), titleCustomized:!!item.titleCustomized, pinned:!!item.pinned,
      createdAt:Number(item.createdAt || item.updated || Date.now()), updatedAt:Number(item.updatedAt || item.updated || Date.now()),
      model:String(item.model || item.litertlmModel || item.openaiCompatibleModel || item.lmModel || ''),
      server:{provider:item.server?.provider==='custom'?'custom':'local',url:String(item.server?.url || '').slice(0,2048)},
      options:Object.fromEntries(Object.entries(item.options || {}).filter(([key]) => ['stream','origin','autoApprove','fast','showReasoning','sentenceOnly','writeDocument','style','theme','tokens','fastSeconds','writeMode','searchCount','mode','searchMode'].includes(key))), document:String(item.document || '').slice(0,2000000),
      messages:item.messages.map(normalizeMessage).filter(Boolean)};
  }
  function apiMessages(messages, fast) {
    const context = fast ? messages.filter(m => m.role === 'user').slice(-1) : messages;
    return context.filter(m => !m.failed && (m.content || m.attachments?.length)).map(m => {
      const docs = (m.attachments || []).filter(a => a.kind === 'text').map(a => `\n\n[첨부 문서: ${a.name}]\n${a.text}`).join('');
      const text = String(m.content || '') + docs;
      const images = (m.attachments || []).filter(a => a.kind === 'image' && imagePattern.test(a.dataUrl));
      return {role:m.role, content:images.length ? [{type:'text',text:text || '첨부 이미지를 설명해 주세요.'}, ...images.map(a => ({type:'image_url',image_url:{url:a.dataUrl}}))] : text};
    });
  }
  function sortRecords(records, sort='newest', query='') {
    const q = query.toLocaleLowerCase();
    return records.filter(r => !q || `${r.title}\n${r.messages.map(m => m.content).join('\n')}`.toLocaleLowerCase().includes(q)).slice().sort((a,b) => Number(b.pinned)-Number(a.pinned) || (sort === 'oldest' ? a.updatedAt-b.updatedAt : b.updatedAt-a.updatedAt));
  }
  function markdown(record) {
    return `# ${record.title || 'AI JENA 대화'}\n\n모델: ${record.model || ''}\n\n` + record.messages.map(m => `## ${m.role === 'user' ? '나' : 'AI JENA'}\n\n${m.content}` + (m.reasoning ? `\n\n<details><summary>추론</summary>\n\n${m.reasoning}\n\n</details>` : '') + (m.attachments || []).map(a => a.kind === 'image' ? `\n\n![${a.name}](${a.dataUrl})` : `\n\n### 첨부: ${a.name}\n\n${a.text}`).join('')).join('\n\n');
  }
  root.JenaCore = {attachments, normalizeMessage, normalizeRecord, apiMessages, sortRecords, markdown, imagePattern};
  if (typeof module !== 'undefined') module.exports = root.JenaCore;
})(typeof window === 'undefined' ? globalThis : window);
