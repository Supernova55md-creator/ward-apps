/* 病棟アプリ（ward-apps）共通 service worker
   アプリを更新・追加したら VERSION を必ず変える（例 a→b、日付更新）。
   新しいアプリを足すときは APPS に slug を追加する。
   アイコン（icon-192.png・icon-512.png・apple-touch-icon.png）を差し替えたときだけ ICON_REV を上げる。上げないと更新時に前の版のアイコンを写して使う。
   取得と保存の決まり：
   - 更新（install）では、前の版の保存に ETag（なければ Last-Modified）があれば条件付きで取り、304 なら前の版の本体を写す。アイコンは ICON_REV が同じなら写すだけ。
   - 取得に失敗したファイルは前の版の同じファイルを写し、そのアプリ名を記録する（そのアプリをオンラインで開いたとき、または一覧を開いたときに取り直して記録から外す）。
   - 必須ファイル（REQUIRED）が取れないときは install を失敗させ、前の版のまま動かす（次に開いたときにもう一度試す）。
   - 前の版の保存を消すのは、新しい版の install が終わってから（activate）。
   - scene.js（場面の記憶・検索からの移動・更新内容の1行）・find.js と search-index.json（入口の中身検索）は共通部品として保存する（REQUIRED ではない）。
   - 画面（HTML）はネット優先（応答が遅いときは保存版）。共通部品（SHARED）はネット優先・3秒で保存版。保存のキーはクエリなしのURL。 */
const VERSION = "ward-2026-12-28s";
const ICON_REV = "1";
const APPS = ["er", "rpt", "nih", "atn", "ssp", "str", "exam", "loc", "sign", "mmt", "ltr", "pnt", "csf", "ncs", "eeg", "aed", "ha", "imm", "enc", "dementia", "updrs", "pd", "pdadv", "preg", "scr", "dm", "htn", "lipid", "inf", "kampo", "ren", "na", "tf", "nan", "iken", "shi", "lab", "setsumei", "byomei", "shokai", "referral", "ext", "qc", "study", "mac", "ans", "ms", "amy", "prion", "dizzy", "score", "dock"];
const ROOT = ["./", "index.html", "manifest.webmanifest", "icon-192.png", "icon-512.png", "apple-touch-icon.png", "share.js", "profile.js", "karte-copy.js", "lab-import.js", "bar.js", "scene.js", "find.js", "search-index.json"];
const PER_APP = ["", "index.html", "icon-192.png", "icon-512.png", "apple-touch-icon.png"];
const ASSETS = ROOT.concat(...APPS.map((a) => PER_APP.map((f) => a + "/" + f)));
const REQUIRED = ["./", "index.html", "manifest.webmanifest", "share.js", "profile.js", "karte-copy.js", "bar.js"];
const SHARED = ["share.js", "profile.js", "karte-copy.js", "lab-import.js", "bar.js", "scene.js", "find.js", "search-index.json"];
const META = "__ward-meta__";

