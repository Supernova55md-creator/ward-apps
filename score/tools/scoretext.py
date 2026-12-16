#!/usr/bin/env python3
"""スコア計算ナビ（score）：権利のある尺度の設問文（平文 JSON）を暗号化して score/index.html に埋め込む道具。

  鍵ファイルで暗号化: SCORE_KEYFILE=<score-key.json> python3 score/tools/scoretext.py encrypt <平文.json> [score/index.html]
                      （2026-12-16〜の既定。鍵ファイルが無ければ新しく作る。鍵ファイルは公開リポジトリ・院内一式に置かない）
  暗号化して埋め込む: SCORE_PASS=… python3 score/tools/scoretext.py encrypt <平文.json> [score/index.html]  （旧：パスフレーズ方式）
  解読して確かめる:   SCORE_KEYFILE=… または SCORE_PASS=… python3 score/tools/scoretext.py decrypt <出力.json> [score/index.html]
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


def load_keyfile(p, create=False):
    """score-key.json {v:1,app:"score",kind:"key",kid,k}。kid は鍵の SHA-256 の先頭12桁（16進）"""
    import hashlib
    if not os.path.exists(p):
        assert create, "鍵ファイルがありません：" + p
        raw = os.urandom(32)
        o = {"v": 1, "app": "score", "kind": "key", "kid": hashlib.sha256(raw).hexdigest()[:12],
             "k": base64.b64encode(raw).decode(), "note": "病棟ナビ スコア計算ナビ（設問の全文）の鍵。公開の場所・院内の共有フォルダに置かない"}
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(o, f)
        print("新しい鍵ファイルを作りました：" + os.path.basename(p))
    o = json.load(open(p))
    assert o.get("app") == "score" and o.get("kind") == "key", "スコア計算ナビの鍵ファイルではありません"
    raw = base64.b64decode(o["k"])
    assert len(raw) == 32 and hashlib.sha256(raw).hexdigest()[:12] == o["kid"], "鍵ファイルが壊れています"
    return raw, o["kid"]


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
    kf = os.environ.get("SCORE_KEYFILE")
    pw = os.environ.get("SCORE_PASS")
    if not pw and not kf:
        sys.exit("環境変数 SCORE_KEYFILE（鍵ファイルの場所）か SCORE_PASS を入れてください\n" + __doc__)
    html = open(html_p, encoding="utf-8").read()
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if cmd == "decrypt":
        enc = read_enc(html)
        assert enc, "暗号文がまだ埋め込まれていません"
        if enc.get("kdf") == "AES-KEY":
            assert kf, "この暗号文は鍵ファイル方式です（SCORE_KEYFILE）"
            raw, kid = load_keyfile(kf)
            assert kid == enc["kid"], "鍵ファイルが今の暗号文の鍵ではありません"
            o = json.loads(AESGCM(raw).decrypt(base64.b64decode(enc["iv"]), base64.b64decode(enc["ct"]), None))
        else:
            o = decrypt(enc, pw)
        open(path, "w", encoding="utf-8").write(json.dumps(o, ensure_ascii=False, indent=1))
        print("wrote", path)
    elif cmd == "encrypt" and kf:
        payload = normalize(json.load(open(path, encoding="utf-8")), os.path.dirname(os.path.abspath(path)))
        n = check_plain(payload)
        raw, kid = load_keyfile(kf, create=True)
        iv = os.urandom(12)
        ct = AESGCM(raw).encrypt(iv, json.dumps(payload, ensure_ascii=False).encode(), None)
        enc = {"v": 1, "app": "score", "kdf": "AES-KEY", "kid": kid,
               "iv": base64.b64encode(iv).decode(), "ct": base64.b64encode(ct).decode()}
        js = json.dumps(enc, separators=(",", ":"))
        html = BLOCK.sub(lambda m: m.group(1) + js + m.group(3), html, count=1)
        open(html_p, "w", encoding="utf-8").write(html)
        print("埋め込みました：設問文 %d 項目（鍵ファイル方式 kid %s）。APP_VER と sw.js の VERSION を上げてから公開する" % (n, kid))
    elif cmd == "encrypt":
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
