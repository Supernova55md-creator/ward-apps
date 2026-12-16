/* lab-import.js（WardLab.parse）の確認。使い方：node tools/lab_import_check.js
   tools/testdata/lab-import/ の架空サンプル2つと、配合剤の例を読み、期待した値になるかを見る。違いがあれば終了コード1。 */
"use strict";
const fs = require("fs"), path = require("path");
require("../lab-import.js");
const W = globalThis.WardLab, DIR = path.join(__dirname, "testdata", "lab-import");
const read = (f) => W.parse(fs.readFileSync(path.join(DIR, f), "utf8"));
let n = 0, ng = 0;
function eq(name, got, want) {
  n++;
  if (JSON.stringify(got) !== JSON.stringify(want)) { ng++; console.log("NG " + name + "：" + JSON.stringify(got) + "（期待 " + JSON.stringify(want) + "）"); }
}
const cls = (r) => Object.keys(r.cls).sort();
const statin = (r) => r.meds.map((m) => W.statinClass(m)).filter(Boolean);

/* サンプル1：きれいな出力 */
let r = read("sample1_clean.txt"), f = r.fields;
eq("1 ok", [r.ok, r.base, r.errors.length, r.unknown.length], [true, "2026-12-15", 0, 0]);
const want1 = { age: 72, ht: 165, wt: 60.2, hr: 78, a1c: 8.2, bgmax: 246, cpr: 1.2, cprbg: 132, egfr: 48, cr: 1.12, k: 4.6, ldl: 142, tg: 180, hdl: 45, tc: 220, ck: 120, ckuln: 248, alt: 32, altuln: 42, upcr: 0.32 };
Object.keys(want1).forEach((k) => eq("1 " + k, f[k] && f[k].num, want1[k]));
eq("1 血圧", [f.bp.num, f.bp.num2], [152, 88]);
eq("1 文字の行", [f.sex.txt, f.bg180.txt, f.bg70.txt, f.fast.txt], ["m", "yes", "no", "1"]);
eq("1 未記載", [f.hbp.none, f.lpa.none, f.uacr.none, f.instdd.none], [true, true, true, true]);
eq("1 薬", cls(r), ["ARB", "CCB", "LOOP", "STATIN_RSV", "dpp4", "met"]);
eq("1 スタチン", statin(r), [{ v: "strongLow" }]);

/* サンプル2：崩れた出力 */
r = read("sample2_messy.txt"); f = r.fields;
eq("2 基準日・年齢・性別・体重", [r.base, f.age.num, f.sex.txt, f.wt.num], ["2026-12-15", 81, "f", 48.5]);
eq("2 eGFR は反映しない", [f.egfr.num === undefined, !!f.egfr.warn], [true, true]);
eq("2 K は反映しない", [f.k.num === undefined, !!f.k.warn], [true, true]);
eq("2 日数", [W.daysAgo(f.a1c.date, r.base), W.daysAgo(f.ldl.date, r.base), W.daysAgo(f.tg.date, r.base)], [74, 105, 105]);
eq("2 薬", r.meds.map((m) => m.cls.join("+")), ["ARNI", "BB", "STATIN_ATV+eze", "warf", "ins", "", ""]);
eq("2 フルコナゾールは手で・タムスロシンは反映しない", [r.meds[5].ask, r.meds[6].ask], [true, false]);
eq("2 スタチンは手で", statin(r).map((s) => s.v), [null]);

/* スタチン：単剤は1日量で、配合剤は成分量があっても手で選ぶ */
const one = (t) => { const s = statin(W.parse("【検査値取り込み】ward-v1\n定期薬：" + t)); return s.map((x) => x.v); };
[["アトルバスタチン（リピトール） 1日10mg", ["strongLow"]], ["アトルバスタチン 1回10mg 1日2回", ["strongHigh"]], ["ロスバスタチン 1日10mg", ["strongHigh"]],
 ["ピタバスタチン（リバロ） 1日2mg", ["strongLow"]], ["プラバスタチン 1日10mg", ["std"]], ["アトルバスタチン 1日5mg", [null]], ["ロスバスタチン", [null]],
 ["アトーゼット（エゼチミブ10mg・アトルバスタチン20mg）1回1錠 1日1回", [null]], ["ロスーゼット配合錠（エゼチミブ10mg・ロスバスタチン5mg） 1日1錠", [null]],
 ["カデュエット（アムロジピン5mg・アトルバスタチン10mg） 1日1回", [null]], ["アムロジピン・アトルバスタチン配合錠 10mg 1日1回", [null]], ["エゼチミブ/ロスバスタチン配合錠 5mg 1日1回", [null]]
].forEach((x) => eq("スタチン " + x[0], one(x[0]), x[1]));

console.log(n + "項目、違い " + ng + "件");
if (ng) process.exit(1);
