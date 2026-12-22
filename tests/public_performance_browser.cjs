// node tests/public_performance_browser.cjs /path/to/baseline /path/to/staged-site
// All responses are replayed locally, including simulated tile and resource failures.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const [baseline, staged] = process.argv.slice(2).map(p => path.resolve(p));
const url = "http://localhost/web/";
const tile = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=", "base64");
const ready = page => page.waitForFunction(() =>
  !document.querySelector("#keyword-filter")?.disabled &&
  document.querySelector("#results-list")?.getAttribute("aria-busy") === "false");
const generated = fs.readdirSync(path.join(staged, "web/runtime"));
assert.equal(generated.length, 1);
const runtime = "/web/runtime/" + generated[0];
const queries = [
  "", "keyword=CLIP", "keyword=diffusion", "keyword=source+attribution",
  "keyword=University+of+Siena", "keyword=zxq_no_match",
  "tasks=detection,localization&image_scopes=fully_generated&sort=title-asc",
  "published_only=1&country=China&institution_type=university&sort=year-asc",
  "institution_type=company&country=Italy&view=institutions",
  "year_start=2022&year_end=2025&publication_type=conference&version=has-arxiv",
  "research_types=benchmark,dataset&sort=venue-asc",
  "tasks=source_attribution&view=institutions&sort=title-desc",
  "keyword=diffusion&version=no-arxiv&published_only=1",
  "venue=venue:cvpr&view=institutions&year_start=2024",
  "keyword=University+of+Siena&country=Italy&institution_type=university",
];
// Fixed seed keeps every random intersection reproducible.
let seed = 1847;
function pick(values) {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return values[seed % values.length];
}
for (let i = 0; i < 48; i++) {
  const params = new URLSearchParams();
  for (const [name, choices] of Object.entries({
    tasks: ["detection", "source_attribution,localization", "detection,localization"],
    year_start: ["2019", "2023", "2025"], country: ["China", "Italy", "United States"],
    institution_type: ["company", "university"], keyword: ["CLIP", "image", "diffusion"],
    published_only: ["1"], version: ["has-arxiv", "no-arxiv"],
    research_types: ["method", "benchmark,dataset"], image_scopes: ["fully_generated", "deepfake"],
  })) if (pick([0, 0, 1]) === 1) params.set(name, pick(choices));
  params.set("sort", pick(["title-asc", "year-asc", "venue-asc", "title-desc", "year-desc"]));
  params.set("view", pick(["papers", "institutions", "papers"]));
  queries.push(params.toString());
}

async function compareCorpus(before, after) {
  // Canonicalize object keys only, retaining all values, array order and absent keys.
  const capture = page => page.evaluate(async () => {
    const hash = async value => {
      const text = JSON.stringify(value, (key, item) =>
        item && typeof item === "object" && !Array.isArray(item)
          ? Object.fromEntries(Object.keys(item).sort().map(k => [k, item[k]])) : item);
      const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
      return Array.from(new Uint8Array(bytes));
    };
    return {
      sizes: [paperRecords.length, records.length, paperRecords.filter(isFormallyPublished).length],
      papers: await hash(paperRecords), relationships: await hash(records),
      details: await hash(paperRecords.map(paper => [
        paperIdentity(paper), paperCitation(paper),
        paperDetailsHtml(paper, (mapRecordsByPaperIdentity.get(paperIdentity(paper)) || []).map(record => ({record}))),
      ])),
      institutions: await hash([...institutionFilterIndexes().search].map(([k, v]) => [k, [...v]])),
      text: await hash([...paperRecords, ...records].map(recordSearchText)),
    };
  });
  const expected = await capture(before);
  const source = JSON.parse(fs.readFileSync(path.join(staged, "web/data/public_preview_map_data.json")));
  assert.deepEqual(expected.sizes, [710, source.records.length, 587]);
  const actual = await capture(after);
  for (const key of Object.keys(expected)) assert.deepEqual(actual[key], expected[key], key);
  console.log("Exact normalized papers, map rows, detail HTML, citations, aliases and search text", actual.sizes);
  const extra = await before.evaluate(() => {
    const term = paperRecords.flatMap(r => (r.abstract || "").match(/[a-z]{11,}/gi) || [])
      .find(w => !paperRecords.some(p => recordTitle(p).toLowerCase().includes(w.toLowerCase())));
    const fallback = paperRecords.find(r => !r.has_map_location);
    return [term, institutionAliases[0].alias_name, "Indiana University", "Jinan University",
      recordAuthors(paperRecords[0])[0], recordTitle(fallback), paperRecords.find(p => p.doi).doi];
  });
  assert(extra.every(Boolean));
  queries.push(...extra.map(keyword => new URLSearchParams({keyword}).toString()));
}
async function snapshot(page, query) {
  await page.evaluate(search => {
    history.replaceState(null, "", "?" + search);
    restoreViewStateFromLocation();
  }, query);
  await ready(page);
  const {csv, ...result} = await page.evaluate(() => ({
    ids: currentDisplayedResults.map(row => [paperIdentity(row), row.id, row.location_id]),
    map: currentFilteredRecords.map(row => [paperIdentity(row), markerInstitutionIdentity(row)]),
    markers: visibleMarkerEntries.map(e => [e.institutionKey, e.paperCount, e.taskKey, e.taskBreakdown,
      e.marker.getLatLng().lat, e.marker.getLatLng().lng, e.marker.getRadius(), e.marker.options.fillColor,
      e.marker.options.color, e.marker.options.fillOpacity]),
    facets: [taskFilter, imageScopeFilter, entryTypeFilter, publishedOnlyFilter, venueFilter,
      venueTypeFilter, countryFilter, institutionTypeFilter, preprintFilter].map(control =>
      [...control.options].map(option => [option.value, option.text, option.selected])),
    csv: buildCsv(currentDisplayedResults, resultsView === "papers" ? PAPER_CSV_COLUMNS : INSTITUTION_CSV_COLUMNS),
    search: location.search,
  }));
  result.csvDigest = createHash("sha256").update(csv).digest("hex");
  return result;
}

