"""score のカルテ端末版だけの処理（tools/karte.py が hook(html, app) を呼ぶ）。

A. 共用端末の扱い（2026-12-30〜、いつも入る）
  - localStorage を、このページの中だけのメモリに置き換える（閉じる・再読み込みで消える。ほかのアプリの患者プロファイルも読まない）
  - 前の版が端末に残した score の保存（入力・固定・科の設定）を、開いたときに消す
  - 30分さわらなければ入力を消す／固定（☆）は出さない／説明を院内版の動きに合わせる（index.html の KARTE_NOSTORE）
  - 作成・問い合わせ先は、環境変数 SCORE_OWNER に入れたときだけ画面に出す（院内の情報なので、公開リポジトリに書かない）
B. 設問文：権利のある尺度の設問文を平文で内蔵する。環境変数 SCORE_NOTEXT=1 なら、平文も暗号文も入れない（設問文なし版。用紙で行って点を入れる）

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


MEM = r"""<script>
/* 院内版（カルテ端末）：入力を端末に残さない。score/src/karte_hook.py が追加 */
(function(){
  try{["score-v1","score-set-v1"].forEach(function(k){window.localStorage.removeItem(k);});}catch(e){}
  var m={},s={getItem:function(k){return Object.prototype.hasOwnProperty.call(m,k)?m[k]:null;},setItem:function(k,v){m[k]=String(v);},
    removeItem:function(k){delete m[k];},clear:function(){m={};},key:function(i){return Object.keys(m)[i]||null;}};
  Object.defineProperty(s,"length",{get:function(){return Object.keys(m).length;}});
  try{Object.defineProperty(window,"localStorage",{value:s,configurable:true});}catch(e){}
  window.KARTE_NOSTORE=true;
})();
%s</script>"""


def shared_terminal(html):
    add = ""
    owner = os.environ.get("SCORE_OWNER", "").strip()
    if owner:
        add += "window.KARTE_OWNER=%s;\n" % json.dumps(owner, ensure_ascii=False).replace("</", "<\\/")
    if os.environ.get("SCORE_NOTEXT") == "1":
        add += "window.SCORE_NOTEXT=true;\n"
    html = html.replace("</title>", "</title>\n" + MEM.replace("%s", add), 1)
    html = html.replace("この端末の病棟アプリすべてで共有します。", "このアプリの中だけで使い、閉じると消えます。")
    # 入力クリアの説明。院内版は読み込み直しで全部消えるので、患者プロファイルも一緒に消える
    old = "この画面に入力した内容（この端末に保存された入力途中のデータを含む）を消して、最初の状態に戻します。"
    assert html.count(old) == 1, "score の karte_hook：入力クリアの説明が見つかりません"
    html = html.replace(old, "すべてのスコアの入力と患者プロファイルを消して、最初の状態に戻します。")
    html = html.replace("</head>", "<style>#wcClrDlg .wpChk{display:none!important}</style>\n</head>", 1)
    return html


def hook(html, app):
    html = shared_terminal(html)
    if os.environ.get("SCORE_NOTEXT") == "1":
        html, n = re.subn(r'<script type="application/json" id="qenc">.*?</script>\s*', "", html, flags=re.S)
        assert n == 1, "暗号文の置き場所が見つかりません"
        print("  score：設問文なし版（平文も暗号文も入れない）")
        return html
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
