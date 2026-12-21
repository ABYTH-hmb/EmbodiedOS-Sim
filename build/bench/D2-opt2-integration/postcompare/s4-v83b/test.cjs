
const assert=require('node:assert/strict'), fs=require('node:fs');
const src=fs.readFileSync(process.argv[2],'utf8');
const observe=Function(src.slice(src.indexOf('const events='),src.indexOf('const send ='))+';return {observe,events}')();
observe.observe({method:'Log.entryAdded',params:{entry:{source:'network',level:'error',url:'https://discard/simulation/snapshot?redacted',text:'discard net::ERR_CONNECTION_RESET',timestamp:45}}});
assert.deepEqual(observe.events,[{type:'snapshot',code:'net::ERR_CONNECTION_RESET',timeMs:45}]);
const install=Function(src.slice(src.indexOf('function install('),src.indexOf('async function init('))+'; return install')();
global.window={};let timers=[],seen=[];
global.setTimeout=(fn,ms)=>{timers.push(ms);return 0};
global.fetch=async path=>{
 seen.push(path);
 if(path.endsWith('/simulation/snapshot')) throw new TypeError('discard');
 if(path.endsWith('/devices/snapshot')) return {ok:true,status:200,json:async()=>{throw new SyntaxError('discard')}};
 return {ok:true,status:200,body:{getReader(){return {read:async()=>{throw new TypeError('discard')}}}}};
};
install({project:'demo',scene:'demo',robot:'demo'});
setImmediate(()=>{
 const x=window.__embodiedBench.sample();assert.equal(seen.length,3);
 assert.deepEqual(timers.sort(),[1000,1000,250]);
 assert.deepEqual(x.errors,{snapshot_TypeError:1,status_SyntaxError:1,glb_TypeError:1});
 assert.deepEqual(x.diag.failures.map(r=>[r.type,r.phase,r.status,r.encodingError]),
  [['snapshot','fetch',0,false],['status','body',200,true],['glb','body',200,false]]);
 assert(!JSON.stringify(x).includes('discard'));
 console.log('phase/identity/log filtering, no retry, three intervals OK');
});
