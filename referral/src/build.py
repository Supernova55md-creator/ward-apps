#!/usr/bin/env python3
"""かかりつけ検索の全診療科データ（index.html の const KC）を作る。

使い方: python3 referral/src/build.py <診療所の施設票.zip> <診療所の診療科・診療時間票.zip> <病院の施設票.zip> <病院の診療科・診療時間票.zip> <厚生局 shitei_ika_*.zip> <厚生局 shitei_shikaheisetsu_*.zip> [--asof 2026-12-01] [--dry]
  （openpyxl が要る。半年ごとの更新は、下の2ページから新しい zip を取って同じ手順で作り直し、APP_VER と sw.js の VERSION を上げる）
元データ:
  厚生労働省「医療情報ネット（ナビイ）オープンデータ」診療所・病院（それぞれ施設票／診療科・診療時間票）
    https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/kenkou_iryou/iryou/newpage_43373.html
  関東信越厚生局「コード内容別医療機関一覧表」医科の zip と、医科（歯科併設）の zip（東京都と埼玉県の xlsx。東京都は医科の表に歯科併設も入っている。電話番号、保険医療機関の一覧にあるか、医療情報ネットに無い施設の補い）
    https://kouseikyoku.mhlw.go.jp/kantoshinetsu/chousa/shitei.html
市区を足すときは CITIES の後ろに足し、先に towns.py で町名と駅を入れる（順番は画面の並びと、同じ町名の優先順に使う）。
元データの zip・csv・pdf はリポジトリに入れない。
"""
import csv, io, json, math, os, re, sys, unicodedata, zipfile
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kosei as KO

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(os.path.dirname(HERE), "index.html")
CITIES = ["武蔵野市", "三鷹市", "小金井市", "西東京市", "小平市", "国分寺市", "調布市", "府中市", "狛江市", "国立市",
          "立川市", "東久留米市", "東村山市", "清瀬市", "杉並区", "練馬区", "世田谷区",
          "中野区", "稲城市", "多摩市", "日野市", "昭島市", "東大和市", "武蔵村山市", "八王子市", "新座市", "所沢市"]
SAITAMA = ["新座市", "所沢市"]
# 公的データより公式サイトを優先して直すもの。鍵は医療情報ネットの ID
FIX = {"1311139200390": dict(name="東京西急性期総合病院（旧 東京西徳洲会病院）"),  # 2027-01-01 改称
       "1311137304180": dict(addr="子安町3-18-1"),  # 清智会記念病院。公的データは3-24-15
       "1111108001101": dict(la=35.78097, lo=139.43286)}  # 所沢白翔会病院。公的データに座標なし、公式サイトの地図から
PREF = {"13": ("東京都", [c for c in CITIES if c not in SAITAMA]), "11": ("埼玉県", SAITAMA)}
DAYS = "月火水木金土日"

# 診療科のまとめ（画面の絞り込み）。1施設が複数に入る。順番は画面の並び
GROUPS = [
    ("脳神経内科", r"(?<!小児)神経内科|頭痛|脳卒中"),  # 旧名の神経内科を含む。「神経科」は精神科の旧い呼び方なので精神へ
    ("脳神経外科", r"脳神経外科|脳外科"),
    ("内科", r"^(一般|総合|漢方|老年|老人|高齢者|女性|感染症|アレルギー疾患)?内科($|\()|総合診療|総合内科"),
    ("整形外科", r"整形外科"),
    ("眼科", r"眼科"),
    ("皮膚科", r"皮膚"),
    ("耳鼻咽喉科", r"耳鼻|咽喉|頭頸部"),
    ("小児科", r"小児科|小児内科|新生児|小児神経|発達・神経"),
    ("精神・心療内科", r"精神|心療|神経科"),
    ("循環器", r"循環器|心臓"),
    ("消化器・肛門", r"消化器|胃腸|肝臓|胆|大腸|肛門|内視鏡|食道"),
    ("呼吸器", r"呼吸器|気管食道"),
    ("糖尿病・内分泌", r"糖尿病|内分泌|代謝|脂質"),
    ("腎臓・透析", r"腎|透析"),
    ("泌尿器科", r"泌尿器"),
    ("産婦人科", r"産科|婦人科"),
    ("外科", r"^(一般|小児|血管|消化器|呼吸器|心臓血管|循環器|内視鏡|肝臓|大腸・肛門|小児)?外科($|\()|乳腺|甲状腺外科"),
    ("血液・腫瘍", r"血液|腫瘍|化学療法"),
    ("リハビリ", r"リハビリ"),
    ("リウマチ・アレルギー", r"リウマチ|アレルギー|膠原病"),
    ("放射線・麻酔・病理", r"放射線|麻酔|ペイン|病理|臨床検査|疼痛"),
    ("美容・形成", r"美容|形成"),
]
# 一般の患者がかかれない可能性が高い施設（既定では隠し、チェックで出す）
CLOSED = re.compile(
    r"(特別養護|養護老人|老人ホーム|特養|老人保健|老健|介護医療院|ケアセンター|デイサービス|(?<!クリ)ホーム(医務|診療|内|附属)|"
    r"医務室|健康管理(室|センター|科)|保健管理|診療室$|社内|本社|工場|事業所|支社|健康保険組合|共済組合|健康支援|"
    r"保健所|保健センター|休日|夜間急|急患|急病|応急|献血|血液センター|検診(センター|所)|健診(センター|所|プラザ)|"
    r"刑務所|少年院|鑑別所|拘置|自衛隊|駐屯地|駐とん|警察|消防|大学(保健|健康|診療所)|学校|学園(診療|医務|保健)|障害者支援|療護|福祉園|福祉センター|"
    r"児童相談|乳児院|療育センター)")


