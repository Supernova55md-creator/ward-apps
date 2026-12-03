#!/usr/bin/env python3
"""脳卒中二次予防ナビ（ssp）を組み立てる。
使い方: python3 ssp/src/build.py [版]
  ../byomei/src/master.tsv（厚労省 薬価基準収載品目リストから作った 品名→成分名）から、
  二次予防に関わる薬（抗血栓・降圧・脂質・糖尿病・PPI・NSAIDs など）だけを抜き出して辞書にし、
  src/template.html に埋め込んで ssp/index.html を作る。共通ブロック（wc-sum・wc-clear）は iken/index.html から取る。
"""
import json, os, re, sys, datetime, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
ROOT = os.path.dirname(APP)
VERSION = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()
NF = lambda s: unicodedata.normalize("NFKC", s).replace(" ", "").replace("　", "")

# 成分名（先頭一致）→ 分類。分類コードはテンプレートの CLS と対応
CMAP = [
 # 抗血小板（脳梗塞の再発予防に使うもの）
 ("アスピリン", "ap_asa"), ("クロピドグレル", "ap_clo"), ("プラスグレル", "ap_pra"), ("シロスタゾール", "ap_cil"),
 ("チクロピジン", "ap_tic"), ("チカグレロル", "ap_tica"), ("サルポグレラート", "ap_sar"),
 # 抗凝固
 ("ワルファリン", "ac_vka"), ("ダビガトラン", "ac_dab"), ("リバーロキサバン", "ac_riv"), ("アピキサバン", "ac_api"), ("エドキサバン", "ac_edo"),
 # 降圧
 ("アムロジピン", "ccb"), ("ニフェジピン", "ccb"), ("ベニジピン", "ccb"), ("アゼルニジピン", "ccb"), ("シルニジピン", "ccb"),
 ("エホニジピン", "ccb"), ("ニルバジピン", "ccb"), ("バルニジピン", "ccb"), ("フェロジピン", "ccb"), ("マニジピン", "ccb"),
 ("ニソルジピン", "ccb"), ("ニトレンジピン", "ccb"), ("アラニジピン", "ccb"), ("ニカルジピン", "ccb"),
 ("ジルチアゼム", "ccbn"), ("ベラパミル", "ccbn"),
 ("ロサルタン", "arb"), ("カンデサルタン", "arb"), ("バルサルタン", "arb"), ("テルミサルタン", "arb"), ("オルメサルタン", "arb"),
 ("イルベサルタン", "arb"), ("アジルサルタン", "arb"),
 ("サクビトリルバルサルタン", "arni"),
 ("エナラプリル", "acei"), ("イミダプリル", "acei"), ("ペリンドプリル", "acei"), ("リシノプリル", "acei"), ("カプトプリル", "acei"),
 ("テモカプリル", "acei"), ("トランドラプリル", "acei"), ("キナプリル", "acei"), ("デラプリル", "acei"), ("ベナゼプリル", "acei"), ("シラザプリル", "acei"),
 ("トリクロルメチアジド", "thz"), ("ヒドロクロロチアジド", "thz"), ("インダパミド", "thz"), ("クロルタリドン", "thz"), ("メフルシド", "thz"), ("ベンチルヒドロクロロチアジド", "thz"),
 ("スピロノラクトン", "mra"), ("エプレレノン", "mra"), ("エサキセレノン", "mra"), ("フィネレノン", "mra"),
 ("ビソプロロール", "bb"), ("カルベジロール", "bb"), ("メトプロロール", "bb"), ("アテノロール", "bb"), ("プロプラノロール", "bb"),
 ("アロチノロール", "bb"), ("セリプロロール", "bb"), ("ベタキソロール", "bb"), ("ラベタロール", "bb"), ("ナドロール", "bb"),
 ("ドキサゾシン", "alpha"), ("テラゾシン", "alpha"), ("プラゾシン", "alpha"), ("ブナゾシン", "alpha"), ("ウラピジル", "alpha"),
 ("フロセミド", "loop"), ("アゾセミド", "loop"), ("トラセミド", "loop"),
 ("ヒドララジン", "bpo"), ("メチルドパ", "bpo"), ("クロニジン", "bpo"), ("アリスキレン", "bpo"),
 # 脂質
 ("アトルバスタチン", "st_hi"), ("ロスバスタチン", "st_hi"), ("ピタバスタチン", "st_hi"),
 ("プラバスタチン", "st_std"), ("シンバスタチン", "st_std"), ("フルバスタチン", "st_std"),
 ("エゼチミブ", "eze"), ("エボロクマブ", "pcsk9"), ("アリロクマブ", "pcsk9"), ("インクリシラン", "inc"), ("ベムペド酸", "bemp"),
 ("ペマフィブラート", "fib"), ("フェノフィブラート", "fib"), ("ベザフィブラート", "fib"),
 ("イコサペント酸", "epa"), ("オメガ-3脂肪酸", "epa"),
 # 糖尿病
 ("メトホルミン", "dm_met"),
 ("シタグリプチン", "dm_dpp4"), ("ビルダグリプチン", "dm_dpp4"), ("アログリプチン", "dm_dpp4"), ("リナグリプチン", "dm_dpp4"),
 ("テネリグリプチン", "dm_dpp4"), ("アナグリプチン", "dm_dpp4"), ("サキサグリプチン", "dm_dpp4"), ("トレラグリプチン", "dm_dpp4"), ("オマリグリプチン", "dm_dpp4"),
 ("イプラグリフロジン", "dm_sglt2"), ("ダパグリフロジン", "dm_sglt2"), ("ルセオグリフロジン", "dm_sglt2"), ("トホグリフロジン", "dm_sglt2"),
 ("カナグリフロジン", "dm_sglt2"), ("エンパグリフロジン", "dm_sglt2"),
 ("リラグルチド", "dm_glp1"), ("エキセナチド", "dm_glp1"), ("リキシセナチド", "dm_glp1"), ("デュラグルチド", "dm_glp1"), ("セマグルチド", "dm_glp1"), ("チルゼパチド", "dm_glp1"),
 ("ピオグリタゾン", "dm_tzd"),
 ("グリメピリド", "dm_su"), ("グリクラジド", "dm_su"), ("グリベンクラミド", "dm_su"),
 ("ナテグリニド", "dm_gl"), ("ミチグリニド", "dm_gl"), ("レパグリニド", "dm_gl"),
 ("アカルボース", "dm_agi"), ("ボグリボース", "dm_agi"), ("ミグリトール", "dm_agi"),
 ("イメグリミン", "dm_imeg"), ("インスリン", "dm_ins"),
 # 胃粘膜保護（抗血栓薬と）
 ("オメプラゾール", "ppi"), ("エソメプラゾール", "ppi"), ("ランソプラゾール", "ppi"), ("ラベプラゾール", "ppi"), ("ボノプラザン", "ppi"),
 # NSAIDs（内用のみ）
 ("ロキソプロフェン", "nsaid"), ("セレコキシブ", "nsaid"), ("ジクロフェナク", "nsaid"), ("イブプロフェン", "nsaid"), ("ナプロキセン", "nsaid"),
 ("メロキシカム", "nsaid"), ("ロルノキシカム", "nsaid"), ("エトドラク", "nsaid"), ("インドメタシン", "nsaid"), ("ザルトプロフェン", "nsaid"), ("アセメタシン", "nsaid"),
 # DOACの用量に関わる P-gp 阻害薬など
 ("キニジン", "pgp"), ("エリスロマイシン", "pgp"), ("シクロスポリン", "pgp"), ("クラリスロマイシン", "pgp"), ("イトラコナゾール", "pgp"),
]
CMAP.sort(key=lambda x: -len(x[0]))
# 成分名（塩・水和物を除いた呼び名）
SALT = re.compile(r"(\(遺伝子組換え\)|\[.*?\]|塩酸塩|ベシル酸塩|マレイン酸塩|メシル酸塩|酒石酸塩|フマル酸塩|コハク酸塩|臭化水素酸塩|硫酸塩|リン酸塩|酢酸塩|クエン酸塩|トシル酸塩|メタンスルホン酸塩|安息香酸塩|カルシウム|ナトリウム|カリウム|マグネシウム|水和物|エテキシラート|メドキソミル|シレキセチル|プロピレングリコール|エチル|アルギニン|L-|ナトリウム)$")
def core(x):
    x = NF(re.sub(r"（[^）]*）|\([^)]*\)", "", x))
    for _ in range(5):
        y = SALT.sub("", x)
        if y == x: break
        x = y
    return x

