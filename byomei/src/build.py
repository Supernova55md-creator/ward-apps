#!/usr/bin/env python3
"""病名登録アシスト（byomei）を組み立てる。
使い方: python3 byomei/src/build.py [版]
  src/drugs.txt（薬→病名の辞書）と src/template.html から byomei/index.html を作る。
  共通ブロック（wc-sum・wc-clear）は iken/index.html から取り、KEYS とヘッダーのセレクタだけ書き換える。
"""
import json, os, re, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
ROOT = os.path.dirname(APP)
VERSION = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()

drugs, ids = [], set()
for ln, line in enumerate(open(os.path.join(HERE, "drugs.txt"), encoding="utf-8"), 1):
    line = line.rstrip("\n").strip()
    if not line or line.startswith("#"):
        continue
    f = [x.strip() for x in line.split("|")]
    while len(f) < 7:
        f.append("")
    cat, g, brands, dz, note, alias, scope = f[:7]
    assert g and dz, "line %d" % ln
    assert g not in ids, "dup %s (line %d)" % (g, ln)
    ids.add(g)
    dl = []
    for z in dz.split(";"):
        z = z.strip()
        if not z:
            continue
        n, _, t = z.partition("=")
        it = {"n": n.strip(), "t": t.strip()}
        if re.search(r"適応外|審査上認められる", t): it["o"] = 1  # 適応外使用（コピーにも印を付ける）
        dl.append(it)
    drugs.append({"id": g, "c": cat, "g": g,
                  "b": [b.strip() for b in brands.split(",") if b.strip()],
                  "dz": dl, "nt": note, "sc": scope,
                  "a": [a.strip() for a in alias.split(",") if a.strip()]})

# ---- 薬価基準収載品目リスト（master.tsv）：品名の呼び名 → 成分名・薬効分類、成分名 → 辞書の薬 ----
import unicodedata
NF = lambda s: unicodedata.normalize("NFKC", s).replace(" ", "").replace("\u3000", "")
SALT = re.compile(r"(\(遺伝子組換え\)|\(遺伝子組換え.*?\)|塩酸塩|ベシル酸塩|マレイン酸塩|メシル酸塩|酒石酸塩|フマル酸塩|コハク酸塩|臭化水素酸塩|硫酸塩|リン酸塩|リン酸エステル|酢酸エステル|酢酸塩|クエン酸塩|トシル酸塩|シュウ酸塩|乳酸塩|ヒドロキシナフトエ酸塩|カルシウム|ナトリウム|カリウム|マグネシウム|水和物|エキス|エステル|プロピオン酸|塩酸|二|L-|d-|dl-)$")
def core(x):
    x = NF(re.sub(r"（[^）]*）", "", x))
    for _ in range(4):
        y = SALT.sub("", x)
        if y == x or len(y) < 3: break
        x = y
    return x
YK = {}
for line in open(os.path.join(HERE, "yakkou.tsv"), encoding="utf-8"):
    if line.startswith("#") or not line.strip(): continue
    a, b = line.rstrip("\n").split("\t"); YK[a] = b
# ---- 剤形の範囲：辞書の薬がどの区分（内・注・外）と薬効コードの製剤を指すか ----
# 飲み薬と点眼・貼り薬・注射を取り違えないため、薬価リストの区分と薬効コード（4桁）で決める。
# drugs.txt の7列目に「区分:薬効コードの先頭」を書けば、それを優先する（例：内:2190、外:264）。「-」は薬価リストの一般名からはつながない（商品名・規格だけで決める薬）
# 貼り薬・坐剤でも全身に効かせるもの（TDS）は局所にしない（template.html の TDS にも同じものを渡す）
TDS = ["ロチゴチン", "リバスチグミン", "ドネペジル", "フェンタニル", "ブプレノルフィン", "ビソプロロール", "オキシブチニン", "ニトログリセリン",
       "硝酸イソソルビド", "ツロブテロール", "ブロナンセリン", "グラニセトロン", "エメダスチン", "エストラジオール", "ニコチン", "ロピニロール", "ドンペリドン", "デスモプレシン"]
ROUTE = [(r"点眼", ["外:13"]), (r"点鼻", ["外:132", "外:24"]), (r"吸入", ["外:22"]), (r"貼付", ["外:"]), (r"外用", ["外:26", "外:12", "外:25", "外:27", "外:21"]),
         (r"口腔用", ["外:23", "外:62", "内:"]), (r"含嗽", ["外:22", "外:23"]), (r"注|重積", ["注:"]), (r"内服|内用|単剤|高用量", ["内:"])]
