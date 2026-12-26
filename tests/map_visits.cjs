// Offline only. Supply the pinned count.v5.js as argv[2] to exercise its actual encoder.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const code = fs.readFileSync(__dirname + '/../web/assets/research-map-visits.js', 'utf8');
const base = '/synthetic-image-research-map/', path = base + 'web';
const host = 'https://meiling-fdu.github.io';
const sri = 'sha384-atnOLvQb9t+jTSipvd75X2yginT4PjVbqDdlJAmxMm+wYElFmeR6EmLP5bYeoRVQ';
const vendor = process.argv[2] && fs.readFileSync(process.argv[2], 'utf8');
if (vendor) assert.equal('sha384-' + require('node:crypto').createHash('sha384').update(vendor).digest('base64'), sri);

function run({origin=host, pathname=path+'/', search='', navigator={}, frame=false, hidden=false,
              referrer='', skip=false, data={count:1,start:'2020-01-01'}, status=200, fail=false}={}) {
  const calls = [], scripts = [], hooks = {}, value = {textContent:'—'}, note = {}, fetches = [];
  const slot = {hidden:true,dataset:{},querySelector:s=>s==='#map-views-value'?value:s==='button'?{addEventListener(){}}:note};
  const document = {
    referrer, visibilityState:hidden?'hidden':'visible', prerendering:hidden,
    getElementById:()=>slot, querySelector:s=>s.includes('data-goatcounter')?scripts[0]:null,
    addEventListener:(k,f)=>{hooks[k]=f}, removeEventListener:k=>delete hooks[k],
    createElement:()=>({dataset:{},addEventListener(k,f){this[k]=f}}), head:{}
  };
  const location = new URL(origin + pathname + search + '#private');
  navigator.sendBeacon = url=>{calls.push(new URL(url));return true};
  const ctx = vm.createContext({document,location,navigator,URL,URLSearchParams,AbortSignal,
    screen:{width:1234,height:678},localStorage:{getItem:key=>key==='skipgc'&&skip?'t':null},
    fetch:async (url,opts)=>{
      fetches.push(url);
      assert.equal(url,'/assets/data/research-map-visits.json');
      assert.equal(opts.credentials,'omit');
      assert.equal(opts.referrerPolicy,'no-referrer');
      assert.ok(opts.signal);
      if(fail) throw new Error('Timeout');
      return {ok:status===200,json:async()=>data};
    }});
  ctx.window=ctx.parent=ctx;
  ctx.top=frame?{}:ctx;
  document.head.append=s=>{
    scripts.push(s);
    const gc=ctx.goatcounter;
    assert.ok(gc.no_onload && gc.no_events);
    if(vendor) vm.runInContext(vendor,ctx);
    else {
      gc.get_data=()=>({q:'secret',s:[100,200],b:0});
      gc.count=()=>{
        if(skip) return;
        const payload=gc.get_data();
        assert.equal(payload.e,false);
        const params=new URLSearchParams(Object.entries(payload).filter(([,v])=>v!==false && v!==''));
        navigator.sendBeacon(s.dataset.goatcounter+'?'+params);
      };
    }
    s.load();
  };
  vm.runInContext(code,ctx);
  vm.runInContext(code,ctx);
  if(hidden && hooks.visibilitychange) {
    assert.equal(scripts.length,0);
    document.visibilityState='visible';
    hooks.visibilitychange();
    assert.equal(calls.length,0);
    document.prerendering=false;
    hooks.prerenderingchange();
  }
  location.search='?keyword=private';
  for(const k of ['click','auxclick','visibilitychange','popstate','visibilitychange','hashchange']) hooks[k]?.();
  return {calls,scripts,value,note,slot,fetches};
}
let captured=0;
for(const pathname of [base,path+'/',base+'index.html',path+'/index.html']) {
  for(const referrer of ['',host+'/', 'https://github.com/example/repo','https://google.com/search?q=private',
                         'https://bing.com/search?q=private','https://share.example/private#id']) {
    for(const search of ['','?dataset=preview&view=papers','?view=papers&published_only=1','?paper=private&utm_source=private&keyword=secret']) {
      for(let load=0;load<2;load++) {
        const {calls,scripts,slot,fetches}=run({pathname,search,referrer,hidden:load===0});
        assert.equal(slot.hidden,false);
        assert.equal(fetches.length,1);
        assert.equal(calls.length,1);
        assert.equal(scripts.length,1);
        const [s]=scripts;
        assert.equal(s.src,'https://gc.zgo.at/count.v5.js');
        assert.equal(s.integrity,sri);
        assert.equal(s.referrerPolicy,'no-referrer');
        assert.equal(s.crossOrigin,'anonymous');
        const [url]=calls, q=url.searchParams;
        assert.equal(url.origin+url.pathname,'https://meilinger.goatcounter.com/count');
        assert.equal(q.get('p'),path);
        assert.equal(q.get('ns'),'true');
        assert.equal(q.get('b'),'0');
        assert.equal(q.get('t'),'Synthetic Image Forensics Research Map');
        const external=referrer && !referrer.startsWith(host) ? new URL(referrer).origin : null;
        assert.equal(q.get('r'),external);
        assert.deepEqual([...q.keys()].sort(),['b','ns','p','t',...(external?['r']:[]),...(vendor?['rnd']:[])].sort());
        assert.equal(url.hash,'');
        captured++;
      }
    }
  }
}
for(const opts of [{origin:'http://localhost'},{origin:'http://127.0.0.1'},{origin:'https://staging.invalid'},
  ...['openalex','OPENALEX','preview&dataset=openalex'].map(v=>({search:'?dataset='+v})),
  ...['admin/','methodology.html','data/public_preview_map_data.json'].map(v=>({pathname:path+'/'+v}))]) {
  const result=run(opts);
  assert.equal(result.scripts.length,0);
  assert.equal(result.fetches.length,0);
  assert.equal(result.slot.hidden,true);
}
for(const opts of [{frame:true},
  ...[{webdriver:true},{userAgent:'Googlebot/2.1'},{doNotTrack:'yes'},{doNotTrack:'1'},{globalPrivacyControl:true}].map(navigator=>({navigator}))])
  assert.equal(run(opts).scripts.length,0);
assert.equal(run({skip:true}).calls.length,0);
const good=[0,1,999,1000,1286,12345,123456,1234567,12345678,Number.MAX_SAFE_INTEGER].map(count=>
  [count,run({navigator:{globalPrivacyControl:true},data:{count,start:'2020-01-01'}})]);
const bad=[run({fail:true}),run({status:404}),...[null,{}, {count:-1,start:'2020-01-01'}, {count:1,start:'2020-02-31'},
  {count:1,start:'2020-01-01',extra:true},{count:'1',start:'2020-01-01'},
  {count:2**53,start:'2020-01-01'},{count:1,start:'2999-01-01'}].map(data=>run({data}))];
setImmediate(()=>{
  for(const [count,entry] of good) {
    assert.equal(entry.value.textContent,count.toLocaleString('en-US'));
    assert.match(entry.note.textContent,/January 1, 2020/);
    assert.match(entry.note.textContent,/including repeat loads; not unique people or session-deduplicated visits/);
  }
  for(const x of bad) assert.equal(x.value.textContent,'—');
  console.log(captured, vendor?'SRI-verified v5 URLs':'offline protocol fixtures','passed');
});
