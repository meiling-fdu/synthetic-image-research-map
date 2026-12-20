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
async function snapshot(page, query) {
  await page.evaluate(search => {
    history.replaceState(null, "", "?" + search);
    restoreViewStateFromLocation();
  }, query);
  await ready(page);
  const {csv, ...result} = await page.evaluate(() => ({
    ids: currentDisplayedResults.map(row => [paperIdentity(row), row.id, row.location_id]),
    map: currentFilteredRecords.map(row => [paperIdentity(row), markerInstitutionIdentity(row)]),
    markers: visibleMarkerEntries.map(e => [e.institutionKey, e.paperCount, e.taskKey, e.taskBreakdown]),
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
      page.on("pageerror", error => errors.push(error.message));
      page.on("console", message => {
        if (message.type() === "error" && !fault) errors.push(message.text());
      });
      page.on("requestfailed", request => { if (!fault) errors.push(request.url()); });
      await page.route("**/*", async route => {
        const {hostname, pathname} = new URL(route.request().url());
        counts.set(pathname, (counts.get(pathname) || 0) + 1);
        if (hostname.endsWith("tile.openstreetmap.org")) {
          if (inject === "tiles") return route.abort();
          return route.fulfill({contentType: "image/png", body: tile});
        }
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
      return {page, counts, recover: () => { inject = ""; }};
    }
    const original = (await open(baseline)).page;
    const {page, counts} = await open(staged);
    await Promise.all([ready(page), ready(original)]);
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
    for (const file of ["map_data","papers"]) assert.equal(counts.get("/web/data/public_preview_"+file+".json"), 1);
    await page.close();
    for (const fault of ["leaflet.js","leaflet.css","tiles","slow","papers.json","map_data.json"]) {
      const {page, recover, counts} = await open(staged, fault, "http://localhost/?keyword=CLIP&view=papers");
      if (fault.endsWith(".json")) {
        await page.getByText("Data unavailable", {exact:true}).waitFor();
        assert(await page.locator("#results-loading").isHidden());
        assert(await page.locator("#results-empty").isVisible());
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
        recover();
        if (fault !== "slow") await page.locator("#map-warning button").click();
        await page.waitForFunction(() => visibleMarkerEntries[0]?.marker?.getElement());
        await page.locator("#map-warning").waitFor({state:"hidden"});
        assert.equal(counts.get("/web/data/public_preview_papers.json"),1);
      }
      await page.close();
      console.log(fault, "passed");
    }
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
})().catch(error => {console.error(error.message, error.stack?.split("\n").slice(-4)); process.exitCode = 1;});