def nfkc(s):
    return unicodedata.normalize("NFKC", s or "").strip()


def key(s):
    s = re.sub(r"^(医療法人|社会医療法人|一般社団法人|一般財団法人|公益財団法人|公益社団法人|社会福祉法人|学校法人)?(社団|財団)?", "", nfkc(s))
    s = re.sub(r".*会[ 　]+(?=\S)", "", s)
    return re.sub(r"[\s・･\-‐－ー,.、。()（）&'’]", "", s).lower().replace("ヶ", "ケ").replace("ヵ", "ケ")


def rows(path):
    if path.endswith(".zip"):
        z = zipfile.ZipFile(path)
        n = [x for x in z.namelist() if x.lower().endswith(".csv")]
        assert len(n) == 1, n
        f = io.TextIOWrapper(z.open(n[0]), encoding="utf-8-sig", newline="")
    else:
        f = open(path, encoding="utf-8-sig", newline="")
    return csv.DictReader(f)


def col(header, *pats):
    for p in pats:
        for h in header:
            if re.search(p, h):
                return h
    raise SystemExit("列が見つかりません: %s / %s" % (pats, header))


def hm(s):
    m = re.match(r"^\s*(\d{1,2}):?(\d{2})", nfkc(s))
    if not m:
        return None
    v = int(m[1]) * 60 + int(m[2])
    return v if 0 <= v <= 1440 else None


B36 = "0123456789abcdefghijklmnopqrstuvwxyz"