def classify(comp, kubun, yj):
    c = NF(comp)
    for k, v in CMAP:
        if c.startswith(NF(k)):
            if v == "ap_asa" and not yj.startswith("3399"): return None   # 鎮痛用のアスピリンは除く
            if v == "nsaid" and kubun != "内": return None
            if v == "pgp" and kubun not in ("内", "注"): return None
            if v.startswith("dm_ins") and kubun != "注": return None
            if v == "ccb" and NF(k) == "ニカルジピン" and kubun == "注": return "ccbiv"
            return v
    return None

rows = {}
for line in open(os.path.join(ROOT, "byomei", "src", "master.tsv"), encoding="utf-8"):
    if line.startswith("#") or not line.strip(): continue
    k, yj, ing, b = line.rstrip("\n").split("\t")
    if k == "外": continue
    comps = ing.split("・")
    cls = [classify(c, k, yj) for c in comps]
    if not any(cls): continue
    gen = [core(c) for c in comps]
    key = (b, ing, k)
    rows[key] = {"b": b, "g": gen, "c": cls, "k": k}

# 品目リストに呼び名がない・呼び名が違う主な製品を手で足す（成分の一般名は自動で別名になる）
EXTRA = [
 ("バイアスピリン", ["アスピリン"], ["ap_asa"], "内"), ("バファリン配合錠A81", ["アスピリン"], ["ap_asa"], "内"),
 ("アスピリン腸溶", ["アスピリン"], ["ap_asa"], "内"),
]
for b, g, c, k in EXTRA:
    rows[(b, "・".join(g), k)] = {"b": b, "g": g, "c": c, "k": k}

