#!/usr/bin/env python3
"""スコア計算ナビ（score）：権利のある尺度の設問文（平文 JSON）を暗号化して score/index.html に埋め込む道具。

  暗号化して埋め込む: SCORE_PASS=… python3 score/tools/scoretext.py encrypt <平文.json> [score/index.html]
  解読して確かめる:   SCORE_PASS=… python3 score/tools/scoretext.py decrypt <出力.json> [score/index.html]
  雛形を作る:         python3 score/tools/scoretext.py template <出力.json> [4]  （4 を付けると MMSE・MoCA-J・PDQ-8・ESS・PDSS-2 の雛形 score/src/qtext-template_4.json）

- 形式は lab・ext と同じ：AES-256-GCM／PBKDF2-SHA256 60万回。{"v":1,"app":"score","kdf","it","salt","iv","ct"}。
- 埋め込み先は index.html の <!-- score-qtext:start --> 〜 <!-- score-qtext:end --> の間の <script id="qenc">。
- 既に暗号文があれば salt を引き継ぐ（「この端末で記憶する」を選んだ端末は、同じパスフレーズなら次に開いたとき自動で新しい設問文を読む）。
- パスフレーズは環境変数 SCORE_PASS で渡す（リポジトリ・コード・コミットに書かない。Claude にも渡さない）。
- 平文 JSON（設問文の全文）は公開リポジトリに置かない。保存先は使う人が選ぶ（リポジトリの外）。
- 平文の形は2通りどちらでもよい（暗号化の前に下の normalize で1つの形にそろえる）：
  a) 雛形 qtext-template_4.json の形：items が [{"no","id","label","points","text","options":[…]}, …] の並び
  b) {"v":1,"scales":{"mmse":{"intro":"…","items":{"ot":"設問文…",…},"opts":{"ot":["選択肢0の文",…]}},…}}
  キー（尺度 id・項目 id）は雛形と同じ。_ で始まるキー・label・points は参考で、暗号文には入れない。空の text は入れない。
"""
import base64, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEF_HTML = os.path.join(os.path.dirname(HERE), "index.html")
BLOCK = re.compile(r'(<script type="application/json" id="qenc">)(.*?)(</script>)', re.S)


def key(pw, salt, it):
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives import hashes
    return PBKDF2HMAC(hashes.SHA256(), 32, salt, it).derive(pw.encode())


def read_enc(html):
    m = BLOCK.search(html)
    assert m, "index.html に qenc の埋め込み場所がありません"
    return json.loads(m.group(2) or "null")


def decrypt(enc, pw):
    """暗号文 → 平文の dict（karte_hook からも使う）"""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    import unicodedata
    pw = unicodedata.normalize("NFC", pw)
    pt = AESGCM(key(pw, base64.b64decode(enc["salt"]), enc["it"])).decrypt(
        base64.b64decode(enc["iv"]), base64.b64decode(enc["ct"]), None)
    return json.loads(pt)


IMG_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".svg": "image/svg+xml"}


def img_uri(ref, base):
    """図：平文 JSON からの相対パス（または data: URI）→ data URI。図は設問文と一緒に暗号化される"""
    if ref.startswith("data:image/"):
        return ref
    fp = ref if os.path.isabs(ref) else os.path.join(base or ".", ref)
    mt = IMG_TYPES.get(os.path.splitext(fp)[1].lower())
    assert mt, "図の形式は png・jpg・webp・svg だけ：" + ref
    return "data:%s;base64,%s" % (mt, base64.b64encode(open(fp, "rb").read()).decode())


def normalize(o, base=None):
    """雛形（items が並び）でも辞書でも {"v":1,"scales":{id:{"intro","items":{id:文},"opts":{id:[…]},"imgs":{id:[data URI…]}}}} にそろえる。
    図は items の各項目の "imgs": ["figs/x.jpg", …]（平文 JSON からの相対パス）。base は平文 JSON のあるフォルダ"""
    out = {"v": 1, "scales": {}}
    for sid, sc in (o.get("scales") or {}).items():
        if sid.startswith("_") or not isinstance(sc, dict):
            continue
        items, opts, imgs = {}, dict(sc.get("opts") or {}), {}
        src = sc.get("items") or {}
        if isinstance(src, list):
            for it in src:
                if it.get("text"):
                    items[it["id"]] = it["text"]
                if any(it.get("options") or []):
                    opts[it["id"]] = list(it["options"])
                if it.get("imgs"):
                    imgs[it["id"]] = [img_uri(r, base) for r in it["imgs"]]
        else:
            items = {k: v for k, v in src.items() if v}
        opts = {k: v for k, v in opts.items() if any(v)}
        if items or opts or imgs or sc.get("intro"):
            out["scales"][sid] = {"intro": sc.get("intro") or "", "items": items, "opts": opts}
            if imgs:
                out["scales"][sid]["imgs"] = imgs
    return out


def check_plain(o):
    assert isinstance(o, dict) and isinstance(o.get("scales"), dict) and o["scales"], "scales がない"
    n = sum(1 for s in o["scales"].values() for v in (s.get("items") or {}).values() if v)
    return n


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    cmd, path = sys.argv[1], sys.argv[2]
    html_p = sys.argv[3] if len(sys.argv) > 3 and sys.argv[1] != "template" else DEF_HTML
    if cmd == "template":
        tp = os.path.join(os.path.dirname(HERE), "src", "qtext-template_4.json" if sys.argv[3:4] == ["4"] else "qtext-template.json")
        open(path, "w", encoding="utf-8").write(open(tp, encoding="utf-8").read())
        print("wrote", path); return
    pw = os.environ.get("SCORE_PASS")
    if not pw:
        sys.exit("環境変数 SCORE_PASS にパスフレーズを入れてください\n" + __doc__)
    html = open(html_p, encoding="utf-8").read()
    if cmd == "decrypt":
        enc = read_enc(html)
        assert enc, "暗号文がまだ埋め込まれていません"
        open(path, "w", encoding="utf-8").write(json.dumps(decrypt(enc, pw), ensure_ascii=False, indent=1))
        print("wrote", path)
    elif cmd == "encrypt":
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        import unicodedata
        payload = normalize(json.load(open(path, encoding="utf-8")), os.path.dirname(os.path.abspath(path)))
        n = check_plain(payload)
        old = read_enc(html)
        salt = base64.b64decode(old["salt"]) if old else os.urandom(16)
        it = old["it"] if old else 600000
        iv = os.urandom(12)
        ct = AESGCM(key(unicodedata.normalize("NFC", pw), salt, it)).encrypt(iv, json.dumps(payload, ensure_ascii=False).encode(), None)
        enc = {"v": 1, "app": "score", "kdf": "PBKDF2-SHA256", "it": it, "salt": base64.b64encode(salt).decode(),
               "iv": base64.b64encode(iv).decode(), "ct": base64.b64encode(ct).decode()}
        js = json.dumps(enc, separators=(",", ":"))
        html = BLOCK.sub(lambda m: m.group(1) + js + m.group(3), html, count=1)
        open(html_p, "w", encoding="utf-8").write(html)
        print("埋め込みました：設問文 %d 項目（salt %s）。APP_VER と sw.js の VERSION を上げてから公開する" % (n, "引き継ぎ" if old else "新規"))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
