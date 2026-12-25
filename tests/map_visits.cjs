const assert = require('node:assert/strict');
const vm = require('node:vm');
const code = require('node:fs').readFileSync(__dirname + '/../web/assets/research-map-visits.js', 'utf8');
const base = '/synthetic-image-research-map/', path = base + 'web/';
const host = 'https://meiling-fdu.github.io';
function run({origin=host, pathname=path, search='', navigator={}, frame=false, hidden=false,
              data={count:1,start:'2020-01-01'}, fail=false}={}) {
  const calls = [], scripts = [], hooks = {}, summary = {}, time = {};
  const slot = {dataset:{}, style:{}, querySelector:s => s==='time'?time:summary};
  const document = {
    referrer:'https://example.org/private?secret#id', visibilityState:hidden?'hidden':'visible',
    prerendering:hidden, getElementById:()=>slot, querySelector:()=>null,
    addEventListener:(k,f)=>{hooks[k]=f}, removeEventListener:k=>delete hooks[k],
    createElement:()=>({dataset:{},addEventListener(k,f){this[k]=f}}),
    head:{}
  };
  const window = {};
  window.top = frame ? {} : window;
  const ctx = vm.createContext({document,window,location:{origin,pathname,search},navigator,
    URL,URLSearchParams,AbortSignal,fetch:async (url,opts)=>{
      assert.equal(url,'/assets/data/research-map-visits.json');
      assert.equal(opts.credentials,'omit');
      assert.ok(opts.signal);
      if(fail) throw new Error('Timeout');
      return {ok:true,json:async()=>data};
    }});
  document.head.append=s=>{
    scripts.push(s);
    const gc=window.goatcounter;
    assert.ok(gc.no_onload && gc.no_events);
    gc.get_data=()=>({q:'secret',s:[100,200],b:0});
    gc.count=()=>calls.push(JSON.parse(JSON.stringify(gc.get_data())));
    s.load();
  };
  vm.runInContext(code,ctx);
  vm.runInContext(code,ctx);
  if(hidden) {
    assert.equal(scripts.length,0);
    document.visibilityState='visible';
    hooks.visibilitychange();
    assert.equal(calls.length,0);
    document.prerendering=false;
    hooks.prerenderingchange();
  }
  ctx.location.search='?keyword=private';
  for(const k of ['click','auxclick','visibilitychange','popstate']) hooks[k]?.();
  return {calls,scripts,summary,time,slot};
}
for(const pathname of [base,path,base+'index.html',path+'index.html']) {
  const {calls,scripts}=run({pathname,search:'?view=papers&published_only=1',hidden:true});
  assert.deepEqual(calls,[{p:path,t:'Synthetic Image Forensics Research Map',r:'https://example.org',b:0,e:false}]);
  assert.equal(scripts.length,1);
  const [s]=scripts;
  assert.equal(s.src,'https://gc.zgo.at/count.v5.js');
  assert.equal(s.integrity,'sha384-atnOLvQb9t+jTSipvd75X2yginT4PjVbqDdlJAmxMm+wYElFmeR6EmLP5bYeoRVQ');
  assert.equal(s.referrerPolicy,'no-referrer');
  assert.equal(s.crossOrigin,'anonymous');
}
for(const opts of [{frame:true},{origin:'http://localhost'},{origin:'https://staging.invalid'},
  ...['preview','openalex'].map(v=>({search:'?dataset='+v})),
  ...['admin/','methodology.html','data/public_preview_map_data.json'].map(v=>({pathname:path+v})),
  ...[{webdriver:true},{doNotTrack:'yes'},{doNotTrack:'1'},{globalPrivacyControl:true}].map(navigator=>({navigator}))])
  assert.equal(run(opts).scripts.length,0);
const good=run({navigator:{globalPrivacyControl:true}});
const bad=[run({fail:true}),...[null,{}, {count:-1,start:'2020-01-01'}, {count:1,start:'2020-02-31'},
  {count:2**53,start:'2020-01-01'},{count:1,start:'2999-01-01'}].map(data=>run({data}))];
setImmediate(()=>{
  assert.equal(good.summary.textContent,'1 visit');
  assert.equal(good.time.textContent,'2020-01-01');
  for(const x of bad) assert.equal(x.slot.style.visibility,undefined);
});
