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
    while len(f) < 6:
        f.append("")
    cat, g, brands, dz, note, alias = f[:6]
    assert g and dz, "line %d" % ln
    assert g not in ids, "dup %s (line %d)" % (g, ln)
    ids.add(g)
    dl = []
    for z in dz.split(";"):
        z = z.strip()
        if not z:
            continue
        n, _, t = z.partition("=")
        dl.append({"n": n.strip(), "t": t.strip()})
    drugs.append({"id": g, "c": cat, "g": g,
                  "b": [b.strip() for b in brands.split(",") if b.strip()],
                  "dz": dl, "nt": note,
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
def variant(d):
    if re.search(r"（注）|（重積）", d["g"]) or any(re.search(r"注$|注射|静注", b) for b in d["b"]): return "注"
    if re.search(r"（貼付）", d["g"]) or any(re.search(r"テープ|パップ|軟膏|貼付", b) for b in d["b"]): return "外"
    return "内"
CUR = []
for d in drugs:
    comps = [core(c) for c in re.sub(r"（[^）]*）", "", d["g"]).split("・")]
    CUR.append((d["id"], comps, variant(d)))
def pick(cands, k):
    # 区分（内用・注射・外用）が同じ製剤を優先。内用・外用の薬を注射だけの辞書項目にはつながない
    if not cands: return None
    same = [c for c in cands if c[2] == k]
    if same: return same[0][0]
    if k in ("内", "外"):
        other = [c for c in cands if c[2] != "注"]
        return other[0][0] if other else None
    return cands[0][0]
def matchc(ic, dc):
    return ic == dc or ic.startswith(dc) or (len(dc) >= 8 and dc in ic)
MI, MIX, MB = [], {}, {}
for line in open(os.path.join(HERE, "master.tsv"), encoding="utf-8"):
    if line.startswith("#") or not line.strip(): continue
    k, yj, ing, b = line.rstrip("\n").split("\t")
    key = ing + "|" + k
    if key not in MIX:
        comps = [core(c) for c in ing.split("・")]
        ids = []
        # 配合剤は成分の並び順が違っても同じ薬とみなす
        full = [c for c in CUR if len(c[1]) == len(comps) > 1 and all(any(matchc(a, bb) for bb in c[1]) for a in comps) and all(any(matchc(a, bb) for a in comps) for bb in c[1])]
        if full:
            ids = [x for x in [pick(full, k)] if x]
        else:
            for a in comps:
                cs = [c for c in CUR if len(c[1]) == 1 and matchc(a, c[1][0])]
                if cs:
                    L = max(len(c[1][0]) for c in cs)
                    i = pick([c for c in cs if len(c[1][0]) == L], k)
                    if i and i not in ids: ids.append(i)
        MIX[key] = len(MI)
        MI.append([ing, yj, k, ids])
        cr = core(ing)
        if len(cr) >= 3: MB.setdefault(cr, set()).add(MIX[key])
    if len(NF(b)) >= 3 or (len(b) >= 2 and re.fullmatch(r"[一-龥]+", b)):
        MB.setdefault(NF(b), set()).add(MIX[key])
# 4成分以上にまたがる呼び名（「ソリタ」「ハイ」など）は照合に使わない
def narrow(b, v):
    # 「テルミサルタン」のように単剤と配合剤の両方に出る呼び名は、単剤だけにつなぐ
    if len(v) > 1:
        single = [i for i in v if "・" not in MI[i][0] and core(MI[i][0]).startswith(core(b)[:max(3, len(core(b)) - 2)])]
        if single: return set(single)
    return v
MBL = []
for b, v in sorted(MB.items()):
    v = narrow(b, v)
    if len(set(MI[i][0] for i in v)) <= 3: MBL.append([b, sorted(v)])
nmap = sum(1 for m in MI if m[3])
print("master:", len(MI), "成分（区分別）,", len(MBL), "呼び名,", nmap, "成分が辞書の薬につながる")
MASTER = {"i": MI, "b": MBL, "y": YK}
# 辞書の薬に、区分（内/注/外）と薬価基準コード先頭4桁を付ける
YJS = {}
for m in MI:
    for i in m[3]: YJS.setdefault(i, set()).add(m[1])
VAR = {c[0]: c[2] for c in CUR}
# 局所に使う薬（貼り薬・塗り薬・点眼・点鼻・吸入）の印 x。飲み薬の注意が局所の薬に出ないようにするために使う。
# 貼り薬でも全身に効かせるもの（TDS）は局所にしない（template.html の TDS にも同じものを渡す）
TDS = ["ロチゴチン", "リバスチグミン", "ドネペジル", "フェンタニル", "ブプレノルフィン", "ビソプロロール", "オキシブチニン", "ニトログリセリン",
       "硝酸イソソルビド", "ツロブテロール", "ブロナンセリン", "グラニセトロン", "エメダスチン", "エストラジオール", "ニコチン"]
# 区分や名前は局所に見えても、全身に効かせるもの・飲み薬。局所の印を付けない
SYSTEMIC = ["ミダゾラム（口腔用）", "亜鉛", "ビサコジル"]
LOCAL = re.compile(r"（(点眼|点鼻|外用|口腔用|吸入|含嗽|貼付)[^）]*）")
KINDS = {}
for m in MI:
    for i in m[3]: KINDS.setdefault(i, set()).add(m[2])
for d in drugs:
    d["v"] = VAR[d["id"]]; d["y"] = sorted(YJS.get(d["id"], []))
    if any(d["g"].startswith(s) for s in TDS): d["s"] = 1
    elif d["g"] in SYSTEMIC: pass
    elif LOCAL.search(d["g"]) or KINDS.get(d["id"], {d["v"]}) == {"外"}: d["x"] = 1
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
html = tpl.replace("__DEPTS__", json.dumps(DEPTS, ensure_ascii=False)).replace("__TDS__", json.dumps(TDS, ensure_ascii=False)).replace("__REVIEW__", rdata).replace("__MASTER__", mdata).replace("__DATA__", data).replace("__VERSION__", VERSION).replace("__WCBLOCKS__", blk)
open(os.path.join(APP, "index.html"), "w", encoding="utf-8").write(html)
print("byomei/index.html", len(html), "bytes,", len(drugs), "drugs, version", VERSION)
