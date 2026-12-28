#!/usr/bin/env node
/* 入口の「中身まで探す検索」の索引（search-index.json）を作る。アプリからは読み込まない。

   使い方：  node tools/search_index.js            （全アプリ。リポジトリ直下に search-index.json を書く）
            node tools/search_index.js ha inf     （指定アプリだけ作り直し、ほかは今の索引から引き継ぐ）
   必要なもの：Node と Playwright（Chromium）。require('playwright') が通ること。

   やること：
   - リポジトリ直下を http で配信し、入口 index.html の一覧にあるアプリ（study・mac を除く）を幅390pxで順に開く
     （保存データなし・service worker なし。暗号化データの取り込みが要るアプリは取り込まずに見える分だけ）。
   - 場面タブ（role="tab"。bar.js・scene.js と同じ見つけ方）を順に押し、<details> を開いて、見えている
       場面名（タブの文字）・見出し（h2〜h4・summary・dt・legend）・薬名（「一般名（商品名」の形の一般名と商品名）
     を集める。アプリごとに同じ語は最初の1つだけ。
   - setsumei（説明書）は DATA の各項目の題名と読み・キーワードを、そのアプリの #id で開くリンクにする。
   - 出力：{v:1, built:"YYYY-MM-DD", apps:{slug:"名前"}, items:[[slug, タブ番号, 種類, 語, 場面名, 別名?], …]}
       種類：s=場面 h=見出し d=薬 i=項目（setsumei・score）。リンクは ../slug/#wq=タブ番号:語（setsumei・score の項目は #id）。
       患者情報・院内情報は入らない（画面に最初から出ている文字だけ。暗号化データは開かない）。
   - アプリを直したら、ついでにこのスクリプトを回して search-index.json を更新する（sw.js の VERSION も上げる）。 */
"use strict";
const fs = require("fs"), path = require("path"), http = require("http");
const { chromium } = require("playwright");
const ROOT = path.resolve(__dirname, "..");
const OUT = path.join(ROOT, "search-index.json");
const SKIP = new Set(["study", "mac"]);

function apps() {
  const html = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
  const re = /<li[^>]*>\s*<a href="([a-z0-9]+)\/"[^>]*>([\s\S]*?)<\/a>/g, out = [];
  let m;
  while ((m = re.exec(html))) {
    if (SKIP.has(m[1]) || out.some((x) => x.s === m[1])) continue;
    const name = m[2].replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim().replace(/（.*$/, "");
    out.push({ s: m[1], name });
  }
  return out;
}
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".json": "application/json", ".png": "image/png", ".webmanifest": "application/manifest+json", ".enc": "application/json" };
function serve() {
  return new Promise((res) => {
    const srv = http.createServer((q, r) => {
      let p = decodeURIComponent(new URL(q.url, "http://x").pathname);
      if (p.endsWith("/")) p += "index.html";
      const f = path.join(ROOT, p);
      if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); r.end(); return; }
      r.writeHead(200, { "Content-Type": TYPES[path.extname(f)] || "application/octet-stream" });
      fs.createReadStream(f).pipe(r);
    });
    srv.listen(0, "127.0.0.1", () => res(srv));
  });
}

/* ページ内で動かす：今見えている語を集める */
function collect() {
  const SKIPSEL = "#wbBar,#wsqNote,#wcClrDlg,#wcClrBtn,#wcQrBtn,#wcSum,.wp-bar,[data-wp-host] .wp,script,style,noscript,template,dialog:not([open])";
  const shown = (el) => !!(el.getClientRects && el.getClientRects().length);
  const clean = (t) => String(t || "").replace(/\s+/g, " ").trim();
  Array.prototype.forEach.call(document.querySelectorAll("details:not([open])"), (d) => { d.open = true; });
  const heads = [];
  document.querySelectorAll("h2,h3,h4,summary,dt,legend").forEach((el) => {
    if (el.closest(SKIPSEL) || !shown(el)) return;
    const t = clean(el.textContent);
    if (t.length >= 2 && t.length <= 40) heads.push(t);
  });
  const drugs = [];
  const re = /([ァ-ヶー][ァ-ヶー・]{2,}(?:[A-Za-z]{0,4}))（([^（）、,\s：:]{2,16}?)(?=[）\s、,・®0-9０-９]|錠|カプセル|注|散|顆粒|テープ|$)/g;
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let txt = "";
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    const p = n.parentElement;
    if (!p || p.closest(SKIPSEL) || !shown(p)) continue;
    txt += n.nodeValue + "\n";
  }
  let m;
  while ((m = re.exec(txt))) {
    const g = m[1], b = m[2].replace(/[®™]/g, "");
    if (/^[ァ-ヶー]/.test(b) || /^[A-Za-z]/.test(b)) drugs.push([g, b]);
    else g.split("・").forEach((x) => { if (x.length >= 3) drugs.push([x, ""]); });
  }
  return { heads, drugs };
}

