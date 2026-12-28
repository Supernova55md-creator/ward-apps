"""関東信越厚生局「コード内容別医療機関一覧表」（医科。東京都と埼玉県の xlsx。埼玉県は「歯科併設」が別の zip）を読み、医療情報ネットの施設に対応づける。

電話番号を補い、保険医療機関の一覧にあるか（＝保険診療の外来か）を確かめ、
医療情報ネットに無い保険医療機関を足すために使う（build.py から呼ぶ）。
"""
import difflib, io, re, unicodedata, zipfile
from collections import defaultdict

KN = {c: i for i, c in enumerate("〇一二三四五六七八九")}
# 標榜科の略号（一覧表の表記）→ 科名。略号でないものはそのまま使う
AB = {"内": "内科", "小": "小児科", "外": "外科", "整外": "整形外科", "形外": "形成外科", "美外": "美容外科", "皮": "皮膚科", "ひ": "泌尿器科",
      "皮ひ": "皮膚泌尿器科", "耳い": "耳鼻咽喉科", "気食": "気管食道科", "眼": "眼科", "産婦": "産婦人科", "産": "産科", "婦": "婦人科", "精": "精神科", "神": "神経科", "神内": "神経内科",
      "脳外": "脳神経外科", "脳内": "脳神経内科", "循": "循環器内科", "消": "消化器内科", "胃": "胃腸内科", "呼": "呼吸器内科", "呼内": "呼吸器内科", "呼外": "呼吸器外科",
      "心外": "心臓血管外科", "心内": "心療内科", "小外": "小児外科", "リハ": "リハビリテーション科", "放": "放射線科", "麻": "麻酔科", "アレ": "アレルギー科", "リウ": "リウマチ科",
      "こう": "肛門外科", "性": "性病科", "歯": "歯科", "歯外": "歯科口腔外科", "矯歯": "矯正歯科", "小歯": "小児歯科", "糖内": "糖尿病内科", "循内": "循環器内科", "消内": "消化器内科", "胃内": "胃腸内科", "病理": "病理診断科", "臨床": "臨床検査科", "救命": "救急科", "他": ""}


def nfkc(s):
    return unicodedata.normalize("NFKC", str(s or "")).strip()


def kan2num(s):
    """一丁目・二十三番 などの漢数字だけを数字にする（町名の数字は触らない）"""
    def f(m):
        t = m[1]
        if "十" in t:
            a, b = t.split("十", 1)
            v = (KN[a] if a else 1) * 10 + (KN[b] if b else 0)
        else:
            v = int("".join(str(KN[c]) for c in t))
        return "%d%s" % (v, m[2])
    return re.sub(r"([〇一二三四五六七八九十]+)(丁目|番地|番|号)", f, s)


def addr_key(a):
    """町名＋番地の数字（最大3つ）。例：境南町1-26-1"""
    a = kan2num(re.sub(r"[‐－―−ー–—ｰ]", "-", nfkc(a).replace("ヶ", "ケ").replace("ヵ", "ケ")))
    a = re.sub(r"(\d)\s*(丁目|番地の|番地|番|号|の)\s*(?=\d)", r"\1-", re.sub(r"\s+(?=\d)", "", a))
    m = re.match(r"^(\D+?)(\d+(?:-\d+){0,2})", a)
    return (m[1].replace("大字", "").replace("字", ""), m[2]) if m else (a[:6], "")


CORP = r"(特定|社会)?医療法人(社団|財団)?|(一般|公益)(社団|財団)法人|社会福祉法人|学校法人|独立行政法人|国立研究開発法人|宗教法人|株式会社|有限会社|生活協同組合|医社|\(医\)"


# 施設の種類や科名だけの言葉（これしか残らない形は比べない）
GEN = r"clinic|クリニツク|ファミリー|レディース|ウ[イィ]メンズ|美容|・|クリニック|医院|診療所|病院|附属|付属|医務室|内科|外科|小児科|眼科|皮膚科|皮フ科|耳鼻咽喉科|耳鼻科|整形|胃腸科|循環器|消化器|呼吸器|脳神経|婦人科|泌尿器科|メンタル|在宅|こども|ホーム|院$"


def forms(name):
    """名称の比べ方：全体と、法人名を外した後ろの部分"""
    n = nfkc(name).translate(str.maketrans("ヶヵ髙﨑惠會醫莊", "ケケ高崎恵会医荘")).replace("醫院", "医院").lower()
    n = re.sub(r"\(.*?\)", " ", n) if not n.startswith("(医)") else n
    n = re.sub(CORP, " ", n)
    p = [x for x in re.split(r"[\s　]+", n) if x]
    z = lambda s: re.sub(r"[\s・･\-‐－―ー,.、。&'’]", "", s)
    out = {z("".join(p[i:])) for i in range(len(p))}
    out |= {re.sub(r"^.{1,8}?会(?=.{4,})", "", x) for x in set(out)}
    return {x for x in out if len(re.sub(GEN, "", x)) >= 2} or {z("".join(p)) or z(n)}


