#!/usr/bin/env python3
"""病棟ナビのアプリから、カルテ端末（院内共有フォルダ）用の単体HTMLを作る。全アプリ共通。

使い方:  python3 tools/karte.py <slug> [出力フォルダ] [--link] [--ver]
        python3 tools/karte.py --all [出力フォルダ] [--ver]
  例:    python3 tools/karte.py setsumei /tmp/karte
        python3 tools/karte.py --all /tmp/karte     （全アプリを一括。アプリ間リンクも付け替える）
出力:   <出力フォルダ>/<アプリの<title>>.html  （既定の出力フォルダは ./karte-dist）
        ファイル名に版を付けない決まった名前（2026-12-14〜）。改訂しても名前が変わらないので、
        院内では同じ名前のファイルを上書きするだけで、ほかのアプリやメニューからのリンクを直さずに済む。
        版は本体の APP_VER / APPVER（"verN_YYYY-MM-DDx"）で、アプリ画面の版表示と、生成時の表示（wrote の行）で確かめる。
        --ver（または環境変数 KARTE_VER_NAME=1）：従来どおり <title>_<版>.html で作る

やること:
  - ../profile.js をインライン化（患者プロファイルの帯はそのまま動く。保存先はその端末のブラウザ）
  - ../karte-copy.js（共通のカルテ用コピー WardCopy）を読んでいればインライン化
  - ../lab-import.js（検査値の貼り付け WardLab）を読んでいればインライン化
  - ../share.js（QR）と ../bar.js（上端の帯・一覧ボタン）を外す（カルテ端末では公開URLのQRと一覧は不要）
  - ただし bar.js の後半「広い画面で左右2列」（data-wide="side"）だけは内蔵する。条件は公開版の
    「指で操作・幅700px以上・高さ600px以上」から、カルテ端末用に「幅700px以上」（マウスでも、高さは問わない）に置き換える。
    アプリ本体の CSS にある同じ条件（@media）も同じく置き換える
  - アイコンを data URI にする（ファイル1つで完結させる）
  - service worker の登録は file:// では元のガードで動かないので、そのまま残す
  - <slug>/data.enc（暗号化データ：lab・ext）があれば、暗号化したまま埋め込み、fetch("data.enc") をその中身で返す
    （file:// でもパスフレーズ入力で復号できる。平文は出力に入らない）
  - --link / --all：アプリ内の ../<slug>/ へのリンクを、同じフォルダに置く相手のカルテ端末版ファイル名に書き換える
    （--link は出力フォルダに相手ファイルがあるときだけ。相手が無ければ今の表示のまま）
    決まった名前なので、相手アプリを改訂してもこのリンクは変わらない。<title> を変えるとファイル名が変わるので、
    そのときは全アプリを --all で作り直し、院内の旧名ファイルを片付ける
  - 外部ファイルを読む箇所が残っていれば警告する
  - <slug>/src/karte_hook.py があれば hook(html, app) を呼ぶ（アプリ独自の内蔵処理。例：byomei の文字認識）
"""
import base64, json, os, re, sys
from urllib.parse import quote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# カルテ端末版を作らないもの：study（家族用）、mac（Mac の画面で一覧を並べる入口用）
SKIP = {"study", "mac"}
# 広い画面で左右2列にする条件：公開版（bar.js・各アプリの @media）→ カルテ端末版
WIDE_MQ = "screen and (min-width:700px) and (min-height:600px) and (pointer:coarse)"
KARTE_WIDE_MQ = "screen and (min-width:700px)"
WIDE_START = "/* 広い画面（折りたたみ端末を開いた内側"
VER_RE = re.compile(r'\bAPP_?VER\s*=\s*["\'](ver[0-9.]+_\d{4}-\d{2}-\d{2}[a-z]?)["\']')


def all_slugs():
    return sorted(d for d in os.listdir(ROOT)
                  if d not in SKIP and os.path.isfile(os.path.join(ROOT, d, "index.html")))


# ファイル名に版を付けるか（既定は付けない＝決まった名前）
VER_NAME = os.environ.get("KARTE_VER_NAME") == "1"


def title_of(html):
    return re.search(r"<title>(.*?)</title>", html, re.S).group(1).strip()


def ver_of(html):
    m = VER_RE.search(html)
    return m.group(1) if m else ""


def out_name(html):
    ver = ver_of(html) if VER_NAME else ""
    return re.sub(r'[\\/:*?"<>|]', "_", title_of(html)) + ("_" + ver if ver else "") + ".html"


def name_of(slug):
    return out_name(open(os.path.join(ROOT, slug, "index.html"), encoding="utf-8").read())


def link_map(outdir=None):
    """slug → カルテ端末版のファイル名（URLエンコード済み）。outdir を渡すと、そこに今の版があるものだけ。"""
    m = {}
    for s in all_slugs():
        n = name_of(s)
        if outdir is None or os.path.exists(os.path.join(outdir, n)):
            m[s] = quote(n)
    return m


