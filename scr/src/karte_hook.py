"""scr（治療開始前スクリーニング・定期検査ナビ）のカルテ端末版だけの処理。tools/karte.py が hook(html, app) を呼ぶ。

共用のカルテ端末で、次に使う人に前の患者の入力や科の設定が見えないようにする（ren/src/karte_hook.py と同じ方式）：
  - localStorage を、このページの中だけのメモリに置き換える（閉じる・再読み込みで全部消える。ほかのアプリの患者プロファイルも読まない）
  - 以前の版がこの端末に残した scr の保存を、開いたときに消す
  - 30分操作がなければ、入力を消し、使う科の選択からやり直す
  - 画面の説明（保存のしかた）を院内版の動きに合わせ、通信が要る更新ボタンを外す
問い合わせ先は、環境変数 SCR_CONTACT に入れたときだけ画面に出す（院内の情報なので、公開リポジトリには書かない）。
"""
import html as H, os

MEM = r"""<script>
/* 院内版（カルテ端末）：入力を端末に残さない。scr/src/karte_hook.py が追加 */
(function(){
  try{["scr-nav-v1"].forEach(function(k){window.localStorage.removeItem(k);});}catch(e){}
  var m={},s={getItem:function(k){return Object.prototype.hasOwnProperty.call(m,k)?m[k]:null;},setItem:function(k,v){m[k]=String(v);},
    removeItem:function(k){delete m[k];},clear:function(){m={};},key:function(i){return Object.keys(m)[i]||null;}};
  Object.defineProperty(s,"length",{get:function(){return Object.keys(m).length;}});
  try{Object.defineProperty(window,"localStorage",{value:s,configurable:true});}catch(e){}
  window.KARTE_MEM=window.localStorage===s;
  var IDLE=30*60*1000,last=Date.now();
  ["pointerdown","keydown","wheel","input"].forEach(function(t){window.addEventListener(t,function(){last=Date.now();},{capture:true,passive:true});});
  function chk(){if(Date.now()-last<IDLE)return;last=Date.now();if(typeof clearPatient==="function"){try{if(window.WardProfile)window.WardProfile.clear();}catch(e){}clearPatient(1);toast("30分操作がなかったため、入力を消しました");}}
  setInterval(chk,20000);document.addEventListener("visibilitychange",function(){if(!document.hidden)chk();});window.addEventListener("focus",chk);
})();
</script>"""


def rep(html, old, new):
    assert html.count(old) == 1, "scr の karte_hook：置き換え先が見つかりません：" + old[:40]
    return html.replace(old, new)


def hook(html, app):
    html = rep(html, "</title>", "</title>\n" + MEM)
    html = rep(html, "入力はこの端末のブラウザ内にだけ保存されます。", "院内版：入力は保存しません（閉じると消えます。30分操作がないときも消えます）。外部と通信しません。")
    html = rep(html, "この画面に入力した内容（この端末に保存された入力途中のデータを含む）を消して、最初の状態に戻します。", "この画面に入力した内容を消して、最初の状態に戻します。")
    html = html.replace("この端末の病棟アプリすべてで共有します。", "このアプリの中だけで使い、閉じると消えます。")
    html = rep(html, '<button type="button" class="btn sm" id="forceUpdate">最新版に更新</button>', '<button type="button" id="forceUpdate" hidden></button>')
    c = os.environ.get("SCR_CONTACT", "").strip()
    if c:
        html = rep(html, "<p>院内版：入力は保存しません", "<p><b>問い合わせ・誤りの連絡：</b>" + H.escape(c) + "</p>\n      <p>院内版：入力は保存しません")
    return html