const abs = (u) => new URL(u, self.location).href;
const BASE = abs("./");
const META_URL = abs(META);
const isIcon = (u) => /(^|\/)(icon-192|icon-512|apple-touch-icon)\.png$/.test(u);
const noQuery = (u) => { const x = new URL(u); x.search = ""; x.hash = ""; return x.href; };
const sameKey = (u) => (u.endsWith("/index.html") ? u.slice(0, -10) : u); // "pd/index.html" と "pd/" は同じ本体
const appOf = (href) => { const r = href.startsWith(BASE) ? href.slice(BASE.length) : ""; const m = /^([^/]+)\//.exec(r); return m && APPS.includes(m[1]) ? m[1] : null; };

function withTimeout(ms, run) {
  const ac = new AbortController();
  const t = setTimeout(() => ac.abort(), ms);
  return run(ac.signal).finally(() => clearTimeout(t));
}
async function readMeta(c) {
  try { const r = await c.match(META_URL); return r ? await r.json() : null; } catch (e) { return null; }
}
function writeMeta(c, m) {
  return c.put(META_URL, new Response(JSON.stringify(m), { headers: { "Content-Type": "application/json" } }));
}

// 前の版の保存（写しの元）を新しい順に。今回の版の途中まで取った保存があれば最初に使う
async function sources() {
  const keys = (await caches.keys()).filter((k) => k.startsWith("ward-"));
  const list = [];
  for (const k of keys) {
    const c = await caches.open(k);
    const m = await readMeta(c);
    list.push({ k, c, m, rank: k === VERSION ? 0 : !m ? 2 : m.complete ? 1 : 3 });
  }
  return list.sort((a, b) => a.rank - b.rank || (a.k < b.k ? 1 : -1));
}
async function findOld(srcs, url) {
  for (const s of srcs) {
    const r = await s.c.match(url);
    if (r && r.ok) return { res: r, src: s };
  }
  return null;
}

async function build() {
  const c = await caches.open(VERSION);
  const srcs = await sources();
  const prev = srcs.find((s) => s.k !== VERSION && s.rank <= 2);
  const prevIconRev = prev ? (prev.m ? prev.m.iconRev : "1") : null;
  const partial = srcs.find((s) => s.k === VERSION);
  const partialStale = new Set((partial && partial.m && partial.m.staleFiles) || []);
  const staleFiles = new Set();
  const failed = [];
  // "pd/" と "pd/index.html" は1回だけ取り、両方のキーで保存する
  const jobs = [];
  const seen = new Set();
  for (const u of ASSETS) {
    const k = sameKey(abs(u));
    if (seen.has(k)) continue;
    seen.add(k);
    jobs.push(ASSETS.filter((x) => sameKey(abs(x)) === k));
  }
  async function one(names) {
    const urls = names.map(abs);
    const fetchUrl = urls.find((x) => x.endsWith("/index.html")) || urls[0];
    const put = (res) => Promise.all(urls.map((x, i) => c.put(x, i === urls.length - 1 ? res : res.clone())));
    const old = await findOld(srcs, fetchUrl) || (urls.length > 1 ? await findOld(srcs, urls[0]) : null);
    if (isIcon(fetchUrl) && old && old.src.k !== VERSION && prevIconRev === ICON_REV) return put(old.res);
    if (isIcon(fetchUrl) && old && old.src.k === VERSION) return put(old.res);
    const headers = {};
    if (old) {
      const et = old.res.headers.get("ETag"), lm = old.res.headers.get("Last-Modified");
      if (et) headers["If-None-Match"] = et; else if (lm) headers["If-Modified-Since"] = lm;
    }
    let res = null;
    try {
      res = await withTimeout(45000, (signal) => fetch(fetchUrl, { cache: "no-store", headers, signal, credentials: "same-origin" }));
    } catch (e) { res = null; }
    if (res && res.status === 304 && old) {
      const wasStale = old.src.k === VERSION ? partialStale.has(fetchUrl) : !!(old.src.m && (old.src.m.staleFiles || []).includes(fetchUrl));
      if (wasStale) staleFiles.add(fetchUrl);
      return put(old.res);
    }
    if (res && res.ok && !res.redirected) return put(res);
    // 取れなかった：必須ファイルは失敗、それ以外は前の版を写して記録する
    if (REQUIRED.some((r) => urls.includes(abs(r)))) { failed.push(fetchUrl); return; }
    if (old) { staleFiles.add(fetchUrl); return put(old.res); }
    failed.push(fetchUrl); // 前の版にも無い（新しく足したアプリなど）。全体の更新は止めず、一覧から取り直す
  }
  // 同時に8本ずつ取る
  let i = 0;
  await Promise.all(Array.from({ length: 8 }, async () => { while (i < jobs.length) { const j = jobs[i++]; try { await one(j); } catch (e) { failed.push(abs(j[0])); } } }));
  const reqFailed = failed.filter((u) => REQUIRED.some((r) => abs(r) === u || sameKey(abs(r)) === sameKey(u)));
  const meta = {
    version: VERSION, iconRev: ICON_REV, complete: reqFailed.length === 0,
    upgraded: !!prev || !!(partial && partial.m && partial.m.upgraded),
    staleFiles: [...staleFiles], time: Date.now(),
  };
  await writeMeta(c, meta);
  if (reqFailed.length) throw new Error("必須ファイルを取得できない: " + reqFailed.join(" "));
}

self.addEventListener("install", (e) => {
  e.waitUntil(build().then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil((async () => {
    const keys = await caches.keys();
    for (const k of keys) {
      if (k === VERSION) continue;
      if (APPS.some((a) => k.startsWith(a + "-"))) { await caches.delete(k); continue; }
      if (!k.startsWith("ward-")) continue;
      // 自分より新しい版の保存は、取得中の可能性があるので、完成済み（以前に使われた版）のときだけ消す
      if (k > VERSION) { const m = await readMeta(await caches.open(k)); if (!m || !m.complete) continue; }
      await caches.delete(k);
    }
    await self.clients.claim();
  })());
});

// 一覧に出す状態：アプリごとに5ファイルがそろっていれば準備済み
async function status() {
  const c = await caches.open(VERSION);
  const have = new Set((await c.keys()).map((r) => r.url));
  const m = (await readMeta(c)) || {};
  const ready = APPS.filter((a) => PER_APP.every((f) => have.has(abs(a + "/" + f)))).length;
  const stale = [...new Set((m.staleFiles || []).map(appOf).filter(Boolean))];
  return { type: "ward-status", version: VERSION, total: APPS.length, ready, stale, upgraded: !!m.upgraded };
}

// 足りないファイルと前の版のままのファイルを取り直す（一覧を開いたとき。同時には1回、取れなかったら10秒あける）
let filling = false, failedAt = 0;
async function fill() {
  if (filling || Date.now() - failedAt < 10000 || self.navigator.onLine === false) return false;
  filling = true;
  try { return await fillOnce(); } finally { filling = false; }
}
async function fillOnce() {
  const c = await caches.open(VERSION);
  const have = new Set((await c.keys()).map((r) => r.url));
  const m = (await readMeta(c)) || { version: VERSION, iconRev: ICON_REV, complete: true, staleFiles: [] };
  const targets = new Set(ASSETS.map(abs).filter((u) => !have.has(u)));
  (m.staleFiles || []).forEach((u) => targets.add(u));
  if (!targets.size) return false;
  const done = new Set();
  let changed = false;
  for (const u of targets) {
    const k = sameKey(u);
    if (done.has(k)) continue;
    done.add(k);
    const names = ASSETS.map(abs).filter((x) => sameKey(x) === k);
    try {
      const res = await withTimeout(30000, (signal) => fetch(names.find((x) => x.endsWith("/index.html")) || u, { cache: "no-cache", signal, credentials: "same-origin" }));
      if (!res.ok || res.redirected) { failedAt = Date.now(); continue; }
      await Promise.all(names.map((x, i) => c.put(x, i === names.length - 1 ? res : res.clone())));
      m.staleFiles = (m.staleFiles || []).filter((x) => sameKey(x) !== k);
      changed = true;
    } catch (e) { failedAt = Date.now(); /* 通信できない：次に開いたときにもう一度 */ }
  }
  if (changed) await writeMeta(c, m);
  return changed;
}

self.addEventListener("message", (e) => {
  if (!e.data || e.data.type !== "ward-status" || !e.ports || !e.ports[0]) return;
  const port = e.ports[0];
  e.waitUntil((async () => {
    try {
      port.postMessage(await status());
      if (await fill()) port.postMessage(await status());
    } catch (x) { /* 表示しないだけ */ }
  })());
});

// 画面をネットから取れたら保存し、前の版のままだった記録から外す
async function saveNavigation(url, res) {
  const c = await caches.open(VERSION);
  const key = noQuery(url);
  const names = ASSETS.map(abs).filter((x) => sameKey(x) === sameKey(key));
  const keys = names.length ? names : [key];
  await Promise.all(keys.map((x, i) => c.put(x, i === keys.length - 1 ? res : res.clone())));
  if (names.length) {
    const m = await readMeta(c);
    if (m && (m.staleFiles || []).some((x) => sameKey(x) === sameKey(key))) {
      m.staleFiles = m.staleFiles.filter((x) => sameKey(x) !== sameKey(key));
      await writeMeta(c, m);
    }
  }
}

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  // ward-apps の外（同じ github.io 下の /dx-apps/ など）には手を出さない。DXナビの保存は DXナビの service worker に任せる
  if (!url.pathname.startsWith(new URL("./", self.location).pathname)) return;
  if (url.pathname.endsWith("/sw.js")) return;
  if (url.pathname.endsWith(".enc")) return; // 暗号化データ（ext/data.enc）は常にサーバーから取る
  // ?fresh を付けた取得（Mac用の入口が一覧・版を読むとき）は通信を優先し、取れなければキャッシュ
  if (url.searchParams.has("fresh")) {
    e.respondWith(fetch(req.url, { cache: "no-cache" }).then((res) => {
      if (!res.ok) throw new Error(String(res.status));
      return res;
    }).catch(async () => (await caches.match(req, { ignoreSearch: true })) || Response.error()));
    return;
  }
  if (req.mode === "navigate") {
    const net = fetch(req.url, { cache: "no-cache", credentials: "same-origin" });
    e.waitUntil(net.then((res) => { if (res.ok && !res.redirected) return saveNavigation(req.url, res.clone()); }).catch(() => {}));
    e.respondWith((async () => {
      const c = await caches.open(VERSION);
      const base = url.pathname.endsWith("/") ? url.pathname : url.pathname.replace(/[^/]*$/, "");
      const cached = async () => (await c.match(req, { ignoreSearch: true })) || (await c.match(base + "index.html")) || (await c.match(base)) || (await c.match("./"));
      // 電波が弱いとき：6秒待って応答がなければ保存版を出す（取得は続け、届いたら保存する）
      const slow = new Promise((r) => setTimeout(r, 6000)).then(cached);
      try {
        const first = await Promise.race([net.catch(() => null), slow.then((r) => r || net)]);
        if (first) return first;
      } catch (x) { /* 下で保存版 */ }
      return (await cached()) || net;
    })());
    return;
  }
  // 共通部品：ネット優先、3秒で応答がなければ保存版（画面と同じ版をそろえる）
  if (SHARED.some((f) => url.pathname === new URL(abs(f)).pathname)) {
    const key = noQuery(req.url);
    const net = fetch(key, { cache: "no-cache", credentials: "same-origin" });
    e.waitUntil(net.then((res) => { if (res.ok && !res.redirected) return caches.open(VERSION).then((c) => c.put(key, res.clone())); }).catch(() => {}));
    e.respondWith((async () => {
      const c = await caches.open(VERSION);
      const late = new Promise((r) => setTimeout(r, 3000)).then(() => c.match(key));
      const first = await Promise.race([
        net.then((r) => (r.ok ? r : c.match(key).then((h) => h || r))).catch(() => c.match(key)),
        late.then((h) => h || net),
      ]).catch(() => null);
      return first || (await c.match(key)) || net;
    })());
    return;
  }
  e.respondWith((async () => {
    const c = await caches.open(VERSION);
    const hit = await c.match(req, { ignoreSearch: true });
    if (hit) return hit;
    const res = await fetch(req);
    if (res.ok) { const copy = res.clone(); e.waitUntil(c.put(noQuery(req.url), copy).catch(() => {})); }
    return res;
  })());
});
