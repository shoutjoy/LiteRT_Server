/* Images and full conversations stay together in IndexedDB, without a 50-row cap. */
(function(root) {
  'use strict';
  let opening;
  function open() {
    if (!opening) opening = new Promise((resolve,reject) => {
      const request = indexedDB.open('AI_JENA_Chat',1);
      request.onupgradeneeded = () => { request.result.createObjectStore('conversations',{keyPath:'id'}); request.result.createObjectStore('settings'); };
      request.onsuccess = () => { request.result.onversionchange = () => { request.result.close(); opening = null; }; resolve(request.result); };
      request.onerror = () => { opening = null; reject(request.error); };
      request.onblocked = () => { opening = null; reject(new Error('다른 AI JENA 창을 닫고 다시 시도하세요.')); };
    });
    return opening;
  }
  async function run(store,mode,action) {
    const db = await open();
    return new Promise((resolve,reject) => {
      const tx = db.transaction(store,mode); let result;
      const request = action(tx.objectStore(store));
      request.onsuccess = () => { result = request.result; };
      tx.oncomplete = () => resolve(result); tx.onerror = tx.onabort = () => reject(tx.error || new Error('대화 저장 실패'));
    });
  }
  root.JenaStore = {
    all:() => run('conversations','readonly',s => s.getAll()),
    put:item => run('conversations','readwrite',s => s.put(item)),
    remove:id => run('conversations','readwrite',s => s.delete(id)),
    clear:() => run('conversations','readwrite',s => s.clear()),
    getSetting:key => run('settings','readonly',s => s.get(key)),
    setSetting:(key,value) => run('settings','readwrite',s => s.put(value,key)),
    async importRecords(records) {
      const db = await open();
      return new Promise((resolve,reject) => { const tx = db.transaction('conversations','readwrite'); records.forEach(r => tx.objectStore('conversations').put(r)); tx.oncomplete=resolve; tx.onerror=tx.onabort=() => reject(tx.error); });
    }
  };
})(window);