(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const errors = [];
    async function open(root, fault = "", target = url) {
      const page = await browser.newPage({viewport: {width: 1440, height: 1000}});
      const counts = new Map();
      let inject = fault;
      let allowTiles;
      const tileGate = new Promise(resolve => { allowTiles = resolve; });
      page.on("pageerror", error => errors.push(error.message));
      page.on("console", message => {
        if (message.type() === "error" && !fault) errors.push(message.text());
      });
      page.on("requestfailed", request => { if (!fault) errors.push(request.url()); });
      await page.route("**/*", async route => {
        const {hostname, pathname} = new URL(route.request().url());
        counts.set(pathname, (counts.get(pathname) || 0) + 1);
        if (hostname.endsWith("tile.openstreetmap.org")) {
          // Real tile servers reject fractional zoom levels, even on retries.
          if (!/^\/\d+\/\d+\/\d+\.png$/.test(pathname)) errors.push(pathname);
          if (inject === "pending") await tileGate;
          if (inject === "tiles") return route.abort();
          return route.fulfill({contentType: "image/png", body: tile});
        }
        const future = JSON.stringify({schema: 2});
        if (inject === "schema" && pathname === "/") {
          // Valid SRI for a future schema exercises decoding, independently of corruption.
          const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
          const integrity = "sha256-" + createHash("sha256").update(future).digest("base64");
          return route.fulfill({contentType: "text/html",
            body: html.replace(/"integrity":"[^"]+"/, '"integrity":"' + integrity + '"')});
        }
        if (pathname === runtime) {
          if (inject === "schema") return route.fulfill({contentType: "application/json", body: future});
          if (["missing","transition"].includes(inject)) return route.fulfill({status:404});
          if (inject === "interrupt") return route.abort("connectionreset");
          if (inject === "wrong") return route.fulfill({json:{schema:2}});
        }
        if (inject === "transition" && pathname.endsWith("papers.json")) {
          return route.fulfill({json:{records:[{paper_id:"wrong-release"}]}});
        }
        if (inject.endsWith(".json") && pathname === runtime) return route.abort();
        if (inject && pathname.endsWith(inject)) return route.abort();
        if (inject === "slow" && pathname.endsWith("/leaflet.js")) {
          await new Promise(resolve => setTimeout(resolve, 2200));
        }
        if (inject === "slow" && pathname.endsWith(".json")) {
          await new Promise(resolve => setTimeout(resolve, 500));
        }
        if (hostname === "cdn.jsdelivr.net" && root === baseline) {
          return route.fulfill({path: path.join(staged, "web/vendor/leaflet-1.9.4", path.basename(pathname))});
        }
        assert.equal(hostname, "localhost");
        if (pathname === "/favicon.ico") return route.fulfill({status: 204});
        const file = path.join(root, pathname, pathname.endsWith("/") ? "index.html" : "");
        assert(file.startsWith(root + "/") && fs.existsSync(file), pathname);
        return route.fulfill({path: file});
      });
      await page.goto(target, {waitUntil: "domcontentloaded"});
      return {page, counts, allowTiles, recover: () => { inject = ""; }};
    }
    const original = (await open(baseline)).page;
    const {page, counts} = await open(staged);
    await Promise.all([ready(page), ready(original)]);
    await compareCorpus(original, page);
    for (const query of queries) {
      const expected = await snapshot(original, query);
      const actual = await snapshot(page, query);
      for (const key of Object.keys(expected)) assert.deepEqual(actual[key], expected[key], query + " " + key);
      console.log(query || "all", actual.ids.length);
    }
    await original.close();
    await snapshot(page, "");
    assert.equal(await page.evaluate(() => {
      const before = visibleMarkerEntries.map(entry => entry.marker.getElement());
      sortControl.value = "title-asc";
      sortControl.dispatchEvent(new Event("change"));
      return before.every((element,i) => visibleMarkerEntries[i].marker.getElement() === element);
    }), true);
    await ready(page);
    for (const width of [375,390,430,768,1024,1440,1920]) {
      await page.setViewportSize({width, height: width < 800 ? 844 : 1000});
      await page.waitForTimeout(300);
      await ready(page);
      assert(await page.evaluate(() => {
        const attribution = document.querySelector("#map .leaflet-control-attribution a[href*='openstreetmap']");
        const rect = attribution.getBoundingClientRect(), bounds = mapElement.getBoundingClientRect();
        return document.documentElement.scrollWidth <= innerWidth + 1 && rect.width > 0 &&
          rect.right <= bounds.right + 1 && rect.bottom <= bounds.bottom + 1 &&
          resultsList.querySelector(".result-item").getBoundingClientRect().width > 0;
      }), "layout " + width);
    }
    await page.setViewportSize({width:1440,height:1000});
    const input = page.locator("#keyword-filter");
    await input.fill("CLI");
    await input.fill("CLIP");
    await page.evaluate(() => {
      keywordFilter.dispatchEvent(new CompositionEvent("compositionstart"));
      keywordFilter.value = "diff";
      keywordFilter.dispatchEvent(new InputEvent("input", {isComposing:true}));
    });
    await page.waitForTimeout(240);
    assert(!new URL(page.url()).searchParams.has("keyword"));
    await page.evaluate(() => {
      keywordFilter.value = "diffusion";
      keywordFilter.dispatchEvent(new CompositionEvent("compositionend"));
    });
    await ready(page);
    assert.equal(new URL(page.url()).searchParams.get("keyword"), "diffusion");
    await page.goBack();
    await ready(page);
    assert(!new URL(page.url()).searchParams.has("keyword"));
    await input.fill("CLIP");
    await page.evaluate(() => resetButton.click());
    await page.waitForTimeout(250);
    await ready(page);
    assert.equal(await page.evaluate(() => currentDisplayedResults.length), 710);
    assert.equal(counts.get(runtime), 1);
    assert(![...counts.keys()].some(name => name.startsWith("/web/data/")));
    const unmapped = await page.evaluate(() => paperIdentity(paperRecords.find(p => !p.has_map_location)));
    await page.goto("http://localhost/?paper="+encodeURIComponent(unmapped)+"#paper-results");
    await ready(page);
    assert.equal(new URL(page.url()).pathname, "/");
    assert.equal(new URL(page.url()).hash, "#paper-results");
    assert.equal(await page.evaluate(() => interactionState.selectedPaperId), unmapped);
    await page.evaluate(() => {
      for (const record of paperRecords.slice(0,4)) selectPaper(paperIdentity(record));
    });
    await page.waitForTimeout(200);
    assert(await page.evaluate(() => interactionState.selectedPaperId===paperIdentity(paperRecords[3])));
    assert(await page.evaluate(async () => {
      let copied;
      Object.defineProperty(navigator, "clipboard", {value: {writeText: text => { copied = text; }}});
      const button = paperDetailsContent.querySelector("[data-copy-citation]");
      await copyPaperCitation(button);
      return copied === paperCitation(paperRecords[3]) && button.textContent === "Copied";
    }));
    assert.equal(counts.get(runtime), 2);
    assert(![...counts.keys()].some(name => name.startsWith("/web/data/")));
    assert(await page.evaluate(() => {
      try { decodePublicRuntime({schema: -1}); } catch { return true; }
      return false;
    }));
    await page.close();
    // Readiness and marker interaction cannot require a successful tile response.
    const blocked = await open(staged, "pending", url + "?dataset=preview");
    await ready(blocked.page);
    await blocked.page.waitForFunction(() => visibleMarkerEntries[0]?.marker?.getElement());
    assert.equal(await blocked.page.evaluate(() => currentDisplayedResults.length), 710);
    assert.equal(await blocked.page.locator(".leaflet-tile-loaded").count(), 0);
    const marker = blocked.page.locator("#map .leaflet-interactive[role=button]").first();
    await marker.press("Enter");
    const markerUrl = new URL(blocked.page.url());
    assert(markerUrl.searchParams.has("marker"));
    blocked.allowTiles();
    await blocked.page.waitForLoadState("load");
    await blocked.page.goto("http://localhost/" + markerUrl.search + "#research-map");
    await ready(blocked.page);
    assert.equal(await blocked.page.evaluate(() => interactionState.pinnedMapMarkerId),
      markerUrl.searchParams.get("marker"));
    assert.equal(new URL(blocked.page.url()).hash, "#research-map");
    await blocked.page.close();
    console.log("pending tiles and marker deep link passed");
    for (const fault of ["leaflet.js","leaflet.css","tiles","slow","papers.json","map_data.json","missing","interrupt","wrong","schema","transition"]) {
      const {page, recover, counts} = await open(staged, fault, "http://localhost/?keyword=CLIP&view=papers");
      if (["missing","interrupt","wrong","schema"].includes(fault)) {
        await ready(page);
        assert.equal(await page.evaluate(() => currentDisplayedResults.length),71);
        for (const part of ["map_data","papers"]) assert.equal(counts.get("/web/data/public_preview_"+part+".json"),1);
      } else if (fault.endsWith(".json") || fault === "transition") {
        await page.getByText("Data unavailable", {exact:true}).waitFor();
        assert(await page.locator("#results-loading").isHidden());
        assert(await page.locator("#results-empty").isVisible());
        assert.equal(await page.evaluate(() => currentDisplayedResults.length), 0);
        recover();
        await page.getByRole("button",{name:"Retry loading papers"}).click();
        await ready(page);
        assert.equal(await page.evaluate(() => currentDisplayedResults.length),71);
      } else {
        await ready(page);
        assert.equal(new URL(page.url()).searchParams.get("keyword"), "CLIP");
        if (fault === "slow") assert(await page.evaluate(() => !window.L));
        else await page.locator("#map-warning").waitFor();
        await page.locator("#keyword-filter").fill("diffusion");
        await ready(page);
        const download = page.waitForEvent("download");
        await page.evaluate(() => exportCsvButton.click());
        assert(fs.statSync(await (await download).path()).size > 100);
        await page.evaluate(() => selectPaper(paperIdentity(currentDisplayedResults[0])));
        assert(await page.evaluate(() => interactionState.detailMode === "paper"));
        if (fault === "tiles") {
          await page.evaluate(() => { map.setZoom(3.5, {animate: false}); });
          await page.waitForFunction(() => !tiles.isLoading());
        }
        recover();
        if (fault !== "slow") await page.locator("#map-warning button").click();
        await page.waitForFunction(() => visibleMarkerEntries[0]?.marker?.getElement());
        await page.locator("#map-warning").waitFor({state:"hidden"});
        if (fault === "tiles") {
          await page.waitForFunction(() => document.querySelector(".leaflet-tile-loaded") && !tiles.isLoading());
          assert.equal(await page.evaluate(() => map.getZoom()), 3.5);
          assert.equal(await page.locator(".leaflet-control-attribution a[href*='openstreetmap']").count(), 1);
          assert.deepEqual(errors, []);
        }
        assert.equal(counts.get(runtime),1);
      }
      await page.close();
      console.log(fault, "passed");
    }
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
})().catch(error => {console.error(error.message, error.stack?.split("\n").slice(-4)); process.exitCode = 1;});
