"""tools/karte.py から呼ばれる：カルテ端末版に文字認識（Tesseract.js 本体・コア・日本語モデル）を内蔵する。
院内のファイルサーバー（file://）では通信も外部ファイル読み込みもできないため、すべてを1つのHTMLに入れる。
コアは SIMD 非対応のブラウザでも動く版（tesseract-core-lstm）を使う。

共用のカルテ端末で、次に使う人に前の患者の処方が見えないようにする（やり方は ren/src/karte_hook.py と同じ）：
  - localStorage を、このページの中だけのメモリに置き換える（閉じる・再読み込みで全部消える。ほかのアプリの患者プロファイルも読まない）
  - 以前の版がこの端末に残した保存を、開いたときに消す
  - 30分操作がなければ、入力を消して最初の画面に戻す
問い合わせ先は、環境変数 BYOMEI_CONTACT に入れたときだけ画面に出す（院内の情報なので、公開リポジトリには書かない）。
"""
import base64, html as H, os

MEM = r"""<script>
/* 院内版（カルテ端末）：入力を端末に残さない。byomei/src/karte_hook.py が追加 */
(function(){
  try{["byomei-v1","byomei-dept"].forEach(function(k){window.localStorage.removeItem(k);});}catch(e){}
  var m={},s={getItem:function(k){return Object.prototype.hasOwnProperty.call(m,k)?m[k]:null;},setItem:function(k,v){m[k]=String(v);},
    removeItem:function(k){delete m[k];},clear:function(){m={};},key:function(i){return Object.keys(m)[i]||null;}};
  Object.defineProperty(s,"length",{get:function(){return Object.keys(m).length;}});
  try{Object.defineProperty(window,"localStorage",{value:s,configurable:true});}catch(e){}
  window.KARTE_MEM=window.localStorage===s;
  var IDLE=30*60*1000,last=Date.now();
  ["pointerdown","keydown","wheel","input"].forEach(function(t){window.addEventListener(t,function(){last=Date.now();},{capture:true,passive:true});});
  function dirty(){try{return (window.byomeiDirty&&byomeiDirty())||(window.WardProfile&&Object.keys(WardProfile.get()||{}).some(function(k){return ["age","sex","weight","renal","liver","preg"].indexOf(k)>=0&&WardProfile.get()[k];}));}catch(e){return true;}}
  function chk(){if(Date.now()-last<IDLE)return;last=Date.now();if(!dirty()||!window.byomeiReset)return;
    try{WardProfile.clear();}catch(e){}byomeiReset();var t=document.getElementById("toast");t.textContent="30分操作がなかったため、入力を消しました";t.classList.add("on");}
  setInterval(chk,20000);document.addEventListener("visibilitychange",function(){if(!document.hidden)chk();});window.addEventListener("focus",chk);
})();
</script>"""


def rep(html, old, new):
    assert html.count(old) == 1, "byomei の karte_hook：置き換え先が見つかりません：" + old[:40]
    return html.replace(old, new)


def embed_ocr(html, app):
    """文字認識の部品だけを内蔵する。人間ドックナビ（dock）と脳卒中二次予防ナビ（ssp）の karte_hook.py もこれを呼ぶので、byomei だけの処理はここに入れない"""
    o = os.path.join(app, "ocr")
    rd = lambda f: open(os.path.join(o, f), encoding="utf-8").read()
    main, wk, core = rd("tesseract.min.js"), rd("worker.min.js"), rd("tesseract-core-lstm.wasm.js")
    for x in (main, wk, core):
        assert "</script" not in x.lower()
    jpn = base64.b64encode(open(os.path.join(o, "jpn.traineddata.gz"), "rb").read()).decode()
    emb = ("<!-- 文字認識：Tesseract.js（Apache License 2.0）・tesseract.js-core・tessdata jpn（best_int） -->\n"
           "<script>\n" + main + "\n</script>\n"
           '<script type="text/plain" id="ocr-core">' + core + "</script>\n"
           '<script type="text/plain" id="ocr-worker">' + wk + "</script>\n"
           '<script type="text/plain" id="ocr-jpn">' + jpn + "</script>\n")
    assert "<!--karte-ocr-->" in html
    return html.replace("<!--karte-ocr-->", emb, 1)


def hook(html, app):
    html = embed_ocr(html, app)
    html = rep(html, "</title>", "</title>\n" + MEM)
    html = rep(html, "この画面に入力した内容（この端末に保存された入力途中のデータを含む）を消して、最初の状態に戻します。", "この画面に入力した内容を消して、最初の状態に戻します。")
    html = html.replace("この端末の病棟アプリすべてで共有します。", "このアプリの中だけで使い、閉じると消えます。")
    html = html.replace("（ほかの病棟アプリと共通）", "（このアプリの中だけ）")
    c = os.environ.get("BYOMEI_CONTACT", "").strip()
    html = rep(html, "<!--contact-->", ("<li><b>問い合わせ・誤りの連絡：</b>" + H.escape(c) + "</li>") if c else "<li><b>問い合わせ・誤りの連絡：</b>作成した医師まで</li>")
    return html