def b36(n):
    return B36[n // 36] + B36[n % 36]


BEDS = [("一般", "一般病床"), ("療養", "療養病床"), ("精神", "精神病床"), ("感染症", "感染症病床"), ("結核", "結核病床")]


def load(a_fac, a_hrs, hosp):
    """施設票と診療時間票を読み、診療圏の施設だけを返す"""
    fac, it = {}, rows(a_fac)
    H = it.fieldnames
    c_id, c_nm = col(H, r"^ID$", "ID"), col(H, "^正式名称$", "名称")
    c_ad, c_la, c_lo = col(H, "^所在地$", "所在地(?!座標)"), col(H, "緯度"), col(H, "経度")
    c_url, c_pref = col(H, "ホームページ"), col(H, "都道府県コード")
    bc = [(s, next((h for h in H if h.startswith(p)), None)) for s, p in BEDS] if hosp else []
    for r in it:
        if r[c_pref].strip() not in PREF:
            continue
        pref, cities = PREF[r[c_pref].strip()]
        ad = nfkc(r[c_ad]).replace("(改行)", " ").replace(pref, "", 1).strip()
        city = next((c for c in cities if ad.startswith(c)), None)
        if not city:
            continue
        beds = [(s, int(float(r[h]))) for s, h in bc if h and re.match(r"^\d+(\.0)?$", (r[h] or "").strip())]
        fac[r[c_id]] = dict(id=r[c_id], name=re.sub(r"\s+", " ", nfkc(r[c_nm]).replace("(改行)", " ")), city=city, addr=ad[len(city):].strip(), hosp=hosp,
                            la=float(r[c_la] or 0), lo=float(r[c_lo] or 0), url=nfkc(r[c_url]), D={},
                            beds="・".join("%s%d" % x for x in beds if x[1]),
                            wk={d: "".join(r["決まった週に休診（定期週）第%d週（%s）" % (n, d)] or "_" for n in range(1, 6)) for d in DAYS})
    it = rows(a_hrs)
    H = it.fieldnames
    h_id, h_dn = col(H, r"^ID$", "ID"), col(H, "診療科目名")
    dc = {d: (col(H, r"^%s.*診療.*開始" % d), col(H, r"^%s.*診療.*終了" % d)) for d in DAYS}
    for r in it:
        if r[h_id] not in fac:
            continue
        S = fac[r[h_id]]["D"].setdefault(nfkc(r[h_dn]), set())
        for i, d in enumerate(DAYS):
            s, e = hm(r[dc[d][0]]), hm(r[dc[d][1]])
            if s is not None and e is not None and e > s:
                S.add((i, s, e))
    print("病院" if hosp else "診療所", len(fac), Counter(f["city"] for f in fac.values()))
    return list(fac.values())


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    asof = "2026-12-01"
    html = open(INDEX, encoding="utf-8").read()
    pick = lambda n: json.loads(re.search(r"^const %s = (.*?);?\s*$" % n, html, re.M)[1])
    CL, ADDR = pick("CLINICS"), pick("ADDR")

    assert len(a) == 6, __doc__
    facs = load(a[0], a[1], 0) + load(a[2], a[3], 1)
    kos = KO.read(a[4:], dict(PREF.values()))
    rest = KO.join(facs, kos)
    for f in facs:
        if f["id"] in FIX:
            f.update(FIX[f["id"]])
            f["ak"], f["fm"] = KO.addr_key(f["addr"]), KO.forms(f["name"])
            print("公式サイトに合わせた", f["name"], f["addr"])
    print("厚生局の一覧", len(kos), "／一覧に無い施設", sum(not f["k"] for f in facs), "／医療情報ネットに無い保険医療機関（足す）", len(rest))
    for k in rest:
        facs.append(dict(id="", name=k["name"], city=k["city"], addr=KO.kan2num(k["addr"]), hosp=k["hosp"], la=0, lo=0, url="", k=k,
                         D={d: set() for d in k["dep"]}, beds="・".join("%s%d" % (b[0] or "一般", b[1]) for b in k.get("bed", []) if b[1]) if k["hosp"] else "", wk={},
                         ak=k["ak"], fm=k["fm"]))
    # 脳神経系の個別調査（CLINICS）との対応づけ：名称と番地、または電話番号
    tel = lambda t: re.sub(r"\D", "", t or "")
    pairs = []
    for ci, c in enumerate(CL):
        ca = re.sub(r"^(東京都|埼玉県)", "", c["address"])
        ca = ca[len(c["city"]):] if ca.startswith(c["city"]) else ca
        ak, fm = KO.addr_key(ca), KO.forms(c["name"])
        for fi, f in enumerate(facs):
            if f["city"] != c["city"]:
                continue
            q = KO.sim(fm, f["fm"])
            t = bool(f["k"] and tel(f["k"]["tel"]) and tel(f["k"]["tel"]) == tel(c["phone"]))
            if (t and q > .3) or (ak == f["ak"] and q > .5) or (q > .92 and ak[0] == f["ak"][0]):
                pairs.append((q + t + (ak == f["ak"]), ci, fi))
    n_of, done = {}, set()
    for _, ci, fi in sorted(pairs, reverse=True):
        if ci not in done and fi not in n_of:
            n_of[fi] = ci
            done.add(ci)

    gre = [(g, re.compile(p)) for g, p in GROUPS]
    names, out, other = Counter(), [], Counter()
    for fi, f in enumerate(facs):
        D = f["D"]
        for n in D:
            names[n] += 1
            if not any(p.search(n) for _, p in gre):
                other[n] += 1
        prec = 0
        if not (35.5 < f["la"] < 35.9 and 139.1 < f["lo"] < 139.8):
            f["la"], f["lo"], prec = *town(ADDR, f["city"], "".join(f["ak"])), 1
        f["prec"] = prec
        f["n"] = n_of.get(fi, -1)
        stop = bool(f["k"] and f["k"]["st"] == "休止")
        noins = f["k"] is None
        f["why"] = 4 if stop else 1 if not f["hosp"] and CLOSED.search(f["name"]) else 2 if noins else 0
        if f["n"] >= 0 and f["why"] in (1, 2):
            f["why"] = 0
        f["closed"] = 1 if f["why"] else 0
        f["tel"] = f["k"]["tel"] if f["k"] else ""
        out.append(f)
    print("科名", len(names), "まとめに入らない科名", other.most_common(40))
    print("座標なし→町の中心", sum(f["prec"] for f in out), "／一般外来でない可能性", sum(f["closed"] for f in out))
    print("神経系180施設のうち対応づかないもの", [(c["city"], c["name"]) for i, c in enumerate(CL) if i not in done])
    print("隠す理由（1=名称 2=保険医療機関の一覧に無い 4=休止）", Counter((f["why"], f["hosp"]) for f in out))

    # 科の並びは前のデータの順を保ち、新しい科名を後ろに足す（画面の並びを変えないため）
    old = [n for n in pick("KC")["dep"] if n in names]
    dn = old + [n for n, _ in names.most_common() if n not in old]
    di = {n: i for i, n in enumerate(dn)}
    R = []
    for f in sorted(out, key=lambda f: (CITIES.index(f["city"]), f["addr"], f["name"])):
        sc, wk = sched(f, di)
        R.append([short(f["name"]), CITIES.index(f["city"]), f["addr"], round(f["la"], 5), round(f["lo"], 5),
                  f["url"] if re.match(r"^https?://[^\s\"<>]+$", f["url"]) else "", f["tel"], sc, f["closed"] | f["prec"] << 1 | f["hosp"] << 2 | f["why"] << 3, f["n"], f["id"][3:]]
                 + ([f["beds"], wk] if wk else [f["beds"]] if f["beds"] else []))
    KC = dict(asof=asof, city=CITIES, pref={c: "埼玉県" for c in SAITAMA}, dep=dn, grp=[[g, [i for i, n in enumerate(dn) if p.search(n)]] for g, p in gre], rows=R)
    KC["nx"] = [i for i in range(len(CL)) if i not in done]  # 神経系のうち、どちらの公的一覧にも見当たらない施設
    KC["grp"].append(["その他", [di[n] for n in other]])
    js = json.dumps(KC, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    print("データ", len(js.encode()), "bytes")
    if "--dry" in sys.argv:
        return
    html, k = re.subn(r"^const KC = .*$", lambda m: "const KC = " + js + ";", html, flags=re.M)
    assert k == 1
    open(INDEX, "w", encoding="utf-8").write(html)


def sched(f, di):
    """診療時間の列（同じ時間割の科をまとめたもの）と、週により診療する曜日の文"""
    bys, op = defaultdict(list), set()
    for n, S in f["D"].items():
        slots = defaultdict(int)
        for d, s, e in S:
            slots[(s, e)] |= 1 << d
            op.add(d)
        bys["".join("%02x%s%s" % (mk, b36(s // 5), b36(e // 5)) for (s, e), mk in sorted(slots.items()))].append(di[n])
    sc = [[sorted(v), k] for k, v in sorted(bys.items(), key=lambda x: (not x[0], -len(x[1]), x[0]))]
    # 週によって違う曜日：5週とも 0/1 が入っているものだけ使う（1=診療。定義書どおり）
    wk = "、".join("%s曜は第%s週のみ" % (DAYS[d], "・".join(str(n + 1) for n in range(5) if w[n] == "1"))
                  for d in sorted(op) for w in [f["wk"].get(DAYS[d], "")] if re.match(r"^[01]{5}$", w) and "0" in w and "1" in w)
    return sc, wk


def short(n):
    """先頭の法人名を外した名称（後ろに施設名が残るときだけ）"""
    m = re.match(r"^(?:特定|社会)?(?:医療法人|(?:一般|公益)?(?:社団|財団)法人|社会福祉法人)(?:社団|財団)?\s*\S*\s+(\S.{2,})$", n)
    return m[1] if m else n


KN = ["", "一", "二", "三", "四", "五", "六", "七", "八", "九", "十"]


def town(ADDR, city, addr):
    T = ADDR[city]
    m = re.match(r"^(\D+?)(\d+)", addr)
    if m:
        t, n = m[1].strip(), int(m[2])
        k = t + (KN[n] if n <= 10 else "") + "丁目"
        if k in T:
            return T[k]
    c = [v for k, v in T.items() if addr.startswith(re.sub(r"[一二三四五六七八九十]+丁目$", "", k))]
    c = c or list(T.values())
    return [round(sum(x[i] for x in c) / len(c), 5) for i in (0, 1)]


if __name__ == "__main__":
    main()