def is_local(ing, k, yj):
    # 局所に使う外用薬（点眼・塗り薬・湿布・吸入・点鼻・注腸・腟など）。坐剤など全身に効くものは含めない
    if k != "外" or any(ing.startswith(t) for t in TDS) or (ing.startswith("ミコナゾール") and yj.startswith("62")): return False
    return bool(re.match(r"(12|13|22|23|25|26|27|28|62|63|79|71|72|73)", yj))
MROWS = []
for line in open(os.path.join(HERE, "master.tsv"), encoding="utf-8"):
    if line.startswith("#") or not line.strip(): continue
    MROWS.append(line.rstrip("\n").split("\t"))
def scopes(d):
    if d["sc"] == "-": return []
    if d["sc"]: return [x.strip() for x in d["sc"].split(",")]
    par = "".join(re.findall(r"（([^）]*)）", d["g"]))
    for pat, v in ROUTE:
        if re.search(pat, par): return v
    out = set()
    for b in d["b"]:
        n = NF(b)
        for k, yj, ing, name in MROWS:
            nn = NF(name)
            if len(nn) >= 2 and (nn == n or (len(nn) >= 3 and n.startswith(nn) and len(n) - len(nn) <= 3)): out.add((k, yj, ing))
    # 同じ成分の飲み薬・注射・坐剤も引き受ける（（注）（貼付）など剤形つきの項目が別にある区分は、そちらに任せる）
    comps = compsof(d["g"])
    same = {(k, yj, ing) for k, yj, ing, _ in MROWS if len(ing.split("・")) == len(comps) and all(any(matchc(a, c) for c in comps) for a in ingc(ing, yj)) and all(any(matchc(a, c) for a in ingc(ing, yj)) for c in comps)}
    out |= same
    nonlocal_ = {x for x in out if not is_local(x[2], x[0], x[1])}
    # 飲み薬・注射の項目は、同じ成分・同じ商品名の点眼・塗り薬・湿布・吸入まで引き受けない（吸入や塗り薬しかない薬はそのまま）
    brandlocal = [x for x in out - same if is_local(x[2], x[0], x[1])]
    if nonlocal_: out = nonlocal_ | ({x for x in brandlocal} if not [x for x in out - same if x in nonlocal_] and brandlocal else set())
    sib = {sc[0] for o in drugs if o is not d and base0(o["g"]) == base0(d["g"]) and "（" in o["g"] and not o["sc"] for pat, v in ROUTE if re.search(pat, "".join(re.findall(r"（([^）]*)）", o["g"]))) for sc in v}
    keep = {x for x in out if x[0] not in sib or x[0] == "外"}
    r = sorted({"%s:%s" % (k, yj) for k, yj, _ in keep})
    return r or ["内:"]
def base0(g): return re.sub(r"（[^）]*）", "", g)
METAL = re.compile(r"アスパラギン酸|塩化|グルコン酸|ヨウ化|炭酸|乳酸")
def onec(c): return NF(re.sub(r"水和物$", "", NF(c))) if METAL.search(c) else core(c)
def compsof(g): return [onec(c) for c in base0(g).split("・")]
# 皮下注を助ける添加の成分（ボルヒアルロニダーゼ）は成分として数えない
def ingc(ing, yj): return [onec(c) for c in ing.split("・") if not c.startswith("ボルヒアルロニダーゼ") or "・" not in ing]
def matchc(ic, dc):
    return ic == dc or ic.startswith(dc) or (len(dc) >= 8 and dc in ic)
CUR = []
for d in drugs:
    # カルシウム・カリウムなど、塩の部分が成分そのものの薬（薬効32x）は塩を落とさない
    comps = compsof(d["g"])
    d["ks"] = scopes(d)
    CUR.append((d["id"], comps, d["ks"]))
def inscope(sc, k, yj): return any(x[0] == k and yj.startswith(x[2:]) for x in sc)
def pick(cands, k, yj):
    same = [c for c in cands if inscope(c[2], k, yj)]
    # 薬効コードまで書いてある項目を優先
    same.sort(key=lambda c: -max(len(x) for x in c[2] if x[0] == k and yj.startswith(x[2:])))
    return same[0][0] if same else None