LINK_JS = r"""<script>
/* カルテ端末版：アプリ間リンク（../slug/ → 同じフォルダの相手ファイル）。tools/karte.py が追加 */
window.KARTE_LINKS=%s;
(function(){var L=window.KARTE_LINKS,re=/^\.\.\/([a-z0-9]+)\/(#.*)?$/,F={};
Object.keys(L).forEach(function(k){F[L[k]]=1;});
function fix(a){var h=a.getAttribute("href"),m=h&&re.exec(h);if(m&&L[m[1]])a.setAttribute("href",L[m[1]]+(m[2]||""));}
function scan(n){if(n.nodeType!==1)return;if(n.tagName==="A")fix(n);if(n.querySelectorAll)n.querySelectorAll('a[href^="../"]').forEach(fix);}
new MutationObserver(function(ms){ms.forEach(function(m){if(m.type==="attributes"){if(m.target.tagName==="A")fix(m.target);}else m.addedNodes.forEach(scan);});})
 .observe(document.documentElement,{childList:true,subtree:true,attributes:true,attributeFilter:["href"]});
window.addEventListener("click",function(e){var x=e.target.closest&&e.target.closest("[data-xl]");if(!x)return;
 var h=x.getAttribute("data-xl")||"",m=re.exec(h),u=m&&L[m[1]]?L[m[1]]+(m[2]||""):(F[h.split("#")[0]]?h:null);
 if(u){e.preventDefault();e.stopImmediatePropagation();location.href=u;}},true);
})();
</script>"""

ENC_JS = r"""<script>
/* カルテ端末版：data.enc を暗号化したまま内蔵（復号はパスフレーズで、端末の中だけ）。tools/karte.py が追加 */
(function(){var E=%s,f=window.fetch;window.KARTE_ENC=true;
window.fetch=function(u){if(typeof u==="string"&&/^(\.\/)?data\.enc([?#]|$)/.test(u))
 return Promise.resolve(new Response(JSON.stringify(E),{status:200,headers:{"Content-Type":"application/json"}}));
 return f?f.apply(this,arguments):Promise.reject(new TypeError("fetch"));};
document.addEventListener("DOMContentLoaded",function(){var r=document.getElementById("dlRow"),b=document.getElementById("dlBtn"),p=document.getElementById("impPass");
 if(!r||!b)return;b.textContent="内蔵のデータを取り込む";
 /* 取り込み画面が出たら内蔵データを選んだ状態にして、パスフレーズ欄を出す */
 new MutationObserver(function(){if(!r.classList.contains("hide")&&p&&p.classList.contains("hide")&&!r.dataset.k){r.dataset.k=1;b.click();setTimeout(function(){var n=document.getElementById("fileName");if(n&&n.textContent==="ダウンロードしました")n.textContent="内蔵のデータ（暗号化）";},50);}
  if(r.classList.contains("hide"))delete r.dataset.k;}).observe(r,{attributes:true,attributeFilter:["class"]});});
})();
</script>"""


def wide_js():
    js = open(os.path.join(ROOT, "bar.js"), encoding="utf-8").read()
    i = js.find(WIDE_START)
    assert i >= 0 and js.count(WIDE_MQ) == 1, "bar.js の「広い画面」の部分か条件が見つかりません（karte.py の WIDE_START・WIDE_MQ を合わせる）"
    js = js[i:].replace(WIDE_MQ, KARTE_WIDE_MQ)
    js = re.sub(r"</(script)", r"<\\/\1", js, flags=re.I)
    return ("<script>\n/* inlined: bar.js の「広い画面で左右2列」だけ。カルテ端末版の条件は幅700px以上（マウスでも）。tools/karte.py が追加 */\n"
            + js + "\n</script>\n")


