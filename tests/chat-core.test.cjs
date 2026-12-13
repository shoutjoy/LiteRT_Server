const {test} = require('node:test');
const assert = require('node:assert/strict');
const C = require('../AI_JENA/web/chat-core.js');
const image = {kind:'image',name:'sample.png',dataUrl:'data:image/png;base64,aGVsbG8='};
test('vision history preserves image on both original and follow-up requests',()=>{
  const history = [{role:'user',content:'describe',attachments:[image,{kind:'text',name:'note.md',text:'context'}]},{role:'assistant',content:'red square'},{role:'user',content:'what color?'}];
  const record=C.normalizeRecord({id:'v1',messages:history});
  const reloaded=C.normalizeRecord(JSON.parse(JSON.stringify(record)));
  const payload=C.apiMessages(reloaded.messages,false);
  assert.equal(payload.length,3);
  assert.equal(payload[0].content[1].image_url.url,image.dataUrl);
  assert.match(payload[0].content[0].text,/context/);
  assert.equal(payload[2].content,'what color?');
});
test('FAST uses latest request including its own image; skips failed turns',()=>{
  const history=[{role:'user',content:'old'},{role:'assistant',content:'old answer'},{role:'user',content:'new',attachments:[image]}];
  const payload=C.apiMessages(history,true);
  assert.equal(payload.length,1);assert.equal(payload[0].content[1].image_url.url,image.dataUrl);
  assert.equal(C.apiMessages([{role:'user',content:'bad',failed:true}],false).length,0);
});
test('imports normalize original JENA attachments without active HTML',()=>{
  const item=C.normalizeRecord({id:'legacy',litertlmModel:'E4B',pinned:true,updated:123,messages:[{role:'user',content:[{type:'text',text:'look'},{type:'image_url',image_url:{url:image.dataUrl}}],attachments:[{kind:'image',dataUrl:'javascript:alert(1)'}]}]});
  assert.equal(item.model,'E4B');assert.equal(item.updatedAt,123);assert.equal(item.messages[0].attachments.length,1);
  assert.equal(item.messages[0].content,'look');assert.match(C.markdown(item),/data:image\/png/);
});
test('history pins before ordering, searches full contents, keeps beyond fifty records',()=>{
  const records=Array.from({length:65},(_,i)=>C.normalizeRecord({id:String(i),title:'row '+i,pinned:i===0,updated:i+1,messages:[{role:'user',content:i===5?'special query':'text'}]}));
  assert.equal(C.sortRecords(records).length,65);assert.equal(C.sortRecords(records)[0].id,'0');
  assert.equal(C.sortRecords(records,'oldest')[1].id,'1');assert.equal(C.sortRecords(records,'newest','special')[0].id,'5');
});
