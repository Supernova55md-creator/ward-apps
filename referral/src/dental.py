#!/usr/bin/env python3
"""かかりつけ検索の歯科データ（index.html の const KD）を作る。医科のデータ（const KC、build.py が作る）には触らない。

使い方: python3 referral/src/dental.py <歯科の施設票.zip> <歯科の診療科・診療時間票.zip> <厚生局 shitei_shika_*.zip> [--dry]
  （openpyxl が要る。build.py で KC を作り直したら、そのあとにこれも作り直す）
元データ:
  厚生労働省「医療情報ネット（ナビイ）オープンデータ」歯科診療所（03-1 施設票／03-2 診療科・診療時間票）
  関東信越厚生局「コード内容別医療機関一覧表」歯科の zip（電話番号、保険医療機関の一覧にあるか、医療情報ネットに無い歯科の補い）
  取得先のページは build.py の説明と同じ。元データはリポジトリに入れない。
"""
import io, json, re, sys, zipfile
from collections import Counter

import build as B
import kosei as KO

# 画面の絞り込み。(名前, 科名の正規表現)。1施設が複数に入る
GROUPS = [
    ("歯科", r"^歯科($|・|、|診療)|^一般歯科|歯周|補綴|義歯|歯内|予防歯科|訪問歯科|歯科訪問"),
    ("小児歯科", r"小児歯科|こども歯科"),
    ("歯科口腔外科", r"口腔外科"),
    ("矯正歯科", r"矯正"),
]
# 一般の患者がかかりにくい施設（既定では隠す）。「歯科診療室」は普通の診療所の名前にも多いので入れない
CLOSED = re.compile(r"医務室|特別養護|老人福祉|福祉園|ホーム歯科|駐屯地|休日|応急|急患|保健センター$")
# 厚生局の一覧の外字（同じ符号が使われている別の施設の、医療情報ネットでの表記から決めた）
GAIJI = {"\ue38b": "吉", "\ue0f5": "塚", "\ue382": "廣", "\ue061": "土"}
# 名称は違うが、同じ番地で名称か法人名が通じる施設。医療情報ネットの名称・市区 → 厚生局の名称。1件ずつ目で確かめた
SAME = {
    ("グリーンアップル自由が丘デンタルクリニック", "世田谷区"): "グリーンアップル自由が丘歯科医院",
    ("濱上歯科", "世田谷区"): "濵上歯科",
    ("世田谷区立特別養護老人ホーム上北沢ホーム歯科医務室", "世田谷区"): "上北沢ホーム歯科診療所",
    ("久保田歯科医院", "世田谷区"): "久保田デンタルクリニック",
    ("ノースデンタルオフィス", "杉並区"): "NORTH DENTAL OFFICE",
    ("ゆたか矯正歯科マウスピース矯正・小児歯科", "八王子市"): "ゆたか矯正歯科・小児歯科・マウスピース矯正",
    ("ミューズ歯科クリニック", "稲城市"): "ミューズ歯科 稲城長沼院",
    ("医療法人社団 仁孝和会", "立川市"): "立川アローズ歯科クリニック",
    ("アップルデンタルセンター", "西東京市"): "アップル歯科クリニック",
    ("オレンジデンタルクリニック", "所沢市"): "オレンジ歯科・矯正歯科",
    ("府中市保健センター(休日応急歯科診療所)", "府中市"): "休日応急歯科診療所",
}
tel = lambda t: re.sub(r"\D", "", t or "")