def sim(a, b):
    return max(1.0 if x == y else 0.93 if min(len(x), len(y)) >= 5 and (x in y or y in x) else difflib.SequenceMatcher(None, x, y).ratio()
               for x in a for y in b)


def core(fm):
    """科名や施設の種類を除いた名前（中野、石井 など）"""
    return {c for c in (re.sub(GEN, "", x) for x in fm) if len(c) >= 2}


def read(paths, cities):
    """cities は {都道府県名: [市区]}。paths は「医科」と「医科（歯科併設）」の zip"""
    out = []
    for path in paths:
        z = zipfile.ZipFile(path)
        for pre, pref in (("131", "東京都"), ("111", "埼玉県"), ("112", "埼玉県")):
            for i in z.infolist():
                if i.filename.split("/")[-1].startswith(pre):
                    L = sheet(z.read(i), pref, cities[pref])
                    n = 0
                    for k in L:
                        # 歯科併設の表は、医科の表と同じ施設がもう一度出てくることがある。同じ電話・名称なら科だけ足す
                        same = next((o for o in out if o["city"] == k["city"] and o["tel"] and o["tel"] == k["tel"] and o["fm"] & k["fm"]), None) if pre == "112" else None
                        if same:
                            same["dep"] += [d for d in k["dep"] if d not in same["dep"]]
                            n += 1
                        else:
                            out.append(k)
                    print("厚生局", i.filename.split("/")[-1][:3], pref, len(L), "／重複", n)
    return out


def sheet(data, pref, cities):
    import openpyxl
    ws = openpyxl.load_workbook(io.BytesIO(data), read_only=True).worksheets[0]
    out, cur = [], None
    for r in ws.iter_rows(values_only=True):
        r = [str(x) if x is not None else "" for x in r] + [""] * 10
        if re.match(r"^\d+$", r[0].strip()) and re.search(r"\d,\d", r[1]):
            ad = re.sub(r"^〒?[\d\-‐－―]+", "", nfkc(r[3])).replace(pref, "", 1)
            city = next((c for c in cities if ad.startswith(c)), None)
            cur = None
            if city:
                cur = dict(code=r[1], name=re.sub(r"\s+", " ", nfkc(r[2])), city=city, addr=ad[len(city):].strip(), tel=nfkc(r[4]), hosp=int("診療所" not in r[9]), dep=[], st="")
                out.append(cur)
                r8 = [r[8]]
            else:
                continue
        elif cur is None:
            continue
        else:
            r8 = [r[8]]
        for s in r8:
            s = nfkc(s)
            if re.match(r"^(一般|療養|精神|結核|感染|その他)?(\(.*?\))?\s*\d+$", s):
                b = re.match(r"^(\D*?)\s*(\d+)$", s)
                cur.setdefault("bed", []).append((b[1].strip(), int(b[2])))
            elif s:
                cur["dep"] += [x.replace("消火器", "消化器") for x in s.split() if x and not re.match(r"^(一般|療養|精神病床|結核|感染)?(\(.*\))?\d*$", x)]
        if r[9].strip() in ("現存", "休止"):
            cur["st"] = r[9].strip()
    for k in out:
        k["dep"] = [AB.get(d, d) for d in dict.fromkeys(k["dep"]) if AB.get(d, d)]
        k["ak"], k["fm"] = addr_key(k["addr"]), forms(k["name"])
    return out


def join(facs, kos):
    """facs の各施設に f["k"]（対応する一覧表の施設）を付ける。残った一覧表の施設を返す"""
    by = defaultdict(list)
    for k in kos:
        by[k["city"]].append(k)
    for f in facs:
        f["ak"], f["fm"], f["k"] = addr_key(f["addr"]), forms(f["name"]), None
    pairs = []
    for i, f in enumerate(facs):
        for k in by[f["city"]]:
            if k["hosp"] != f["hosp"]:
                continue
            same_no = f["ak"] == k["ak"]
            same_town = f["ak"][0] == k["ak"][0]
            if not (same_town or f["fm"] & k["fm"]):
                continue
            s = sim(f["fm"], k["fm"])
            if same_no and s < .9 and core(f["fm"]) & core(k["fm"]):
                s = .9
            two = same_town and f["ak"][1].split("-")[:2] == k["ak"][1].split("-")[:2]
            if (same_no and s >= .8) or (two and s >= .8) or (same_town and s >= .8) or (s >= .999 and f["fm"] & k["fm"]):
                pairs.append((s + (.5 if same_no else .3 if two else .1 if same_town else 0), i, k))
    pairs.sort(key=lambda x: -x[0])
    used = set()
    for sc, i, k in pairs:
        if facs[i]["k"] is None and id(k) not in used:
            facs[i]["k"] = k
            used.add(id(k))
    return [k for k in kos if id(k) not in used]