def build(slug, outdir, links=None):
    app = os.path.join(ROOT, slug)
    html = open(os.path.join(app, "index.html"), encoding="utf-8").read()
    fname = out_name(html)

    # アプリ間リンク：文字列の "../slug/" / "../slug/#..." を相手ファイル名に（../byomei/ocr/ のような中のファイルは対象外）
    if links:
        lk = {k: v for k, v in links.items() if k != slug}
        html = re.sub(r'(["\'`])\.\./([a-z0-9]+)/(?=[#"\'`])',
                      lambda m: m.group(1) + lk[m.group(2)] if m.group(2) in lk else m.group(0), html)
        html = html.replace("</title>", "</title>\n" + LINK_JS % json.dumps(lk, ensure_ascii=False), 1)

    # 暗号化データ（data.enc）を暗号化したまま内蔵
    enc_p = os.path.join(app, "data.enc")
    embedded = False
    if os.path.exists(enc_p) and re.search(r'fetch\(\s*["\']data\.enc["\']', html):
        enc = json.load(open(enc_p, encoding="utf-8"))
        # パスフレーズ方式（PBKDF2-SHA256）か鍵ファイル方式（AES-KEY：鍵は別ファイルで、ここには入れない）だけ通す
        ok_pw = set(enc) <= {"v", "app", "kdf", "it", "salt", "iv", "ct"} and enc.get("kdf") == "PBKDF2-SHA256" and enc.get("salt")
        ok_key = set(enc) <= {"v", "app", "kdf", "kid", "iv", "ct"} and enc.get("kdf") == "AES-KEY" and enc.get("kid")
        assert enc.get("ct") and enc.get("iv") and (ok_pw or ok_key), \
            "data.enc が暗号化データの形ではありません（平文や鍵を埋め込まないため中止）"
        js = json.dumps(enc, ensure_ascii=True, separators=(",", ":")).replace("</", "<\\/")
        html = html.replace("</title>", "</title>\n" + ENC_JS % js, 1)
        embedded = True

    def inline_js(name):
        p = os.path.join(ROOT, name)
        js = open(p, encoding="utf-8").read()
        # インライン化したスクリプト内の "</script"（コメント中など）で script 要素が途中で閉じないようにする
        js = re.sub(r"</(script)", r"<\\/\1", js, flags=re.I)
        return "<script>\n/* inlined: " + name + " */\n" + js + "\n</script>"

    html = re.sub(r'<script src="\.\./profile\.js"[^>]*></script>', lambda m: inline_js("profile.js"), html)
    html = re.sub(r'<script src="\.\./karte-copy\.js"[^>]*></script>', lambda m: inline_js("karte-copy.js"), html)
    html = re.sub(r'<script src="\.\./lab-import\.js"[^>]*></script>', lambda m: inline_js("lab-import.js"), html)
    html = re.sub(r'<script src="\.\./share\.js"[^>]*></script>\s*', "", html)
    # bar.js は外し、後半の「広い画面で左右2列」だけをカルテ端末用の条件で内蔵する（2列を使うアプリだけ）
    uses_wide = 'data-wide="side"' in html or WIDE_MQ in html or "wb-wide" in html
    html = html.replace(WIDE_MQ, KARTE_WIDE_MQ)
    html = re.sub(r'<script src="\.\./bar\.js"[^>]*></script>\s*',
                  lambda m: wide_js() if uses_wide else "", html)

    ic = os.path.join(app, "icon-192.png")
    if os.path.exists(ic):
        uri = "data:image/png;base64," + base64.b64encode(open(ic, "rb").read()).decode()
        html = html.replace('href="icon-192.png"', 'href="%s"' % uri).replace('href="apple-touch-icon.png"', 'href="%s"' % uri)
        html = html.replace('src="icon-192.png"', 'src="%s"' % uri)

    # アプリ独自の追加処理（例：byomei は文字認識の部品を内蔵する）：<slug>/src/karte_hook.py の hook(html, app)
    hk = os.path.join(app, "src", "karte_hook.py")
    if os.path.exists(hk):
        import importlib.util
        spec = importlib.util.spec_from_file_location("karte_hook_" + slug, hk)
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        html = mod.hook(html, app)

    html = html.replace("<head>", "<head>\n<!-- カルテ端末（院内共有フォルダ）用 単体版：tools/karte.py で ward-apps/%s から生成 -->" % slug, 1)

    warn = sorted(set(re.findall(r'(?:src|href)="(?!data:|https?:|#|mailto:)([^"]+)"', html)))
    warn += sorted(set(re.findall(r'fetch\(\s*["\']([^"\']+)["\']', html)))
    warn = [w for w in warn if "'" not in w and "+" not in w and not (embedded and w == "data.enc")]
    if links:
        warn = [w for w in warn if w.split("#")[0] not in links.values()]
    os.makedirs(outdir, exist_ok=True)
    out = os.path.join(outdir, fname)
    open(out, "w", encoding="utf-8").write(html)
    print("wrote", out, len(html), "bytes", ver_of(html) or "（版の表示なし）")
    if warn:
        print("  注意：外部ファイルを参照している箇所があります（単体では読めない可能性）：", ", ".join(warn))
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    if "--ver" in flags:
        VER_NAME = True
    # 決まった名前は <title> から作るので、<title> が同じアプリが2つあると上書きし合う。先に止める
    seen = {}
    for s_ in all_slugs():
        seen.setdefault(name_of(s_), []).append(s_)
    dup = {k: v for k, v in seen.items() if len(v) > 1}
    if dup:
        sys.exit("同じファイル名になるアプリがあります（<title> を変えてください）：" + "、".join("%s=%s" % (k, "・".join(v)) for k, v in dup.items()))
    if "--all" in flags:
        outdir = args[0] if args else os.path.join(ROOT, "karte-dist")
        lk = link_map()
        for s in all_slugs():
            build(s, outdir, lk)
        missing = [s for s in lk if not os.path.exists(os.path.join(outdir, name_of(s)))]
        print("全%d本。リンク先が無いもの：%s" % (len(lk), ", ".join(missing) or "なし"))
    elif args:
        outdir = args[1] if len(args) > 1 else os.path.join(ROOT, "karte-dist")
        build(args[0], outdir, link_map(outdir) if "--link" in flags else None)
    else:
        print(__doc__); sys.exit(1)