def fix(s):
    for a, b in GAIJI.items():
        s = s.replace(a, b)
    return s


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    assert len(a) == 3, __doc__
    html = open(B.INDEX, encoding="utf-8").read()
    pick = lambda n: json.loads(re.search(r"^const %s = (.*?);?\s*$" % n, html, re.M)[1])
    KC, ADDR = pick("KC"), pick("ADDR")
    assert KC["city"] == B.CITIES

    F = B.load(a[0], a[1], 0)
    kos, prefs, z = [], dict(B.PREF.values()), zipfile.ZipFile(a[2])
    for pre, pref in (("133", "東京都"), ("113", "埼玉県")):
        n = [i for i in z.infolist() if i.filename.split("/")[-1].startswith(pre)]
        assert len(n) == 1, n
        L = KO.sheet(z.read(n[0]), pref, prefs[pref])
        print("厚生局 歯科", pref, len(L))
        kos += L
    for k in kos:
        k["name"], k["addr"] = fix(k["name"]), fix(k["addr"])
        assert not re.search(r"[\ue000-\uf8ff]", k["name"] + k["addr"]), k
        k["ak"], k["fm"] = KO.addr_key(k["addr"]), KO.forms(k["name"])
    rest = KO.join(F, kos)
    for (n, c), kn in SAME.items():
        f = [f for f in F if f["k"] is None and f["city"] == c and B.short(f["name"]) == B.short(n)]
        k = [k for k in rest if k["city"] == c and kn in k["name"]]
        assert len(f) == 1 and len(k) == 1, (n, len(f), len(k))
        f[0]["k"] = k[0]
        rest = [x for x in rest if x is not k[0]]

    # 医科の一覧にもある施設（医科歯科併設）。歯科の行を使い、厚生局の医科の一覧から付いた電話を引き継ぐ
    med = [dict(i=i, id=r[10], name=r[0], city=KC["city"][r[1]], tel=r[6], why=r[8] >> 3, hosp=r[8] & 4, ak=KO.addr_key(r[2]), fm=KO.forms(r[0]),
                dep=[KC["dep"][x] for s in r[7] for x in s[0]]) for i, r in enumerate(KC["rows"])]
    dent_dep = re.compile(r"歯|口腔")
    twin = set()
    for f in F:
        for m in med:
            if m["hosp"] or m["city"] != f["city"]:
                continue
            q = KO.sim(f["fm"], m["fm"])
            same_no = f["ak"] == m["ak"] and f["ak"][1]
            if (same_no and q >= .9) or (f["k"] and tel(m["tel"]) and tel(f["k"]["tel"]) == tel(m["tel"]) and q > .5):
                twin.add(m["i"])
                if f["k"] is None and m["why"] == 0:
                    f["k"] = dict(tel=m["tel"], st="", dep=[], twin=1)
    for k in rest:
        for m in med:
            if m["city"] == k["city"] and not m["hosp"] and ((k["ak"] == m["ak"] and k["ak"][1] and KO.sim(k["fm"], m["fm"]) >= .9) or (tel(k["tel"]) and tel(k["tel"]) == tel(m["tel"]))):
                print("  足す歯科と医科の行が同じ施設か", k["name"], "|", m["name"], any(dent_dep.search(d) for d in m["dep"]))
                twin.add(m["i"])
    # 病院の歯科と、歯科の一覧に無い医科歯科併設の診療所：医科の行を歯科の画面でも使う
    also = [m["i"] for m in med if m["i"] not in twin and any(dent_dep.search(d) for d in m["dep"])]
    print("医科の行を歯科でも出す", len(also), "うち病院", sum(1 for m in med if m["i"] in also and m["hosp"]), "／歯科の行と同じ施設", len(twin))

    n_f = len(F)
    for k in rest:
        F.append(dict(id="", name=k["name"], city=k["city"], addr=KO.kan2num(k["addr"]), hosp=0, la=0, lo=0, url="", k=k,
                      D={d: set() for d in k["dep"]}, beds="", wk={}, ak=k["ak"], fm=k["fm"]))
    print("医療情報ネット", n_f, "／厚生局の一覧だけにある保険医療機関（足す）", len(rest))

    names = Counter()
    for f in F:
        D = {}
        for n, S in f["D"].items():
            n = re.sub(r"\s+", " ", n.replace("(改行)", "・")).strip(" ・、,")
            if n and n != "なし" and n != "保険外診療" and n != "自費診療":
                D.setdefault(n, set()).update(S)
        f["D"] = D or {"歯科": set().union(*f["D"].values()) if f["D"] else set()}
        names.update(list(f["D"]))
        f["prec"] = 0
        if not (35.5 < f["la"] < 35.9 and 139.1 < f["lo"] < 139.8):
            f["la"], f["lo"], f["prec"] = *B.town(ADDR, f["city"], "".join(f["ak"])), 1
        stop = bool(f["k"] and f["k"]["st"] == "休止")
        f["why"] = 4 if stop else 1 if CLOSED.search(f["name"]) else 2 if f["k"] is None else 0
    print("座標なし→町の中心", sum(f["prec"] for f in F), "／隠す理由（1=名称 2=保険の一覧に無い 4=休止）", Counter(f["why"] for f in F))
    print("名称で隠す", [f["name"] for f in F if f["why"] == 1])
    dn = [n for n, _ in names.most_common()]
    di = {n: i for i, n in enumerate(dn)}
    gre = [(g, re.compile(p)) for g, p in GROUPS]
    print("どのまとめにも入らない科名", [n for n in dn if not any(p.search(n) for _, p in gre)])
    R = []
    for f in sorted(F, key=lambda f: (B.CITIES.index(f["city"]), f["addr"], f["name"])):
        sc, wk = B.sched(f, di)
        R.append([B.short(f["name"]), B.CITIES.index(f["city"]), f["addr"], round(f["la"], 5), round(f["lo"], 5),
                  f["url"] if re.match(r"^https?://[^\s\"<>]+$", f["url"]) else "", f["k"]["tel"] if f["k"] else "", sc,
                  (1 if f["why"] else 0) | f["prec"] << 1 | f["why"] << 3, f["id"][3:]] + ([wk] if wk else []))
    KD = dict(asof=KC["asof"], dep=dn, grp=[[g, [i for i, n in enumerate(dn) if p.search(n)], [n for n in KC["dep"] if p.search(n) and dent_dep.search(n)]] for g, p in gre],
              also=[KC["rows"][i][10] or KC["rows"][i][0] + "|" + KC["rows"][i][2] for i in also], rows=R)
    js = json.dumps(KD, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    print("データ", len(js.encode()), "bytes", len(R), "施設", Counter(B.CITIES[r[1]] for r in R))
    print({g: sum(any(x in ids for s in r[7] for x in s[0]) for r in R) for g, ids, _ in KD["grp"]}, KD["grp"][0][2:], KD["grp"][2][2:])
    if "--dry" in sys.argv:
        return
    if re.search(r"^const KD = ", html, re.M):
        html, n = re.subn(r"^const KD = .*$", lambda m: "const KD = " + js + ";", html, flags=re.M)
    else:
        html, n = re.subn(r"^(const KC = .*)$", lambda m: m[1] + "\nconst KD = " + js + ";", html, flags=re.M)
    assert n == 1
    open(B.INDEX, "w", encoding="utf-8").write(html)


if __name__ == "__main__":
    main()