# 薬の名前ではない語（用途・対象）。品名の先頭から切り出されて呼び名になってしまうもの
GENERIC = {"W/V", "w/v", "カプセル", "経口", "経口用", "調剤", "調剤用", "小児", "小児用", "幼児", "幼児用", "治療", "治療用", "診断", "診断用", "輸血", "輸血用", "麻酔", "麻酔用", "含嗽", "含嗽用", "消毒", "消毒用", "健胃", "薬", "薬用", "注射用", "吸入用", "外用", "内服", "点滴", "静注"}
MI, MIX, MB = [], {}, {}
for k, yj, ing, b in MROWS:
    key = ing + "|" + k + "|" + yj
    if key not in MIX:
        ics = ingc(ing, yj)
        ids = []
        # 配合剤は成分の並び順が違っても同じ薬とみなす
        full = [c for c in CUR if len(c[1]) == len(ics) > 1 and all(any(matchc(a, bb) for bb in c[1]) for a in ics) and all(any(matchc(a, bb) for a in ics) for bb in c[1])]
        if full:
            ids = [x for x in [pick(full, k, yj)] if x]
        elif len(ics) == 1:
            cs = [c for c in CUR if len(c[1]) == 1 and matchc(ics[0], c[1][0])]
            if cs:
                L = max(len(c[1][0]) for c in cs)
                i = pick([c for c in cs if len(c[1][0]) == L], k, yj)
                if i: ids.append(i)
        MIX[key] = len(MI)
        MI.append([ing, yj, k, ids])
        cr = onec(ing) if "・" not in ing else core(ing)
        if len(cr) >= 3: MB.setdefault(cr, set()).add(MIX[key])
    if NF(b) in GENERIC: continue
    if len(NF(b)) >= 3 or (len(b) >= 2 and re.fullmatch(r"[一-龥]+", b)):
        MB.setdefault(NF(b), set()).add(MIX[key])
# 4成分以上にまたがる呼び名（「ソリタ」「ハイ」など）は照合に使わない
def narrow(b, v):
    # 「テルミサルタン」のように単剤と配合剤の両方に出る呼び名は、単剤だけにつなぐ
    if len(v) > 1:
        single = [i for i in v if "・" not in MI[i][0] and core(MI[i][0]).startswith(core(b)[:max(3, len(core(b)) - 2)])]
        if single: return set(single)
    return v
MBL, DROPPED = [], []
for b, v in sorted(MB.items()):
    v = narrow(b, v)
    if len(set(MI[i][0] for i in v)) <= 3: MBL.append([b, sorted(v)])
    else: DROPPED.append(b)
nmap = sum(1 for m in MI if m[3])
for m in MI:
    if is_local(m[0], m[2], m[1]): m.append(1)
print("master:", len(MI), "成分（区分・薬効別）,", len(MBL), "呼び名,", nmap, "成分が辞書の薬につながる。使わない呼び名：", " ".join(DROPPED))
MASTER = {"i": MI, "b": MBL, "y": YK}
SYSTEMIC = ["ミダゾラム（口腔用）", "亜鉛", "ビサコジル", "モルヒネ"]
for d in drugs:
    sc = d.pop("ks"); d.pop("sc")
    d["v"] = sc[0][0] if sc else "内"
    d["ks"] = sc
    g = re.sub(r"（[^）]*）", "", d["g"])
    if d["g"] in SYSTEMIC or any(g.startswith(t) for t in TDS): d["s"] = 1
    elif sc and all(x[0] == "外" for x in sc) and not re.search(r"坐剤", d["g"]): d["x"] = 1
# ---- 併用禁忌の表（ci.tsv）と、併用禁忌の有無まで読んだ成分（ci_checked.tsv） ----
CKED, PART = {}, []
for line in open(os.path.join(HERE, "ci_checked.tsv"), encoding="utf-8"):
    if line.startswith("#") or not line.strip(): continue
    f = line.rstrip("\n").split("\t")
    t = NF(re.sub(r"（[^）]*）", "", f[0]))
    if len(f) > 5 and f[5]: PART.append(t)
    else: CKED[t] = f[2]
def known(tok):
    t = NF(re.sub(r"[@$*].*$", "", tok))
    if "（" in tok: return any(d["g"] == tok for d in drugs)
    return any(any(NF(c).startswith(t) for c in re.sub(r"（[^）]*）", "", g).split("・")) or NF(g.replace("・", "")).startswith(t.replace("・", "")) for g in ALLG)
NOPRE = lambda x: re.sub(r"^(dl|DL|d|D|l|L)-(?!アスパラ)", "", x)
ALLG = [d["g"] for d in drugs] + sorted({NOPRE(NF(m[0])) for m in MI})
CI, NOTLISTED, SRCS = [], set(), []
for line in open(os.path.join(HERE, "ci.tsv"), encoding="utf-8"):
    if line.startswith("#") or not line.strip(): continue
    f = line.rstrip("\n").split("\t")
    bad = [t for t in f[:2] if not known(t)]
    if bad: NOTLISTED.update(bad); continue
    CI.append(f[:6])