async function one(ctx, base, app) {
  const page = await ctx.newPage();
  const errs = [];
  page.on("pageerror", (e) => errs.push(String(e)));
  const items = [], seen = new Set();
  const add = (i, k, t, scene, alt) => {
    t = String(t).trim(); if (!t || t.length < 2) return;
    const key = t.toLowerCase(); if (seen.has(key)) return; seen.add(key);
    const it = [app.s, i, k, t, scene || ""]; if (alt) it.push(alt); items.push(it);
  };
  try {
    await page.goto(base + app.s + "/", { waitUntil: "load", timeout: 30000 });
    await page.waitForTimeout(700);
    if (app.s === "setsumei") {
      const list = await page.evaluate(() => (window.DATA || []).map((d) => [d.id, d.t, [d.y, d.k].filter(Boolean).join(" ")]));
      list.forEach(([id, t, kw]) => { if (id && t) add(-2, "i", t, "#" + id, kw); });
      return { items, errs };
    }
    if (app.s === "score") { /* スコアは #id で直接開く。タブは資料（1）だけ集める */
      const list = await page.evaluate(() => (window.SCORES || []).filter((s) => !s.link).map((s) => [s.id, s.ab, s.nm + " " + (s.kw || "")]));
      list.forEach(([id, t, kw]) => add(-2, "i", t, "#" + id, kw));
    }
    const labels = await page.evaluate(() => {
      const ls = document.querySelectorAll('[role="tablist"]');
      for (const l of ls) {
        const t = Array.from(l.querySelectorAll('[role="tab"]')).filter((x) => { const c = x.parentElement && x.parentElement.closest('[role="tablist"]'); return c === l; });
        if (t.length >= 2) return t.map((x) => x.textContent.replace(/\s+/g, " ").trim());
      }
      return [];
    });
    const order = labels.length ? labels.map((_, i) => i) : [-1];
    // 薬の一覧を window.WQ_DRUGS（[タブ番号, 一般名, 商品名] の配列）で出すアプリ（ren）は、それを先に入れる
    const wq = await page.evaluate(() => (Array.isArray(window.WQ_DRUGS) ? window.WQ_DRUGS : []));
    wq.forEach(([i, g, b]) => { add(i, "d", g, labels[i], b); if (b) add(i, "d", b, labels[i], g); });
    for (const i of order) {
      if (app.s === "score" && i === 0) continue;
      if (i >= 0) {
        await page.evaluate((i) => {
          const ls = document.querySelectorAll('[role="tablist"]');
          for (const l of ls) {
            const t = Array.from(l.querySelectorAll('[role="tab"]')).filter((x) => { const c = x.parentElement && x.parentElement.closest('[role="tablist"]'); return c === l; });
            if (t.length >= 2) { t[i].click(); return; }
          }
        }, i);
        await page.waitForTimeout(250);
      }
      const scene = i >= 0 ? labels[i] : "";
      if (i >= 0) add(i, "s", scene, scene);
      const r = await page.evaluate(collect);
      r.heads.forEach((t) => add(i, "h", t, scene));
      r.drugs.forEach(([g, b]) => { add(i, "d", g, scene, b); if (b) add(i, "d", b, scene, g); });
    }
  } catch (e) { errs.push(String(e)); }
  finally { await page.close(); }
  return { items, errs };
}

(async () => {
  const want = process.argv.slice(2).filter((a) => !a.startsWith("-"));
  const list = apps();
  const todo = want.length ? list.filter((a) => want.includes(a.s)) : list;
  let prev = null;
  if (want.length && fs.existsSync(OUT)) prev = JSON.parse(fs.readFileSync(OUT, "utf8"));
  const srv = await serve();
  const base = "http://127.0.0.1:" + srv.address().port + "/";
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, serviceWorkers: "block", locale: "ja-JP" });
  const got = {};
  for (const a of todo) {
    const r = await one(ctx, base, a);
    got[a.s] = r.items;
    console.log(a.s.padEnd(9), String(r.items.length).padStart(4), "語", r.errs.length ? "  pageerror: " + r.errs.slice(0, 2).join(" / ") : "");
  }
  await browser.close(); srv.close();
  const items = [];
  for (const a of list) {
    if (got[a.s]) items.push(...got[a.s]);
    else if (prev) items.push(...prev.items.filter((x) => x[0] === a.s));
  }
  const d = new Date(), pad = (n) => String(n).padStart(2, "0");
  const out = { v: 1, built: d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()),
    apps: Object.fromEntries(list.map((a) => [a.s, a.name])), items };
  fs.writeFileSync(OUT, JSON.stringify(out).replace(/\],\[/g, "],\n["));
  console.log("wrote", OUT, items.length, "語", fs.statSync(OUT).size, "bytes");
})();
