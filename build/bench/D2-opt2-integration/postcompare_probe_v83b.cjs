// Runs in a new Windows Edge process. Commands and the short-lived gateway session use pipes only.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const readline = require('node:readline');
const {spawn} = require('node:child_process');
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
let edge, socket, profile, serial = 0, stage = 'startup';
const pending = new Map();
const events=[];
function observe(msg) {
  if (msg.method!=='Log.entryAdded' || events.length>=16) return;
  const row=msg.params.entry;
  if (row.source!=='network' || row.level!=='error') return;
  const k=String(row.url||'').split('?')[0];
  const type=k.endsWith('/simulation/snapshot')?'snapshot':k.endsWith('/devices/snapshot')?'status':
      k.endsWith('/viewer-scene/content')?'glb':null;
  const code=String(row.text||'').match(/\bnet::ERR_[A-Z0-9_]{1,60}\b/)?.[0];
  if(type && code) events.push({type,code,timeMs:row.timestamp});
}
const send = row => process.stdout.write(JSON.stringify(row) + '\n');
async function cdp(method, params = {}) {
  const id = ++serial;
  const promise = new Promise((resolve, reject) => {
    const timer = setTimeout(() => {pending.delete(id); reject(Error('cdp_timeout'));}, 15000);
    pending.set(id, msg => {clearTimeout(timer); msg.error ? reject(Error('cdp_error')) : resolve(msg.result);});
  });
  socket.send(JSON.stringify({id, method, params}));
  return promise;
}
async function evaluate(expression) {
  const value = await cdp('Runtime.evaluate', {expression, returnByValue:true, awaitPromise:true});
  if (value.exceptionDetails) throw Error('page_execution');
  return value.result.value;
}
// Executed inside the loaded Studio document. Only counters and status codes leave the page.
function install(cfg) {
  const ctrl = new AbortController();
  let running = true;
  const diag = {attempts:{snapshot:0,status:0,glb:0},failures:[]};
  const totals = {diag,snapshot:0, status:0, glb:0, fullBytes:0, streamBytes:0, lastGlbLength:0, errors:{}, aborted:0};
  const root = '/api/v1/projects/' + encodeURIComponent(cfg.project) + '/simulation';
  const paths = {snapshot:root + '/snapshot', status:'/api/v1/devices/snapshot',
    glb:root + '/instances/' + encodeURIComponent(cfg.scene) + '/viewer-scene/content'};
  async function loop(type, interval) {
    while (running) {
      let phase='fetch', status=0;
      const start=performance.now(), attempt=++diag.attempts[type];
      try {
        const response = await fetch(paths[type], {headers:{Authorization:'Bearer ' + cfg.token}, cache:'no-store',
          redirect:'error', signal:ctrl.signal});
        phase='headers'; status=response.status;
        if (!response.ok) throw Error('http_' + response.status);
        phase='body';
        if (type === 'glb') {
          const reader = response.body.getReader(), header = new Uint8Array(12);
          let length = 0;
          while (true) {
            const chunk = await reader.read();
            if (chunk.done) break;
            if (length < 12) header.set(chunk.value.subarray(0,12-length),length);
            length += chunk.value.length;
            totals.streamBytes += chunk.value.length;
          }
          phase='validate';
          const v = new DataView(header.buffer);
          if (length <= 12 || v.getUint32(0,true)!==0x46546c67 ||
              v.getUint32(4,true)!==2 || v.getUint32(8,true)!==length) throw Error('glb_integrity');
          totals.lastGlbLength = length; totals.fullBytes += length;
        } else {
          const body = await response.json();
          phase='validate';
          if (type==='snapshot' && body.simulation?.instance?.instance_id !== cfg.scene) throw Error('scene_identity');
          if (type==='status' && !body.snapshot?.robots?.some(row => row.robot_id===cfg.robot)) throw Error('robot_identity');
        }
        totals[type]++;
      } catch (e) {
        if (!running && e.name==='AbortError') totals.aborted++;
        else {
          const code = /^(http_\d{3}|scene_identity|robot_identity|glb_integrity)$/.test(e.message) ? e.message : e.name;
          if (diag.failures.length<16) diag.failures.push({
            type,attempt,phase,status,start,ms:performance.now()-start,
            encodingError:e.name==='SyntaxError'
          });
          const label = type + '_' + code; totals.errors[label] = 1+(totals.errors[label]||0);
        }
      }
      if (running) await new Promise(r=>setTimeout(r,interval));
    }
  }
  const loops = [loop('snapshot',1000),loop('status',250),loop('glb',1000)];
  const sample = () => ({pageMs:performance.now(),...structuredClone(totals)});
  window.__embodiedBench = {sample, async stop() {running=false; ctrl.abort(); await Promise.all(loops); return sample();}};
  return true;
}
async function init(cfg) {
  if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(cfg.origin)) throw Error('origin');
  profile = fs.mkdtempSync(path.join(fs.realpathSync(os.tmpdir()),'eos-studio-browser-'));
  const binary=path.join(process.env['ProgramFiles(x86)'] || 'C:\\Program Files (x86)','Microsoft','Edge','Application','msedge.exe');
  edge=spawn(binary,['--headless=new','--remote-debugging-port=0','--remote-debugging-address=127.0.0.1',
    '--user-data-dir='+profile,'--no-first-run','--no-default-browser-check','--disable-background-networking',
    '--disable-sync','--no-proxy-server','--disable-extensions','--disable-background-timer-throttling',
    '--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows','about:blank'],
    {windowsHide:true,stdio:'ignore'});
  edge.on('error',()=>{});
  stage='edge_debug_port';
  const file=path.join(profile,'DevToolsActivePort');
  for(let i=0; !fs.existsSync(file) && i<200 && edge.exitCode===null;i++) await pause(100);
  const port=Number(fs.readFileSync(file,'utf8').split('\n')[0]);
  stage='edge_tab';
  const list=await (await fetch('http://127.0.0.1:'+port+'/json/list')).json();
  const tab=list.find(p=>p.type==='page' && p.url==='about:blank');
  if(!tab) throw Error('tab');
  socket = new WebSocket(tab.webSocketDebuggerUrl);
  await new Promise((res,rej)=>{socket.onopen=res;socket.onerror=()=>rej(Error('websocket'));});
  socket.onmessage=e=>{const msg=JSON.parse(e.data);observe(msg);if(pending.has(msg.id)){const handle=pending.get(msg.id);pending.delete(msg.id);handle(msg);}};
  stage='studio_navigation';
  const version=await cdp('Browser.getVersion');
  const nav=await cdp('Page.navigate',{url:cfg.origin+'/'});
  if(nav.errorText) throw Error('navigation');
  let doc;
  for(let i=0;i<120;i++) {
    try {doc=await evaluate('({title:document.title,origin:location.origin,html:document.contentType,scripts:[...document.scripts].filter(s=>s.src && new URL(s.src).origin===location.origin).length,ready:document.readyState})');} catch {}
    if(doc && doc.origin===cfg.origin && doc.html==='text/html' && doc.scripts && doc.ready!=='loading') break;
    await pause(250);
  }
  if(!doc || doc.origin!==cfg.origin || doc.html!=='text/html' || !doc.scripts || doc.ready==='loading') throw Error('studio_document');
  stage='studio_requests';
  await cdp('Log.enable');
  const page=await cdp('Runtime.evaluate',{expression:'window',objectGroup:'studio'});
  const reply=await cdp('Runtime.callFunctionOn',{objectId:page.result.objectId,functionDeclaration:install.toString(),
    arguments:[{value:cfg}],returnByValue:true});
  if(reply.exceptionDetails || reply.result.value!==true) throw Error('install');
  return {edgePid:edge.pid,product:version.product,userAgent:version.userAgent,origin:doc.origin,title:doc.title,
    scripts:doc.scripts,targetId:tab.id};
}
async function cleanup(){
  if(socket?.readyState===1){try{await cdp('Browser.close');}catch{}socket.close();}
  if(edge && edge.exitCode===null){for(let i=0;i<40 && edge.exitCode===null;i++)await pause(100);if(edge.exitCode===null)edge.kill();}
  if(profile && fs.existsSync(profile)){
    const target=fs.realpathSync(profile), parent=fs.realpathSync(os.tmpdir());
    if(path.dirname(target).toLowerCase()!==parent.toLowerCase() ||
       !/^eos-studio-browser-[a-zA-Z0-9]+$/.test(path.basename(target))) throw Error('profile_path');
    fs.rmSync(target,{recursive:true,force:true,maxRetries:6,retryDelay:250});
  }
}
(async()=>{
  try{
    for await(const line of readline.createInterface({input:process.stdin,crlfDelay:Infinity})){
      let req;
      try{
        req=JSON.parse(line);
        if(req.op==='init') send({ok:true,identity:await init(req.cfg)});
        else if(req.op==='sample') send({ok:true,sample:await evaluate('window.__embodiedBench.sample()')});
        else if(req.op==='stop'){const sample=await evaluate('window.__embodiedBench.stop()'); sample.diag.network=events.slice();await cleanup();send({ok:true,sample,closed:true});return;}
        else throw Error('operation');
      }catch(e){send({ok:false,stage,reason:/^(navigation|studio_document|install|cdp_timeout|cdp_error|page_execution|origin|tab|websocket)$/.test(e.message)?e.message:e.name});break;}
    }
  }finally{if(profile && fs.existsSync(profile)){try{await cleanup();}catch{process.exitCode=1;}}}
})().catch(()=>{process.exitCode=1;});
