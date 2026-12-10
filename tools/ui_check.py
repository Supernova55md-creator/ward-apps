#!/usr/bin/env python3
"""画面の統一（タップ44px・本文16px・入力欄16px）を測るスクリプト。アプリからは読み込まない。

使い方：
  python3 tools/ui_check.py aed atn dm            # 指定アプリを測る（省略時は全アプリ）
  python3 tools/ui_check.py --out /tmp/uic pd      # 結果（report.md・report.json）の置き場所
  python3 tools/ui_check.py --dark --shots pd      # ダーク表示で、各画面のスクリーンショットも撮る
  python3 tools/ui_check.py --width 320 --shots pd # 幅を変える（既定 390）

やること：
  - リポジトリ直下を http.server で配信し、Playwright（Chromium）で <slug>/ を幅390px で開く。
  - 場面タブ（[role=tab]、なければ nav.tabs の button/a）を順に押し、各画面で次を数える。
    1. タップ：押せるもの（button・リンク型のボタン・[role=button|tab]・label・select・summary）で
       押せる範囲が 44px 未満（高さか幅）のもの。::before/::after を position:absolute で外へ広げた分は押せる範囲に含める。
       文中のリンク（display:inline の a）は対象外。
    2. 本文：計算後の font-size が 16px 未満の文字を持つ要素。表の中・注・出典・版表示・バッジ・タブの文字は 13px まで可。
    3. 入力欄：input（文字・数値など）・select・textarea で font-size が 16px 未満のもの。
    4. 間隔（参考）：押せるもの同士の間が 4px 未満の組。
  - 共通部品（上端の帯 bar.js・QR share.js・患者プロファイル profile.js・wc-sum・wc-clear）は数えない（中身はアプリ側で変えないため）。
  - <details> は開いてから測る（「詳しく」の中も画面の一部として扱う）。
"""
import argparse
import functools
import http.server
import json
import os
import re
import socketserver
import sys
import tempfile
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {"mac", "study", "tools", "blocks"}

# アプリごとに、タブ以外で画面を出す操作（クリックするセレクタの列。各列が1つの画面）
EXTRA = {
    "htn": [["[data-mode]:first-of-type, .scene .chip:first-child"]],
    "dementia": [[f"#tabs a[data-v={v}]"] for v in ("flow", "dx", "list", "cdr", "abeta", "ref")],
    "updrs": [[f"#nav button[data-t={v}]"] for v in ("p1", "p2", "p3", "res")],
    "ltr": [["#goQ, #nextBtn, #skipBtn"], ["#goQ, #nextBtn, #skipBtn", ".opt[data-k]"],
            ["button[data-m=vas]", "#goQ, #nextBtn, #skipBtn", ".opt[data-k]", ".opt[data-t]"],
            ["button[data-m=eye]", "#goQ, #nextBtn, #skipBtn", ".opt[data-k]"], ["nav.tabs [data-v=v-s]"]],
    "pnt": [["#goQ, #nextBtn, #skipBtn"], ["#goQ, #nextBtn, #skipBtn", "#fbox ~ * .opt, .opt[data-k]"],
            ["#goQ, #nextBtn, #skipBtn", ".seg [data-t=s]"], ["#goQ, #nextBtn, #skipBtn", ".seg [data-t=r]"], ["nav.tabs [data-v=v-s]"]],
    "sign": [["#tabs [data-v=list]", "button.it"], ["#tabs [data-v=list]", "#cats .chip:nth-child(2)"]],
    "shokai": [["#tab-make .chips[data-k=mode] .chip:nth-child(2)"], ["#tab-make .chips[data-k=mode] .chip:nth-child(3)"]],
    "referral": [["#dsel button:nth-child(3)", "#hsel button:nth-child(2)"], ["#addr", "text=西荻北3"]],
    "pdadv": [["nav.bottom button[data-go=load]"], ["nav.bottom button[data-go=pick]", "#pickChips .chip"],
              ["#sampleBtn"], ["#sampleBtn", "#prevBtn"], ["#sampleBtn", "nav.bottom button[data-go=load]"],
              ["nav.bottom button[data-go=lib]"], ["nav.bottom button[data-go=src]"]],
    "qc": [["[data-a=sample]", f"#steps button:nth-child({i})"] for i in range(1, 13)],
}