# 辞書：呼び名 → 製剤（成分・分類）
D = []
for r in rows.values():
    D.append([r["b"], r["g"], r["c"], r["k"]])
# 一般名（成分名）そのものも呼び名として入れる（単剤のみ）
seen = set(NF(x[0]) for x in D)
gens = {}
for r in rows.values():
    if len(r["g"]) == 1 and r["c"][0]:
        gens.setdefault((r["g"][0], r["k"]), r["c"][0])
for (g, k), c in gens.items():
    if len(g) >= 3:
        D.append([g, [g], [c], k])
u={}
for x in D:
    u.setdefault((NF(x[0]), x[3], tuple(x[1])), x)
D = list(u.values())
D.sort(key=lambda x: (-len(NF(x[0])), x[0]))
print("dict entries:", len(D), " classes:", sorted(set(c for x in D for c in x[2] if c)))

src = open(os.path.join(ROOT, "iken", "index.html"), encoding="utf-8").read()
blk = re.search(r"<!-- wc-sum:start.*?<!-- wc-clear:end -->", src, re.S).group(0)
blk = blk.replace('var KEYS=["iken-nav-v2"];', 'var KEYS=["ssp-v1"];')
blk = blk.replace('var SRC=[".wc-none"];', 'var SRC=["#sumBox"];')
assert 'var KEYS=["ssp-v1"];' in blk and 'var SRC=["#sumBox"];' in blk

tpl = open(os.path.join(HERE, "template.html"), encoding="utf-8").read()
data = json.dumps(D, ensure_ascii=False, separators=(",", ":"))
assert "</script" not in data.lower()
html = tpl.replace("__DICT__", data).replace("__VERSION__", VERSION).replace("__WCBLOCKS__", blk)
open(os.path.join(APP, "index.html"), "w", encoding="utf-8").write(html)
print("ssp/index.html", len(html), "bytes, version", VERSION)
