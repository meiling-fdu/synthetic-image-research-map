// Run with NODE_PATH pointing at Playwright. Use a fresh browser context for each pair.
const {chromium} = require('playwright');
const fs = require('node:fs'), http = require('node:http'), zlib = require('node:zlib');
const path = require('node:path');
const root = path.resolve(process.argv[2]);
const dist = process.env.LEAFLET_DIST || path.resolve(__dirname,'../web/vendor/leaflet-1.9.4');
const assets = new Map();
function asset(url) {
  if (assets.has(url)) return assets.get(url);
  let file = url.startsWith('/dist/') ? path.join(dist,path.basename(url)) : path.join(root,url);
  if (!file.startsWith(root + '/web/') && !file.startsWith(dist+'/')) return;
  if (url.startsWith('/web/admin') || url.includes('..')) return;
  if (!fs.existsSync(file) || !fs.statSync(file).isFile()) return;
  let data = fs.readFileSync(file);
  const type = path.extname(file).slice(1);
  // Replay CDN assets locally, and avoid generating traffic to the public tile service.
  if (type === 'html') data = Buffer.from(data.toString().replaceAll('https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/', '/dist/').replace('<link rel="preconnect" href="https://cdn.jsdelivr.net">',''));
  if (url.endsWith('/app.js')) data = Buffer.from(data.toString()
    .replace(/https:\/\/(?:\{s\}\.)?tile\.openstreetmap\.org/g,'/tile')
    .replace('async function loadData()',`
      for (const name of ['normalizeDatasetPayload','canonicalizePublicDataset','buildInstitutionSearchIndex',
        'configureYearRange','configureVenueFilter','initializeMap','renderRecordsForGeneration','renderResults','collectFacets','displayDataset','decodePublicRuntime']) {
        const fn = window[name];
        if (fn) window[name] = function(...args) {
          const t = performance.now();
          try { return fn.apply(this,args); } finally { stats[name]=(stats[name]||0)+performance.now()-t; }
        };
      }
      async function loadData()`)
    .replace('paperIdentity.index = new WeakMap()', 'const identityStart=performance.now(); $&')
    .replace('const canonicalized = canonicalizePublicDataset', 'stats.identity=performance.now()-identityStart; $&')
    .replace('displayPublicPreviewDate(normalizedData.metadata);', '$& const suggestionsStart=performance.now();')
    .replace('  configureYearRange();\n  configureVenueFilter();\n  enableControls();',
      '  stats.suggestions=performance.now()-suggestionsStart; $&')
    .replace('normalizedData.records = normalizedData.records.map','const normStart=performance.now(); normalizedData.records = normalizedData.records.map')
    .replace('if (config.paperUrl) {','stats.mapNormalization=performance.now()-normStart; if (config.paperUrl) {')
    .replace('normalizedPaperData.records = normalizedPaperData.records.map','const paperStart=performance.now(); normalizedPaperData.records = normalizedPaperData.records.map')
    .replace('normalizedData.paperMetadata =','stats.paperNormalization=performance.now()-paperStart; normalizedData.paperMetadata =')
    .replace('= L.map(mapElement', '= (performance.mark("mapStart"), L.map)(mapElement')
    .replace('= L.tooltip({', '= (performance.mark("mapEnd"), L.tooltip)({')
    .replace('const institutionGroups = MarkerSizeHelpers','performance.mark("markersStart"); const institutionGroups = MarkerSizeHelpers')
    .replace('fitResultsButton.disabled = visibleMarkerEntries','performance.mark("markersEnd"); fitResultsButton.disabled = visibleMarkerEntries')
    .replace(/function renderRecordsForGeneration\(.*\) \{/, '$& performance.mark("renderStart");')
    .replace('  // Count from both sources','  performance.mark("facetsStart"); // Count from both sources')
    .replace('  renderActiveFilterChips();\n  renderWorkspaceFilterContext();','  performance.mark("facetsEnd"); renderActiveFilterChips();\n  renderWorkspaceFilterContext();'));
  const entry = {type:({js:'text/javascript',css:'text/css',html:'text/html',json:'application/json'})[type] || 'image/'+type, data:zlib.gzipSync(data)};
  assets.set(url,entry);
  return entry;
}
const server = http.createServer((req,res)=>{
  let url = req.url.split('?')[0];
  if (url === '/favicon.ico') {res.writeHead(204);return res.end();}
  if (url === '/web/') url += 'index.html';
  if (url.startsWith('/tile/')) {
    res.writeHead(200,{'Content-Type':'image/png','Cache-Control':'max-age=3600'});
    return res.end(Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=','base64'));
  }
  const entry = asset(url);
  if (!entry) {res.writeHead(404);return res.end();}
  const code = req.headers['if-none-match'] ? 304 : 200;
  res.writeHead(code,{'Content-Type':entry.type+'; charset=utf-8','Content-Encoding':'gzip',ETag:'"fixture"','Cache-Control':'max-age=3600'});
  res.end(code===200 ? entry.data : undefined);
});
function observe(){
  window.stats = {cls:0,long:0,longMs:0};
  const parse=JSON.parse, read=Response.prototype.text;
  JSON.parse=function(s,...args) {
    if(typeof s!=='string'||s.length<50000) return parse(s,...args);
    const t=performance.now(), value=parse(s,...args);
    stats.parse=(stats.parse||0)+performance.now()-t;
    return value;
  };
  Response.prototype.text=async function(){
    const t=performance.now(),value=await read.call(this);
    (stats.text ||= []).push([this.url.split('/').at(-1),t,performance.now()]);
    return value;
  };
  for(const type of ['layout-shift','largest-contentful-paint','longtask']) {
    new PerformanceObserver(list=>list.getEntries().forEach(e=>{
      if(type==='layout-shift' && !e.hadRecentInput) stats.cls+=e.value;
      if(type==='largest-contentful-paint') stats.lcp=e.startTime;
      if(type==='longtask'){stats.long++;stats.longMs+=e.duration;}
    })).observe({type,buffered:true});
  }
  new MutationObserver(()=>{
    const input=document.querySelector('#keyword-filter'), list=document.querySelector('#results-list');
    if(input && !input.disabled) stats.filters ??= performance.now();
    if(list?.getAttribute('aria-busy')==='false' && list.querySelector('.result-item')) stats.ready ??= performance.now();
  }).observe(document,{subtree:true,attributes:true,attributeFilter:['aria-busy','disabled']});
}
async function measure(page,url,cdp){
  await page.goto(url,{waitUntil:'domcontentloaded'});
  await page.waitForFunction(()=>stats.ready && performance.getEntriesByName('markersEnd').length);
  await page.waitForTimeout(1200);
  const data=await page.evaluate(()=>{
    const entries=performance.getEntries().filter(e=>['navigation','resource'].includes(e.entryType) && !e.name.includes('/tile/'));
    const mark=name=>performance.getEntriesByName(name)[0]?.startTime;
    return {...stats,fcp:mark('first-contentful-paint'),map:mark('mapEnd')-mark('mapStart'),markers:mark('markersEnd')-mark('markersStart'),
      facets:mark('facetsEnd')-mark('facetsStart'),jsonEnd:Math.max(...entries.filter(e=>e.name.includes('.json')).map(e=>e.responseEnd)),
      transfer:entries.reduce((n,e)=>n+e.transferSize,0),decoded:entries.reduce((n,e)=>n+e.decodedBodySize,0)};
  });
  const resources=await page.evaluate(()=>performance.getEntriesByType('resource').filter(e=>e.name.includes('.json')).map(e=>({
    name:e.name.split('/').at(-1),start:e.startTime,ttfb:e.responseStart-e.startTime,
    end:e.responseEnd,transfer:e.transferSize,encoded:e.encodedBodySize,decoded:e.decodedBodySize
  })));
  data.resources=resources;
  data.heap=(await cdp.send('Runtime.getHeapUsage')).usedSize;
  await cdp.send('HeapProfiler.collectGarbage');
  data.startRetained=(await cdp.send('Runtime.getHeapUsage')).usedSize;
  for(const action of ['CLIP','diffusion','source attribution','University of Siena','zxq_no_match','clear','filter','sort','reset']){
    const timing=await page.evaluate(async action=>{
      const start=performance.now();
      if(action==='reset') resetButton.click();
      else if(action==='sort'||action==='filter'){
        const field=action==='sort'?sortControl:publishedOnlyFilter;
        field.value=action==='sort'?'title-asc':'published-only';
        field.dispatchEvent(new Event('change'));
      } else {
        keywordFilter.value=action==='clear'?'':action;
        keywordFilter.dispatchEvent(new Event('input'));
      }
      while(resultsList.getAttribute('aria-busy')!=='false') await new Promise(requestAnimationFrame);
      const end=performance.now(),last=name=>performance.getEntriesByName(name).at(-1)?.startTime;
      return {total:end-start,processing:end-last('renderStart'),facets:last('facetsStart')>=start ? last('facetsEnd')-last('facetsStart') : 0};
    },action);
    data[action]=timing;
  }
  data.browsedHeap=(await cdp.send('Runtime.getHeapUsage')).usedSize;
  await cdp.send('HeapProfiler.collectGarbage');
  data.retained=(await cdp.send('Runtime.getHeapUsage')).usedSize;
  // Continue the same visit through details and export, after the original
  // readiness and interaction measurements. Include all additional requests.
  data.session=await page.evaluate(async ()=>{
    const details=[];
    for(const row of currentDisplayedResults.slice(0,3)){
      const start=performance.now();
      selectPaper(paperIdentity(row));
      await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));
      if(!paperDetailsContent.querySelector('[data-copy-citation]')) throw Error('Missing detail');
      details.push(performance.now()-start);
    }
    const start=performance.now();
    const csv=buildCsv(currentDisplayedResults,PAPER_CSV_COLUMNS);
    const exportMs=performance.now()-start;
    const entries=performance.getEntries().filter(e=>['navigation','resource'].includes(e.entryType) && !e.name.includes('/tile/'));
    return {details,exportMs,csvLength:csv.length,transfer:entries.reduce((n,e)=>n+e.transferSize,0),
      json:entries.filter(e=>e.name.includes('.json')).map(e=>e.transferSize)};
  });
  return data;
}
(async()=>{
  for (const file of fs.readdirSync(root+'/web',{recursive:true})) asset('/web/'+file);
  for(const file of ['leaflet.css','leaflet.js']) asset('/dist/'+file);
  server.listen(0,'127.0.0.1');
  await new Promise(done=>server.once('listening',done));
  const browser=await chromium.launch({channel:'chrome'});
  try{
    for(const mobile of [false,true]) for(let run=0;run<Number(process.argv[3]||5);run++){
      const ctx=await browser.newContext({viewport:mobile?{width:390,height:844}:{width:1440,height:1000},isMobile:mobile,hasTouch:mobile});
      const page=await ctx.newPage();
      page.on('pageerror',console.error);
      page.on('console',m=>{if(m.type()==='error') console.error(m.text())});
      const cdp=await ctx.newCDPSession(page);
      await cdp.send('Emulation.setCPUThrottlingRate',{rate:mobile?4:1});
      await cdp.send('Network.enable');
      await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:mobile?75:25,downloadThroughput:(mobile?12:40)*125000,uploadThroughput:1250000});
      await page.addInitScript(observe);
      for (const cache of ['cold','warm']){
        const stats=await measure(page,'http://127.0.0.1:'+server.address().port+'/web/',cdp);
        // Isolate UTF-8 cost after both visits. This replay excludes fetch and
        // decompression, and never warms the browser before a measured visit.
        if(cache==='warm') stats.utf8=await page.evaluate(async ()=>{
          const urls=performance.getEntriesByType('resource').filter(e=>e.name.includes('.json')).map(e=>e.name);
          const bytes=await Promise.all(urls.map(async url=>(await fetch(url)).arrayBuffer()));
          const decoder=new TextDecoder(), start=performance.now();
          const chars=bytes.reduce((n,b)=>n+decoder.decode(b).length,0);
          return {ms:performance.now()-start,chars};
        });
        console.log(JSON.stringify({chrome:browser.version(),mobile,run,cache,...stats}));
      }
      await ctx.close();
    }
  }finally{await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exit(1)});
