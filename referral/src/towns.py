#!/usr/bin/env python3
"""かかりつけ検索の町名・駅名（index.html の ADDR・KANA・STATIONS・ST_OUT）に市区を足す。build.py より先に動かす。

使い方: python3 referral/src/towns.py <latest.csv> <stations.json>
  足す市区は build.py の CITIES。もう入っている市区は触らない（何度動かしても同じ結果になる）
元データ（リポジトリには入れない）:
  町名と位置・読み: Geolonia 住所データ latest.csv（CC BY 4.0）
    https://github.com/geolonia/japanese-addresses （data/latest.csv）
  駅: open-data-jp-railway-stations の stations.json（駅データ.jp をもとにした公開データ、MIT）
    https://github.com/piuccio/open-data-jp-railway-stations
"""
import csv, json, math, os, re, sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build import CITIES, INDEX, SAITAMA

NEAR = 2500  # 足す市区の町からこの距離（m）までの駅を足す
# 路線の番号 → 画面の路線名（画面では「同じ路線」の印に使う）
LINES = {"11302": "山手線", "11303": "南武線", "11305": "武蔵野線", "11306": "横浜線", "11309": "相模線", "11311": "JR中央線", "11312": "JR中央線", "11313": "JR中央線",
         "11315": "青梅線", "11316": "五日市線", "11317": "八高線", "11321": "埼京線", "11328": "JR中央線", "11333": "湘南新宿ライン",
         "21001": "東武東上本線", "22001": "西武池袋線", "22005": "西武狭山線", "22006": "西武山口線", "22007": "西武新宿線", "22008": "西武拝島線",
         "24001": "京王線", "24002": "京王線", "24003": "京王高尾線", "24007": "京王新線", "25001": "小田急小田原線", "25003": "小田急多摩線",
         "28002": "東京メトロ丸ノ内線", "28004": "東京メトロ東西線", "28005": "東京メトロ千代田線", "28006": "東京メトロ有楽町線", "28010": "東京メトロ副都心線",
         "99301": "都営地下鉄大江戸線", "99304": "都営地下鉄新宿線", "99305": "都電荒川線", "99334": "多摩都市モノレール線"}
SKIP = {"新線新宿"}  # 新宿駅と同じ場所
RENAME = {"遊園地西": "西武園ゆうえんち", "箱根ケ崎": "箱根ヶ崎"}  # 元データが古い駅名のもの（2021年3月改称ほか）
OLD_RENAME = {"西武遊園地": "多摩湖"}  # すでに入っている駅の改称（2021年3月）
# 収録範囲の駅（所在地で確かめたもの）。足した駅・範囲外だった駅のうち、ここにある駅だけを範囲内にする
IN = set("""中野 東中野 新井薬師前 沼袋 野方 都立家政 鷺ノ宮 中野坂上 新中野 中野新橋 中野富士見町 新江古田
矢野口 稲城長沼 南多摩 京王よみうりランド 稲城
聖蹟桜ヶ丘 京王永山 小田急永山 京王多摩センター 小田急多摩センター 多摩センター 唐木田
日野 豊田 百草園 高幡不動 南平 平山城址公園 多摩動物公園 程久保 万願寺 甲州街道
東中神 中神 昭島 拝島 東大和市 桜街道 上北台 西武立川
八王子 西八王子 高尾 八王子みなみ野 片倉 北八王子 小宮 長沼 北野 京王八王子 京王片倉 山田 めじろ台 狭間 高尾山口 南大沢 京王堀之内 松が谷 大塚・帝京大学 中央大学・明星大学
新座 志木 所沢 東所沢 西所沢 新所沢 航空公園 小手指 狭山ヶ丘 下山口 西武球場前 西武園ゆうえんち""".split())


def d(a, b):
    return math.hypot((a[0] - b[0]) * 111000, (a[1] - b[1]) * 90500)


def main():
    html = open(INDEX, encoding="utf-8").read()
    pick = lambda n: json.loads(re.search(r"^const %s = (.*?);?\s*$" % n, html, re.M)[1])
    ADDR, KANA, ST = pick("ADDR"), pick("KANA"), pick("STATIONS")
    new = [c for c in CITIES if c not in ADDR]
    T = defaultdict(dict)
    for r in csv.DictReader(open(sys.argv[1], encoding="utf-8")):
        c = r["市区町村名"]
        if c not in new or r["都道府県名"] != ("埼玉県" if c in SAITAMA else "東京都"):
            continue
        t = re.sub(r"^大字", "", r["大字町丁目名"])
        KANA[c] = r["市区町村名カナ"]
        raw = re.sub(r"[一二三四五六七八九十]+丁目$", "", t)
        kana = re.sub(r"^オオアザ", "", re.sub(r"[\s　]*\d+$", "", r["大字町丁目名カナ"]))
        if kana:  # 大字には読みがない
            KANA[c + "|" + raw] = kana
        if float(r["緯度"] or 0):  # 位置のない丁目は入れない（町の中心で探す）
            T[c][t] = [round(float(r["緯度"]), 5), round(float(r["経度"]), 5)]
        else:
            print("位置なし", c, t)
    for c in new:
        ADDR[c] = dict(sorted(T[c].items()))
        print("町名", c, len(ADDR[c]))
    for s in ST:
        s[0] = OLD_RENAME.get(s[0], s[0])
    near = [ll for c in CITIES[17:] for ll in ADDR[c].values()]
    have, add = {s[0] for s in ST}, {}
    for g in json.load(open(sys.argv[2], encoding="utf-8")):
        for s in g["stations"]:
            n = RENAME.get(s["name_kanji"], s["name_kanji"])
            if s["prefecture"] not in ("11", "13", "14") or n in have | SKIP or n in OLD_RENAME:
                continue
            ll = (s["lat"], s["lon"])
            if min(d(ll, q) for q in near) > NEAR and n != "西武立川":
                continue
            a = add.setdefault(n, [n, round(s["lat"], 5), round(s["lon"], 5), set(), s["prefecture"]])
            a[3].add(LINES[s["ekidata_line_id"]])
    for a in add.values():
        ST.append([a[0], a[1], a[2], sorted(a[3])] + ([{"11": "埼玉県", "14": "神奈川県"}[a[4]]] if a[4] != "13" else []))
    old = set(re.search(r'ST_OUT=new Set\("([^"]*)"', html)[1].split())
    out = [s[0] for s in ST if (s[0] in old or s[0] in add) and s[0] not in IN]
    assert IN <= {s[0] for s in ST}, IN - {s[0] for s in ST}
    print("駅", len(ST), "／足した駅", len(add), "／範囲外の駅", len(out))
    for n, v in (("ADDR", ADDR), ("KANA", KANA), ("STATIONS", ST)):
        s = json.dumps(v, ensure_ascii=False, separators=(",", ":"))
        html, k = re.subn(r"^const %s = .*$" % n, lambda m: "const %s = %s;" % (n, s), html, flags=re.M)
        assert k == 1
    html, k = re.subn(r'ST_OUT=new Set\("[^"]*"', lambda m: 'ST_OUT=new Set("%s"' % " ".join(out), html)
    assert k == 1
    open(INDEX, "w", encoding="utf-8").write(html)


if __name__ == "__main__":
    main()
