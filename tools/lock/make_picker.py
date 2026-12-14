#!/usr/bin/env python3
"""図などを内蔵した個人用ファイル（パスワード付きHTML）の「作成ツール」を、図を入れずに作る。

使い方: python3 tools/lock/make_picker.py <単体版.html> <アプリ名> <変数名> <図ファイルの kind> <図ファイル名> <出力ファイル名> <作成ツールの出力先.html>
  例:   python3 tools/lock/make_picker.py karte-dist/MMTナビ.html MMTナビ __MMT_FIGS__ mmtnavi-figs mmt-figs.json MMTナビ_図入り_Mac.html /tmp/MMTナビ図入り_作成ツール_Mac.html
        python3 tools/lock/make_picker.py karte-dist/神経所見アトラス.html 神経所見アトラス __SIGN_FIGS__ signatlas-figs sign-figs.json 神経所見アトラス_図入り_Mac.html /tmp/神経所見アトラス図入り_作成ツール_Mac.html

- make_builder.py と違い、作成ツールに図（元データ）を入れない。開いた人が手元の図ファイルを選び、パスワードを入れると、
  JSON を window.<変数名> として </head> 直前に埋め込み、gzip して暗号化（PBKDF2-SHA256 60万回＋AES-256-GCM）した HTML を保存する。
- 単体版は tools/karte.py で作る（幅700px以上ならマウスでも左右2列。Mac のブラウザでもそのまま使える）。
- 作成ツールにも出力にも本の図を入れないので、作成ツール自体は図を含まない。ただし出力（図入り）と図ファイルは公開リポジトリ・院内に置かない。
"""
import json, os, re, sys
D = os.path.dirname(os.path.abspath(__file__))
app, name, var, kind, jname, fname, out = sys.argv[1:8]
assert re.fullmatch(r"__[A-Z_]+__", var), "変数名は __MMT_FIGS__ の形"
html = open(app, encoding="utf-8").read()
assert "</head>" in html and ("window." + var) in html, "単体版のHTMLに window.%s を使う処理がありません" % var
m = re.search(r'APP_VER\s*=\s*"([^"]+)"', html)
ver = m.group(1) if m else "不明"
loader = open(os.path.join(D, "loader.html"), encoding="utf-8").read()
loader = loader.replace("MMTナビ（図入り・個人用）", name + "（図入り・個人用）").replace("<h1>MMTナビ（図入り）</h1>", "<h1>" + name + "（図入り）</h1>")
js = lambda s: json.dumps(s, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
t = open(os.path.join(D, "picker_tpl.html"), encoding="utf-8").read()
for k, v in (("__APP__", name), ("__JSON__", jname), ("__VER__", ver), ("__FNAME__", fname), ("__VAR__", var), ("__KIND__", kind)):
    t = t.replace(k, v)
t = t.replace("__APPHTML__", js(html)).replace("__LOADER__", js(loader))
open(out, "w", encoding="utf-8").write(t)
print("作成ツール", out, len(t.encode()), "bytes / アプリの版", ver)
