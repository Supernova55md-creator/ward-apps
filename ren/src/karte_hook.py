"""ren（腎機能・用量調整ナビ）のカルテ端末版だけの処理。tools/karte.py が hook(html, app) を呼ぶ。

共用のカルテ端末で、次に使う人に前の患者の値が見えないようにする：
  - localStorage を、このページの中だけのメモリに置き換える（閉じる・再読み込みで全部消える。ほかのアプリの患者プロファイルも読まない）
  - 以前の版がこの端末に残した ren の保存を、開いたときに消す
  - 30分操作がなければ、入力を消して最初の画面に戻す
  - 画面の説明（保存のしかた）を院内版の動きに合わせる
問い合わせ先は、環境変数 REN_CONTACT に入れたときだけ画面に出す（院内の情報なので、公開リポジトリには書かない）。
"""
import html as H, os

MEM = r"""<script>
/* 院内版（カルテ端末）：入力を端末に残さない。ren/src/karte_hook.py が追加 */
(function(){
  try{["ren-nav-v1","ren-dept-v1"].forEach(function(k){window.localStorage.removeItem(k);});}catch(e){}
  var m={},s={getItem:function(k){return Object.prototype.hasOwnProperty.call(m,k)?m[k]:null;},setItem:function(k,v){m[k]=String(v);},
    removeItem:function(k){delete m[k];},clear:function(){m={};},key:function(i){return Object.keys(m)[i]||null;}};
  Object.defineProperty(s,"length",{get:function(){return Object.keys(m).length;}});
  try{Object.defineProperty(window,"localStorage",{value:s,configurable:true});}catch(e){}
  window.KARTE_MEM=window.localStorage===s;
  var IDLE=30*60*1000,last=Date.now();
  ["pointerdown","keydown","wheel","input"].forEach(function(t){window.addEventListener(t,function(){last=Date.now();},{capture:true,passive:true});});
  function chk(){if(Date.now()-last<IDLE)return;last=Date.now();if(typeof clearPatient==="function"&&window.WardProfile){window.WardProfile.clear();clearPatient();toast("30分操作がなかったため、入力を消しました");}}
  setInterval(chk,20000);document.addEventListener("visibilitychange",function(){if(!document.hidden)chk();});window.addEventListener("focus",chk);
})();
</script>"""


def rep(html, old, new):
    assert html.count(old) == 1, "ren の karte_hook：置き換え先が見つかりません：" + old[:40]
    return html.replace(old, new)


def hook(html, app):
    html = rep(html, "</title>", "</title>\n" + MEM)
    html = rep(html, "入力はこの端末の中にだけ保存し（12時間たつと、次に開いたときに消える）、外部に送らない。",
               "院内版：入力は保存しない（閉じると消える。30分操作がないときも消える）。外部に送らない。")
    html = rep(html, "この画面に入力した内容（この端末に保存された入力途中のデータを含む）を消して、最初の状態に戻します。", "この画面に入力した内容を消して、最初の状態に戻します。")
    html = html.replace("この端末の病棟アプリすべてで共有します。", "このアプリの中だけで使い、閉じると消えます。")
    html = rep(html, "（ほかの病棟アプリと共通）", "（このアプリの中だけ）")
    c = os.environ.get("REN_CONTACT", "").strip()
    if c:
        html = rep(html, '<p class="sm"><span id="aboutStore">', '<p class="sm"><b>問い合わせ・誤りの連絡：</b>' + H.escape(c) + '</p>\n    <p class="sm"><span id="aboutStore">')
    return html
