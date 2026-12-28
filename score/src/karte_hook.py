"""score のカルテ端末版：権利のある尺度の設問文を平文で内蔵する（tools/karte.py が hook(html, app) を呼ぶ）。

平文の入手先（上から順に使う。どちらも無ければ暗号文のまま＝パスフレーズ入力で表示）：
  1. 環境変数 SCORE_QTEXT … 平文 JSON のパス（リポジトリの外に置いたもの）。前に作ったカルテ端末版の .html でもよい（内蔵の設問文をそのまま移す）
  2. 環境変数 SCORE_PASS か SCORE_KEYFILE（鍵ファイル方式、2026-12-16〜）… index.html に埋め込んだ暗号文をビルド時に復号する
出力（karte-dist/ など）は平文を含むので、公開リポジトリにコミットしない（karte-dist/ は .gitignore 済み）。
"""
import importlib.util, json, os, re, sys


def from_karte(path):
    """前のカルテ端末版 HTML から window.SCORE_QTEXT={…}; を取り出す"""
    t = open(path, encoding="utf-8").read()
    m = re.search(r"window\.SCORE_QTEXT\s*=\s*(?=\{)", t)
    assert m, "この HTML には設問文が内蔵されていません：" + os.path.basename(path)
    return json.JSONDecoder().raw_decode(t, m.end())[0]


def hook(html, app):
    plain = None
    spec = importlib.util.spec_from_file_location("scoretext", os.path.join(app, "tools", "scoretext.py"))
    st = importlib.util.module_from_spec(spec); spec.loader.exec_module(st)
    qp = os.environ.get("SCORE_QTEXT")
    if qp:
        if qp.lower().endswith((".html", ".htm")):
            plain = from_karte(qp)  # そろえ済みの形なので、そのまま使う（図も落とさない）
        else:
            plain = st.normalize(json.load(open(qp, encoding="utf-8")), os.path.dirname(os.path.abspath(qp)))  # 雛形の形（items が並び）でもよい
        src = "SCORE_QTEXT"
    elif os.environ.get("SCORE_PASS") or os.environ.get("SCORE_KEYFILE"):
        enc = st.read_enc(html)
        if not enc:
            print("  score：暗号文が埋め込まれていないため、設問の全文なしで作ります")
            return html
        if enc.get("kdf") == "AES-KEY":
            import base64
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
            raw, kid = st.load_keyfile(os.environ["SCORE_KEYFILE"])
            assert kid == enc["kid"], "鍵ファイルが今の暗号文の鍵ではありません"
            plain = json.loads(AESGCM(raw).decrypt(base64.b64decode(enc["iv"]), base64.b64decode(enc["ct"]), None))
            src = "SCORE_KEYFILE で復号"
        else:
            plain = st.decrypt(enc, os.environ["SCORE_PASS"])
            src = "SCORE_PASS で復号"
    if plain is None:
        print("  score：SCORE_QTEXT・SCORE_PASS が無いため、設問文は暗号文のまま（開いてパスフレーズで表示）")
        return html
    assert isinstance(plain.get("scales"), dict), "設問データの形が違います"
    js = json.dumps(plain, ensure_ascii=False).replace("</", "<\\/")
    n = sum(1 for s in plain["scales"].values() for v in (s.get("items") or {}).values() if v)
    print("  score：設問文を平文で内蔵（%s、%d 項目）。この出力はコミットしない" % (src, n))
    return html.replace("</title>", "</title>\n<script>window.SCORE_QTEXT=%s;</script>" % js, 1)
