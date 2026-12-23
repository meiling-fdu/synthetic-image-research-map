// Run with Node and Playwright against the locally staged Pages output.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const site = path.resolve(process.argv[2]);
const root = "http://localhost/synthetic-image-research-map/web/";
const paris = "id:institution:6688d0d34a3ee58b";
const uae = "id:institution:271362b3e1310a1c";
const french = "id:institution:e0677ab73955e8f3";

async function check(browser, mobile) {
  const page = await browser.newPage({
    viewport: mobile ? {width: 390, height: 844} : {width: 1440, height: 1000},
    isMobile: mobile, hasTouch: mobile,
  });
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.route("**/*", route => {
    const url = new URL(route.request().url());
    if (url.hostname === "tile.openstreetmap.org" || url.pathname === "/favicon.ico") {
      return route.fulfill({status: 204});
    }
    assert(url.href.startsWith(root));
    const name = url.pathname.replace("/synthetic-image-research-map/", "");
    return route.fulfill({path: path.join(site, name, name.endsWith("/") ? "index.html" : "")});
  });
  async function visit(params) {
    if (mobile) params.dataset = "preview";
    await page.goto(root + "?" + new URLSearchParams(params));
    await page.waitForFunction(() => document.querySelector("#results-list")
      .getAttribute("aria-busy") === "false" && !keywordFilter.disabled && window.L);
    return page.evaluate(() => ({
      id: activeInstitutionFilter?.identity,
      count: currentFilteredPaperRecords.length,
      marker: interactionState.pinnedMapMarkerId,
      sites: visibleMarkerEntries.map(entry => entry.institutionKey),
      overflow: document.documentElement.scrollWidth > innerWidth,
    }));
  }
  async function download() {
    const pending = page.waitForEvent("download");
    await page.evaluate(() => exportCsvButton.click());
    return fs.readFileSync(await (await pending).path(), "utf8");
  }
  async function suggestions(text) {
    if (mobile) await page.locator("#mobile-filters-trigger").click();
    await page.locator("#keyword-filter").fill(text);
    return page.locator('#keyword-suggestions [aria-label="Institutions"] [role=option]').allTextContents();
  }
  for (const institution of [paris, paris.slice(3), french]) {
    const result = await visit({institution});
    assert.equal(result.id, paris);
    assert.equal(result.count, 0);
    assert.deepEqual(result.sites, []);
    assert(!result.overflow);
  }
  assert.equal((await visit({keyword: "Sorbonne Université"})).count, 0);
  assert.equal((await visit({keyword: "Sorbonne"})).count, 6);
  assert.deepEqual(await suggestions("Sorbonne University"),
    ["Sorbonne University", "Sorbonne University Abu Dhabi"]);
  await page.locator('#keyword-suggestions [aria-label="Institutions"] [role=option]').first().click();
  await page.waitForFunction(() => activeInstitutionFilter && currentFilteredPaperRecords.length === 0);
  assert.equal(await page.evaluate(() => activeInstitutionFilter.identity), paris);
  const selected = await visit({institution: uae, country: "United Arab Emirates", view: "institutions"});
  assert.equal(selected.count, 6);
  assert(!selected.overflow);
  const marker = selected.sites.find(site => site.startsWith(uae + "||"));
  assert(marker);
  assert.match(await download(), /Sorbonne University Abu Dhabi/);
  assert.equal((await visit({marker})).marker, marker);
  assert.equal((await visit({institution: uae, country: "France"})).count, 0);
  const kolkata = "id:institution:f7126dbda09b4f9a";
  const noida = "id:institution:b3a1d9f3d7027ec1";
  const legacy = kolkata + "||coordinates:28.58,77.33";
  const newTownSite = kolkata + "||location:location:09b6c14fe356ea7bb956";
  const noidaSite = noida + "||location:location:12924e8f59dd75c4822b";
  assert.equal((await visit({keyword: "Amity University"})).count, 4);
  assert.deepEqual(await suggestions("Amity"),
    ["Amity University Kolkata", "Amity University Uttar Pradesh"]);
  for (const [institution, marker, count, name] of [
    [kolkata, newTownSite, 1, "Kolkata"], [noida, noidaSite, 3, "Uttar Pradesh"],
  ]) {
    const result = await visit({institution, country: "India"});
    assert.equal(result.count, count);
    assert(result.sites.includes(marker));
    assert(!result.overflow);
    assert.equal((await visit({marker, institution})).marker, marker);
    await visit({institution, view: "institutions"});
    const csv = await download();
    assert(csv.includes("Amity University " + name));
    assert(!csv.includes("Amity University " + (count === 1 ? "Uttar Pradesh" : "Kolkata")));
  }
  const migrated = await visit({marker: legacy, institution: kolkata});
  assert.equal(migrated.id, noida);
  assert.equal(migrated.marker, noidaSite);
  assert.equal(migrated.count, 3);
  assert.equal((await visit({marker: legacy})).marker, noidaSite);
  assert.deepEqual(errors, []);
  await page.close();
  console.log(mobile ? "Mobile passed" : "Desktop passed");
}

(async () => {
  const browser = await chromium.launch({channel: "chrome"});
  try {
    for (const mobile of [false, true]) await check(browser, mobile);
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
