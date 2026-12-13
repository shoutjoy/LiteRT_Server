const {test}=require('node:test');
const assert=require('node:assert/strict');
const {ensureLocal}=require('../AI_JENA/web/connection.js');
test('stopped manager starts then connects to existing server before refreshing models',async()=>{
  let clock=0,index=0,refreshes=0;const calls=[];
  const states=[{state:'중지됨'},{state:'시작 중'},{state:'실행 중',shared:true}];
  const result=await ensureLocal({request:async path=>{calls.push(path);return path==='/start'?{}:states[index++];},refresh:async()=>refreshes++,now:()=>clock,sleep:async ms=>clock+=ms});
  assert.equal(result.shared,true);assert.equal(refreshes,1);assert.deepEqual(calls,['/local','/start','/local','/local']);
});
test('running server refreshes without sending another start',async()=>{
  const calls=[];await ensureLocal({request:async path=>{calls.push(path);return {state:'실행 중'};},refresh:async()=>calls.push('models')});
  assert.deepEqual(calls,['/local','models']);
});
test('startup errors surface instead of retrying model queries for three minutes',async()=>{
  let clock=0;let reads=0;
  await assert.rejects(()=>ensureLocal({request:async path=>path==='/start'?{}:++reads===1?{state:'중지됨'}:{state:'시작 실패',error:'포트의 API 키가 다릅니다.'},refresh:async()=>assert.fail('not ready'),now:()=>clock,sleep:async ms=>clock+=ms}),/API 키/);
  assert.equal(clock,400);
});
test('a retry tolerates the old failure until the manager processes its queue',async()=>{
  let clock=0,index=0;
  const states=[{state:'시작 실패',error:'old'},{state:'시작 실패',error:'old'},{state:'시작 중'},{state:'실행 중'}];
  const result=await ensureLocal({request:async path=>path==='/start'?{}:states[index++],refresh:async()=>{},now:()=>clock,sleep:async ms=>clock+=ms});
  assert.equal(result.state,'실행 중');
});
test('connection timeout and cancellation are explicit',async()=>{
  let clock=0;
  await assert.rejects(()=>ensureLocal({request:async()=>({state:'시작 중'}),refresh:async()=>{},now:()=>clock,sleep:async ms=>clock+=ms,timeout:800}),/시간 초과/);
  const controller=new AbortController();controller.abort();
  await assert.rejects(()=>ensureLocal({request:async()=>({state:'중지됨'}),refresh:async()=>{},signal:controller.signal}),{name:'AbortError'});
});
