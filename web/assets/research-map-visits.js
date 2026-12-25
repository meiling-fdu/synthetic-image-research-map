// The default public_preview files are production data. Only explicit modes opt out.
(() => {
  const base = '/synthetic-image-research-map/';
  const path = base + 'web';
  const slot = document.getElementById('map-visits');
  if (!slot || slot.dataset.ready) return;
  slot.dataset.ready = 'true';
  const label = slot.querySelector('button');
  label.addEventListener('click', () => label.focus());
  label.addEventListener('focus', () => slot.classList.remove('dismissed'));
  label.addEventListener('mouseenter', () => slot.classList.remove('dismissed'));
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') slot.classList.add('dismissed');
  });

  // The aggregate is independent of tracking consent. Never track a local preview.
  const production = location.origin === 'https://meiling-fdu.github.io';
  if ((!production && !['localhost', '127.0.0.1'].includes(location.hostname)) ||
      ![base, base + 'index.html', path + '/', path + '/index.html'].includes(location.pathname) ||
      new URLSearchParams(location.search).getAll('dataset').some(v => /^(preview|openalex)$/i.test(v))) return;
  async function display() {
    const response = await fetch('/assets/data/research-map-visits.json', {
      credentials: 'omit', redirect: 'error', referrerPolicy: 'no-referrer',
      signal: AbortSignal.timeout(4000), priority: 'low'
    });
    if (!response.ok) return;
    const data = await response.json();
    if (!Number.isSafeInteger(data?.count) || data.count < 0 || Object.keys(data).length !== 2 ||
        typeof data.start !== 'string' || !/^\d{4}-\d\d-\d\d$/.test(data.start) ||
        data.start.startsWith('0000')) return;
    const start = new Date(data.start + 'T00:00:00Z');
    if (!Number.isFinite(+start) || start > Date.now() || start.toISOString().slice(0, 10) !== data.start) return;
    const date = start.toLocaleDateString('en-US', {
      month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC'
    });
    slot.querySelector('[role="tooltip"]').textContent =
      'Cumulative page views of this research map since ' + date +
      '. Updated periodically. Filters do not change this total.';
    slot.querySelector('dd').textContent = data.count.toLocaleString('en-US');
  }
  display().catch(() => {});
  if (!production) return;

  function eligible() {
    return window.top === window && !navigator.webdriver &&
      !/bot\b|crawler|spider|headlesschrome|slurp/i.test(navigator.userAgent || '') && !navigator.globalPrivacyControl &&
      ![navigator.doNotTrack, window.doNotTrack].some(v => /^(1|yes)$/i.test(v));
  }
  function source() {
    try {
      const url = new URL(document.referrer);
      if (['http:', 'https:'].includes(url.protocol) && url.origin !== location.origin) return url.origin;
    } catch { /* Direct visit. */ }
    return '';
  }
  function whenVisible(fn) {
    function check() {
      if (document.visibilityState !== 'visible' || document.prerendering) return;
      document.removeEventListener('visibilitychange', check);
      document.removeEventListener('prerenderingchange', check);
      if (eligible()) fn();
    }
    document.addEventListener('visibilitychange', check);
    document.addEventListener('prerenderingchange', check);
    check();
  }
  if (!eligible()) return;
  whenVisible(() => {
    if (window.goatcounter || document.querySelector('script[data-goatcounter]')) return;
    window.goatcounter = { no_onload: true, no_events: true };
    const script = document.createElement('script');
    script.async = true;
    script.crossOrigin = 'anonymous';
    script.referrerPolicy = 'no-referrer';
    script.dataset.goatcounter = 'https://meilinger.goatcounter.com/count';
    script.src = 'https://gc.zgo.at/count.v5.js';
    script.integrity = 'sha384-atnOLvQb9t+jTSipvd75X2yginT4PjVbqDdlJAmxMm+wYElFmeR6EmLP5bYeoRVQ';
    script.addEventListener('load', () => whenVisible(() => {
      try {
        const gc = window.goatcounter;
        const original = gc.get_data;
        // v5 serializes get_data directly. ns=true disables session grouping for
        // this pageview alone. Do not forward location.search or screen dimensions.
        gc.get_data = () => ({ p: path, t: 'Synthetic Image Forensics Research Map',
          r: source(), b: original().b, e: false, ns: true });
        if (!original().b) gc.count();
      } catch { /* Storage and beacon APIs may be blocked. */ }
    }), { once: true });
    document.head.append(script);
  });
})();