MEASURE_JS = r"""
(opts) => {
  const COMMON = /^(wb|wp|wcSum|wcQr|wcClr|wcClear)/;
  const NOTE = /(^|[\s_-])(notice|note|notes|hint|fine|foot|small|sm|cite|src|srcs|ref|refs|disc|disclaimer|ver|appver|tag|tags|badge|vf|caption|cap|mu|muted|meta|sub|evi|lv|pill|kbd|unit|legend)([\s_-]|$)/i;
  const REFSEC = /(^|[-_])(ref|refs|src|cite|about|source|sources)([-_]|$)/i;
  const inCommon = el => { for (let e = el; e && e.nodeType === 1; e = e.parentElement) { if (e.id && COMMON.test(e.id)) return true; } return false; };
  const vis = el => {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return false;
    const cs = getComputedStyle(el);
    if (cs.visibility === "hidden" || cs.display === "none" || +cs.opacity === 0) return false;
    for (let e = el; e; e = e.parentElement) { const c = getComputedStyle(e); if (c.display === "none") return false; }
    return true;
  };
  const path = el => {
    const parts = [];
    for (let e = el, i = 0; e && e.nodeType === 1 && i < 4; e = e.parentElement, i++) {
      let s = e.tagName.toLowerCase();
      if (e.id) { s += "#" + e.id; parts.unshift(s); break; }
      const cl = (typeof e.className === "string" ? e.className : "").trim().split(/\s+/).filter(Boolean).slice(0, 2);
      if (cl.length) s += "." + cl.join(".");
      parts.unshift(s);
    }
    return parts.join(" > ");
  };
  const label = el => (el.innerText || el.value || el.getAttribute("aria-label") || "").replace(/\s+/g, " ").trim().slice(0, 24);
  const px = v => { const m = /^(-?[\d.]+)px$/.exec(v); return m ? +m[1] : null; };
  const hitBox = el => {
    const r = el.getBoundingClientRect();
    let L = r.left, T = r.top, R = r.right, B = r.bottom;
    for (const ps of ["::before", "::after"]) {
      const c = getComputedStyle(el, ps);
      if (!c || c.content === "none" || c.content === "normal" || c.position !== "absolute" || c.pointerEvents === "none") continue;
      const t = px(c.top), l = px(c.left), rr = px(c.right), b = px(c.bottom);
      if (t !== null && t < 0) T = Math.min(T, r.top + t);
      if (l !== null && l < 0) L = Math.min(L, r.left + l);
      if (rr !== null && rr < 0) R = Math.max(R, r.right - rr);
      if (b !== null && b < 0) B = Math.max(B, r.bottom - b);
    }
    return { L, T, R, B, w: R - L, h: B - T };
  };
  const clickSel = "button, a[href], [role=button], [role=tab], label, select, summary, input[type=checkbox], input[type=radio], input[type=button], input[type=submit]";
  const taps = [], tapEls = [];
  for (const el of document.querySelectorAll(clickSel)) {
    if (inCommon(el) || !vis(el)) continue;
    if (el.disabled) continue;
    const cs = getComputedStyle(el);
    if (el.tagName === "A" && (cs.display === "inline" || (/^inline/.test(cs.display) && /rgba\(0, 0, 0, 0\)|transparent/.test(cs.backgroundColor) && !(parseFloat(cs.borderTopWidth) > 0) && parseFloat(cs.paddingTop) < 4))) continue; // 文中のリンク（ボタンの形でないもの）
    if (el.tagName === "LABEL") {                                          // 押せる label だけ（radio・checkbox を持つ／指す）
      const c = el.control;
      if (!c || !/^(checkbox|radio)$/.test(c.type || "")) continue;
    }
    if (el.tagName === "INPUT" && /^(checkbox|radio)$/.test(el.type) && el.closest("label")) continue; // label 側で測る
    if (el.tagName === "INPUT" && /^(checkbox|radio)$/.test(el.type) && el.labels && el.labels.length) continue;
    if (el.closest("svg")) continue;
    const b = hitBox(el);
    tapEls.push({ el, b });
    if (b.w < 43.5 || b.h < 43.5) taps.push({ sel: path(el), text: label(el), w: Math.round(b.w * 10) / 10, h: Math.round(b.h * 10) / 10 });
  }
  // 間隔（参考）：入れ子でない2つの押せるもの
  let gaps = 0; const gapList = [];
  for (let i = 0; i < tapEls.length; i++) for (let j = i + 1; j < tapEls.length; j++) {
    const a = tapEls[i], c = tapEls[j];
    if (a.el.contains(c.el) || c.el.contains(a.el)) continue;
    if (a.el.tagName === "LABEL" && a.el.control === c.el || c.el.tagName === "LABEL" && c.el.control === a.el) continue;
    const dx = Math.max(0, Math.max(a.b.L, c.b.L) - Math.min(a.b.R, c.b.R));
    const dy = Math.max(0, Math.max(a.b.T, c.b.T) - Math.min(a.b.B, c.b.B));
    if (dx < 3.95 && dy < 3.95) { gaps++; if (gapList.length < 60) gapList.push({ a: path(a.el) + " 「" + label(a.el) + "」", b: path(c.el) + " 「" + label(c.el) + "」", d: Math.round(Math.max(dx, dy) * 10) / 10 }); }
  }
  // 本文の文字
  const texts = [], seen = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    if (!/\S/.test(n.nodeValue)) continue;
    const el = n.parentElement; if (!el || seen.has(el)) continue; seen.add(el);
    if (/^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|OPTION)$/.test(el.tagName)) continue;
    if (el.closest("svg, canvas") || inCommon(el)) continue;
    if (!vis(el)) continue;
    const fs = parseFloat(getComputedStyle(el).fontSize);
    let min = opts.refView ? 13 : 16, why = opts.refView ? "出典タブ" : "本文";
    for (let e = el; min > 13 && e && e !== document.body; e = e.parentElement) {
      const cls = typeof e.className === "string" ? e.className : "";
      if (/^(TABLE|SMALL|SUP|SUB|CAPTION|KBD|CODE)$/.test(e.tagName)) { min = 13; why = e.tagName.toLowerCase(); break; }
      if (e.getAttribute("role") === "tab" || e.getAttribute("role") === "tablist" || e.tagName === "NAV") { min = 13; why = "タブ"; break; }
      if (NOTE.test(cls)) { min = 13; why = "注・版など(." + cls.split(/\s+/)[0] + ")"; break; }
      if (e.id && REFSEC.test(e.id)) { min = 13; why = "出典(#" + e.id + ")"; break; }
      if (/^(OL|UL|DETAILS)$/.test(e.tagName) && e.closest("[id]") && REFSEC.test(e.closest("[id]").id)) { min = 13; why = "出典"; break; }
    }
    if (fs < min - 0.05) texts.push({ sel: path(el), text: n.nodeValue.trim().slice(0, 24), fs, min, why });
  }
  // 入力欄
  const inputs = [];
  for (const el of document.querySelectorAll("input, select, textarea")) {
    if (/^(checkbox|radio|hidden|range|button|submit|file|color)$/.test(el.type)) continue;
    if (inCommon(el) || !vis(el)) continue;
    const fs = parseFloat(getComputedStyle(el).fontSize);
    if (fs < 15.95) inputs.push({ sel: path(el), fs });
  }
  return { taps, texts, inputs, gaps, gapList, nTap: tapEls.length };
}
"""

