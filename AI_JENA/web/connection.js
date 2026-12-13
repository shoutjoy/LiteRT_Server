/* Startup is shared by the visible connect button and the send action. */
(function(root) {
  'use strict';
  async function ensureLocal({request,refresh,onState=()=>{},signal,now=Date.now,sleep,timeout=100000}) {
    const delay=sleep || (ms=>new Promise((resolve,reject)=>{
      if(signal?.aborted)return reject(new DOMException('Aborted','AbortError'));
      const abort=()=>{clearTimeout(timer);reject(new DOMException('Aborted','AbortError'));};
      const timer=setTimeout(()=>{signal?.removeEventListener('abort',abort);resolve();},ms);
      signal?.addEventListener('abort',abort,{once:true});
    }));
    const initial=await request('/local',{},signal); onState(initial);
    if(initial.state==='실행 중') {await refresh(signal);return initial;}
    await request('/start',{},signal);
    const started=now();
    while(now()-started<timeout) {
      await delay(400);
      const current=await request('/local',{},signal);onState(current);
      if(current.state==='실행 중') {await refresh(signal);return current;}
      if(current.error && (current.error!==initial.error || now()-started>=1500))throw new Error(current.error);
    }
    throw new Error('LiteRT-LM 시작 시간 초과. 관리자 실행 콘솔을 확인하세요.');
  }
  root.JenaConnection={ensureLocal};
  if(typeof module!=='undefined')module.exports=root.JenaConnection;
})(typeof window==='undefined'?globalThis:window);
