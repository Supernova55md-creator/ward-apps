#!/usr/bin/env python3
"""アプリ間リンクと更新内容の記録（wc-log）を点検する。アプリからは読み込まない。公開の前に回す。

使い方:  python3 tools/link_check.py                 （リポジトリの全アプリ）
        python3 tools/link_check.py <karte出力フォルダ> （karte.py --all の出力の KARTE_LINKS も確かめる）

やること:
  a. 各アプリの index.html の ../<slug>/（#… 付きも）・data-xl・["slug/","名前"] の配列・appLink("slug","名前") の
     リンク先のアプリが実在するか（<slug>/index.html がある）。                         → 無ければエラー
  b. リンクの文字が、相手アプリの <title> か入口 index.html の一覧の名前と一致するか。
     比べるときは括弧（（…）・(…)）の中、<small> の説明、末尾の「へ」「を開く」「で確認」「›」「→」などの付け足し・空白を除く。
     相手の名前をそのまま含む文（「提出先は○○」など）は一致とみなす。aria-label があればそれで比べる。
     文字に ${…} や + を含む（組み立てる）もの、文字が無いもの（アイコンだけ）は比べない。    → 合わなければエラー
  c. wc-log（<script type="application/json" id="wc-log">）が無いアプリ、先頭の版と APP_VER が違うアプリ。 → 警告のみ
  d. 引数で karte.py --all の出力フォルダを渡したら、各ファイルの window.KARTE_LINKS の先が同じフォルダにあるか。 → 無ければエラー
終了コード：エラーがあれば 1、警告だけなら 0。
"""
import html as H, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {"mac"}
VER_RE = re.compile(r'\bAPP_?VER\s*=\s*["\'](ver[0-9.]+_\d{4}-\d{2}-\d{2}[a-z]?)["\']')


def apps():
    return sorted(d for d in os.listdir(ROOT) if d not in SKIP and os.path.isfile(os.path.join(ROOT, d, "index.html")))


def read(p):
    return open(p, encoding="utf-8").read()


def text_of(s):
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", H.unescape(s)).strip()


def base(s):
    s = re.sub(r"<small\b.*?</small>", "", s, flags=re.S)  # 名前の下の小さな説明は比べない
    s = text_of(s)
    s = re.sub(r"（[^（）]*）|\([^()]*\)|〔[^〔〕]*〕", "", s)
    s = re.sub(r"[›»→↗＞>]+", "", s)
    s = re.sub(r"(へ移る|へ|を開く|で確認|で判定|で調べる|を見る|も参照|参照)$", "", s.strip())
    return re.sub(r"[\s　]+", "", s)


def names():
    """slug → 比べる名前の集合（<title> と入口の一覧の名前、それぞれ括弧を除いたもの）"""
    out = {}
    top = read(os.path.join(ROOT, "index.html"))
    for m in re.finditer(r'<li[^>]*>\s*<a href="([a-z0-9]+)/"[^>]*>(.*?)</a>', top, re.S):
        out.setdefault(m.group(1), set()).add(base(m.group(2)))
    for s in apps():
        t = re.search(r"<title>(.*?)</title>", read(os.path.join(ROOT, s, "index.html")), re.S)
        if t:
            out.setdefault(s, set()).add(base(t.group(1)))
    return out


def links(src):
    """(相手slug, リンクの文字 or None, 行番号)"""
    res = []
    def ln(i):
        return src.count("\n", 0, i) + 1
    for m in re.finditer(r'<a\b([^>]*)\bhref=(["\'])\.\./([a-z0-9]+)/(?:#[^"\']*)?\2([^>]*)>(.*?)</a>', src, re.S):
        lab = re.search(r'aria-label=["\']([^"\']+)["\']', m.group(1) + m.group(4))  # 幅の狭いタブなどは aria-label で比べる
        res.append((m.group(3), lab.group(1) if lab else m.group(5), ln(m.start())))
    for m in re.finditer(r'<(\w+)\b[^>]*\bdata-xl=(["\'])\.\./([a-z0-9]+)/[^"\']*\2[^>]*>(.*?)</\1>', src, re.S):
        res.append((m.group(3), m.group(4), ln(m.start())))
    for m in re.finditer(r'\[\s*["\'](?:\.\./)?([a-z0-9]+)/(?:#[^"\']*)?["\']\s*,\s*["\']([^"\']+)["\']\s*\]', src):
        res.append((m.group(1), m.group(2), ln(m.start())))
    for m in re.finditer(r'appLink\(\s*["\']([a-z0-9]+)["\']\s*,\s*["\']([^"\']+)["\']', src):
        res.append((m.group(1), m.group(2), ln(m.start())))
    return res


def main():
    errs, warns = [], []
    have = set(apps())
    nm = names()
    for s in sorted(have):
        p = os.path.join(ROOT, s, "index.html")
        src = read(p)
        for tgt, txt, line in links(src):
            if tgt == s:
                continue
            if tgt not in have:
                # 配列の形は薬の略号などとも重なるので、実在しないものは ../ 付きのときだけエラー
                errs.append(f"a {s}:{line} リンク先が無い：../{tgt}/")
                continue
            if txt is None or "${" in txt or "+" in txt or "'" in txt:
                continue
            t = base(txt)
            if not t or re.fullmatch(r"[\W\d_]*", t):
                continue
            # 名前をそのまま含む文（「提出先は○○」「○○で…を見る →」）も可
            if t not in nm.get(tgt, set()) and not any(n and n in t for n in nm.get(tgt, set())):
                errs.append(f"b {s}:{line} 文字「{text_of(txt)}」が {tgt} の名前（{'／'.join(sorted(nm.get(tgt, [])))}）と合わない")
        # c. wc-log
        v = VER_RE.search(src)
        m = re.search(r'<script type="application/json" id="wc-log">(.*?)</script>', src, re.S)
        if not m:
            warns.append(f"c {s}: wc-log が無い")
        else:
            try:
                log = json.loads(m.group(1))
                top = log[0][0]
            except Exception as e:
                errs.append(f"c {s}: wc-log が読めない（{e}）")
                continue
            if v and top != v.group(1):
                warns.append(f"c {s}: wc-log の先頭 {top} と APP_VER {v.group(1)} が違う")
    # d. カルテ端末版
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if args:
        d = args[0]
        files = set(os.listdir(d))
        for f in sorted(files):
            if not f.endswith(".html"):
                continue
            m = re.search(r"window\.KARTE_LINKS=(\{.*?\});", read(os.path.join(d, f)))
            if not m:
                continue
            from urllib.parse import unquote
            for slug, fn in json.loads(m.group(1)).items():
                if unquote(fn) not in files:
                    errs.append(f"d {f}: KARTE_LINKS の {slug} → {unquote(fn)} が同じフォルダに無い")
    for w in warns:
        print("警告", w)
    for e in errs:
        print("エラー", e)
    print(f"点検 {len(have)} 本：エラー {len(errs)}、警告 {len(warns)}")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