print("併用禁忌の表:", len(CI), "組、読んだ成分", len(CKED), "、部分", PART, "。薬価リストにも辞書にも無いため入れなかった相手：", "、".join(sorted(NOTLISTED)))
CIDATA = {"p": CI, "k": sorted(CKED), "part": PART}
# ---- 処方の見直しルール（review.txt） ----
# 科の名前は、かかりつけ検索（referral/src/build.py の GROUPS）と同じ呼び方にする
DEPTS = ["脳神経内科", "脳神経外科", "循環器", "呼吸器", "消化器・肛門", "糖尿病・内分泌", "腎臓・透析", "泌尿器科", "外科", "整形外科", "眼科", "産婦人科"]
ref = os.path.join(ROOT, "referral", "src", "build.py")
if os.path.exists(ref):
    gsrc = open(ref, encoding="utf-8").read()
    for x in DEPTS: assert '("%s",' % x in gsrc, "かかりつけ検索に無い科の名前：" + x
for d in drugs:
    m = re.match(r"〔([^〕]+)〕(.*)$", d.get("nt", ""))
    if m:
        assert m.group(1) in DEPTS, "drugs.txt の科の名前：" + m.group(1)
        d["nk"], d["nt"] = DEPTS.index(m.group(1)), m.group(2)
REVIEW = []
for ln, line in enumerate(open(os.path.join(HERE, "review.txt"), encoding="utf-8"), 1):
    line = line.rstrip("\n")
    if not line.strip() or line.startswith("#"): continue
    f = line.split("|")
    while len(f) < 8: f.append("")
    typ, lvl, ttl, mem, msg, src, dep, cond = [x.strip() for x in f[:8]]
    assert lvl in ("crit", "warn", "info", "-") and cond in ("", "preg", "lact"), "review line %d" % ln
    if typ == "pair":
        a, b = mem.split(">>")
        mem = [[t.strip() for t in a.split(",") if t.strip()], [t.strip() for t in b.split(",") if t.strip()]]
    else:
        mem = [[t.strip() for t in mem.split(",") if t.strip()]]
    ru = {"t": typ, "l": lvl, "h": ttl, "m": mem, "s": msg, "r": src}
    if dep:
        ks = [x.strip() for x in dep.split(",")]
        for x in ks: assert x in DEPTS, "review line %d：科の名前 %s" % (ln, x)
        ru["k"] = [DEPTS.index(x) for x in ks]
        for grp in mem:
            assert len(set(grp)) == len(grp), "review line %d：対象の重なり %s" % (ln, [t for t in grp if grp.count(t) > 1])
            for tok in grp:
                if not any(any(NF(c).startswith(NF(tok)) for c in re.sub(r"（[^）]*）", "", g).split("・"))
                           for g in [d["g"] for d in drugs] + [m[0] for m in MI]):
                    print("  注意：辞書にも品目リストにも無い対象（line %d）：%s" % (ln, tok))
    if cond: ru["c"] = cond
    REVIEW.append(ru)
print("review rules:", len(REVIEW), "（うち科ごと", sum(1 for x in REVIEW if x.get("k")), "）")
for i, x in enumerate(DEPTS): print("  ", x, sum(1 for y in REVIEW if i in y.get("k", [])))

src = open(os.path.join(ROOT, "iken", "index.html"), encoding="utf-8").read()
blk = re.search(r"<!-- wc-sum:start.*?<!-- wc-clear:end -->", src, re.S).group(0)
blk = blk.replace('var KEYS=["iken-nav-v2"];', 'var KEYS=["byomei-v1"];')
assert 'var KEYS=["byomei-v1"];' in blk

tpl = open(os.path.join(HERE, "template.html"), encoding="utf-8").read()
data = json.dumps(drugs, ensure_ascii=False, separators=(",", ":"))
assert "</script" not in data.lower()
mdata = json.dumps(MASTER, ensure_ascii=False, separators=(",", ":"))
assert "</script" not in mdata.lower()
rdata = json.dumps(REVIEW, ensure_ascii=False, separators=(",", ":"))
data = json.dumps(drugs, ensure_ascii=False, separators=(",", ":"))
html = tpl.replace("__DEPTS__", json.dumps(DEPTS, ensure_ascii=False)).replace("__TDS__", json.dumps(TDS, ensure_ascii=False)).replace("__REVIEW__", rdata).replace("__CI__", json.dumps(CIDATA, ensure_ascii=False, separators=(",", ":"))).replace("__MASTER__", mdata).replace("__DATA__", data).replace("__VERSION__", VERSION).replace("__WCBLOCKS__", blk)
open(os.path.join(APP, "index.html"), "w", encoding="utf-8").write(html)
print("byomei/index.html", len(html), "bytes,", len(drugs), "drugs, version", VERSION)