TABS_JS = r"""
() => {
  const vis = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  let t = [...document.querySelectorAll("[role=tab]")].filter(e => !e.closest("#wbBar") && vis(e));
  if (!t.length) t = [...document.querySelectorAll("nav.tabs button, nav.tabs a, .tabbar button")].filter(vis);
  return t.map((e, i) => { e.setAttribute("data-uic-tab", String(i)); return (e.innerText || e.getAttribute("aria-label") || ("tab" + i)).replace(/\s+/g, " ").trim().slice(0, 16); });
}
"""


def serve(root):
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Q, directory=root)
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def apps():
    out = []
    for d in sorted(os.listdir(ROOT)):
        if d in SKIP or d.startswith("."):
            continue
        if os.path.isfile(os.path.join(ROOT, d, "index.html")):
            out.append(d)
    return out


def measure_app(browser, base, slug, a):
    ctx = browser.new_context(viewport={"width": a.width, "height": 844}, device_scale_factor=a.scale,
                              color_scheme="dark" if a.dark else "light", service_workers="block")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"{base}/{slug}/", wait_until="load")
    page.wait_for_timeout(500)
    tabs = page.evaluate(TABS_JS)
    views = []

    def snap(name):
        page.evaluate("() => document.querySelectorAll('details').forEach(d => d.open = true)")
        page.wait_for_timeout(150)
        r = page.evaluate(MEASURE_JS, {"refView": bool(re.search(r"出典|根拠|文献", name))})
        r["view"] = name
        views.append(r)
        if a.shots:
            os.makedirs(a.out, exist_ok=True)
            fn = os.path.join(a.out, f"{slug}_{a.width}{'_dark' if a.dark else ''}_{len(views)}.png")
            page.screenshot(path=fn, full_page=a.full)

    if not tabs:
        snap("最初の画面")
    for i, name in enumerate(tabs):
        try:
            page.click(f"[data-uic-tab='{i}']", timeout=3000)
        except Exception:
            page.evaluate(f"() => {{ const e = document.querySelector(\"[data-uic-tab='{i}']\"); e && e.click(); }}")
        page.wait_for_timeout(250)
        snap(name)
    for steps in EXTRA.get(slug, []):
        page.goto(f"{base}/{slug}/", wait_until="load")
        page.wait_for_timeout(300)
        ok = True
        for s in steps:
            try:
                page.locator(s).first.click(timeout=2000)
                page.wait_for_timeout(250)
            except Exception:
                ok = False
        if ok:
            snap("＋" + " → ".join(steps)[:20])
    ctx.close()
    # 画面をまたいで同じ要素は1つに数える
    def uniq(key, rows):
        d = {}
        for v in views:
            for x in v[key]:
                k = (x["sel"], x.get("text", ""))
                if k not in d:
                    d[k] = dict(x, view=v["view"])
        return list(d.values())
    taps, texts, inputs = uniq("taps", views), uniq("texts", views), uniq("inputs", views)
    gaps = {}
    for v in views:
        for g in v["gapList"]:
            gaps.setdefault((g["a"], g["b"]), dict(g, view=v["view"]))
    return {"slug": slug, "tabs": tabs, "taps": taps, "texts": texts, "inputs": inputs, "gaps": list(gaps.values()),
            "nGap": len(gaps), "errors": errors}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("slugs", nargs="*")
    p.add_argument("--out", default=os.path.join(tempfile.gettempdir(), "ui-check"))
    p.add_argument("--width", type=int, default=390)
    p.add_argument("--dark", action="store_true")
    p.add_argument("--shots", action="store_true", help="各画面のスクリーンショットを撮る")
    p.add_argument("--full", action="store_true", help="スクリーンショットをページ全体にする")
    p.add_argument("--scale", type=float, default=1)
    p.add_argument("--root", default=ROOT, help="配信するフォルダ（改修前の版を別の場所に取り出して測るとき）")
    p.add_argument("--quiet", action="store_true", help="要素の一覧を出さない（表だけ）")
    a = p.parse_args()
    from playwright.sync_api import sync_playwright
    slugs = a.slugs or apps()
    httpd, port = serve(a.root)
    base = f"http://127.0.0.1:{port}"
    res = []
    with sync_playwright() as pw:
        try:
            br = pw.chromium.launch()
        except Exception:
            br = pw.chromium.launch(executable_path="/opt/pw-browsers/chromium")  # 入っている Chromium を使う
        for s in slugs:
            try:
                res.append(measure_app(br, base, s, a))
            except Exception as e:
                res.append({"slug": s, "tabs": [], "taps": [], "texts": [], "inputs": [], "gaps": [], "nGap": 0, "errors": ["測定失敗: " + str(e)]})
        br.close()
    httpd.shutdown()
    os.makedirs(a.out, exist_ok=True)
    lines = [f"# ui_check（幅{a.width}px{'・ダーク' if a.dark else ''}）", "",
             "| アプリ | 画面数 | タップ<44px | 本文<16px | 入力欄<16px | 間隔<4px（参考） | pageerror |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for r in res:
        lines.append(f"| {r['slug']} | {max(1, len(r['tabs']))} | {len(r['taps'])} | {len(r['texts'])} | {len(r['inputs'])} | {r['nGap']} | {len(r['errors'])} |")
    if not a.quiet:
        for r in res:
            if not (r["taps"] or r["texts"] or r["inputs"] or r["errors"]):
                continue
            lines += ["", f"## {r['slug']}"]
            for x in r["taps"]:
                lines.append(f"- タップ {x['w']}×{x['h']}  `{x['sel']}` 「{x['text']}」（{x['view']}）")
            for x in r["texts"]:
                lines.append(f"- 文字 {x['fs']}px（{x['why']}・{x['min']}px以上）  `{x['sel']}` 「{x['text']}」（{x['view']}）")
            for x in r["inputs"]:
                lines.append(f"- 入力欄 {x['fs']}px  `{x['sel']}`（{x['view']}）")
            for e in r["errors"]:
                lines.append(f"- pageerror: {e}")
    md = "\n".join(lines) + "\n"
    with open(os.path.join(a.out, "report.md"), "w", encoding="utf-8") as f:
        f.write(md)
    with open(os.path.join(a.out, "report.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print("\n".join(lines[:4 + len(res)]))
    print(f"\n詳細：{os.path.join(a.out, 'report.md')}")


if __name__ == "__main__":
    main()
