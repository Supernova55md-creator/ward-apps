#!/usr/bin/env python3
"""厚生労働省「薬価基準収載品目リスト」（内用薬・注射薬・外用薬の Excel）から、
品名の呼び名（ブランド名・一般名の部分）→ 成分名・薬効分類 の対応表 master.tsv を作る。
使い方: python3 master_extract.py <内用薬.xlsx> <注射薬.xlsx> <外用薬.xlsx>
  入手先: https://www.mhlw.go.jp/topics/2026/04/tp20260401-01.html（令和8年11月13日適用）
  薬価の改定・新薬収載のときに取り直して作り直す。
出力: master.tsv（区分[内/注/外]・薬価基準収載医薬品コード先頭4桁・成分名・品名の呼び名）
"""
import sys, re, unicodedata, os, openpyxl

N = lambda s: unicodedata.normalize("NFKC", str(s or "")).strip()
CUT = re.compile(r"(OD|錠|カプセル|散|顆粒|細粒|内用|シロップ|ドライシロップ|DS|静注|点滴|皮下注|筋注|注|テープ|パップ|軟膏|クリーム|ゲル|ローション|吸入|点眼|点鼻|坐剤|坐薬|液|配合|「|[0-9]|mg|μg|%|キット|シリンジ|ペン|バッグ|外用|貼付|ゼリー|内服|口腔|徐放|腸溶|チュアブル|エキス|フィルム|水和物|プレフィルド|用|\(|（|スプレー|エアゾール|ディスカス|タービュヘイラー|エリプタ|レスピマット|ブリーズヘラー|ジェル|パッチ|カートリッジ|ソロスター|フレックス|ミリオペン|ペンフィル|LA$|爪$|小児$)")


def base(p):
    p = re.sub(r"^[0-9.]+(mg|μg|g|mL|%)?", "", p)
    p = re.sub(r"^(局|日局|日本薬局方)\s*", "", p).replace("・", "")
    m = CUT.search(p)
    b = p[:m.start()] if m else p
    return re.sub(r"[\s・]", "", b)


def main(files):
    out, seen = [], set()
    for f, k in zip(files, "内注外"):
        ws = openpyxl.load_workbook(f, read_only=True).active
        for r in list(ws.iter_rows(values_only=True))[1:]:
            if not r[1] or not re.match(r"^\d{4}", str(r[1])):
                continue
            if str(r[1])[:2] in ("71", "73"):  # 調剤用薬（カプセル・基剤など）・防腐剤は除く
                continue
            yj, ing, prod = str(r[1])[:4], N(r[2]), N(r[7])
            # 漢方・生薬は「散」「丸」も名前の一部なので、「エキス」より前を呼び名にする
            b = re.sub(r"(エキス|\(|（|「).*$", "", prod).replace(" ", "") if yj.startswith("5") else base(prod)
            key = (k, ing, b)
            if key in seen:
                continue
            seen.add(key)
            out.append("\t".join([k, yj, ing, b]))
    dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), "master.tsv")
    open(dst, "w", encoding="utf-8").write("# 区分\t薬効4桁\t成分名\t品名の呼び名（厚労省 薬価基準収載品目リスト 令和8年11月13日適用から生成）\n" + "\n".join(out) + "\n")
    print(dst, len(out), "rows")


if __name__ == "__main__":
    main(sys.argv[1:4])
