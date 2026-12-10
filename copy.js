/* 病棟アプリ共通：カルテ用にコピー（ward-apps/copy.js）
   使い方：各アプリの </body> 直前で ../copy.js を script 要素で読み込む（defer なしでも可）。
     WardCopy.bind(ボタン要素, function(){ return "本文"; }, {status: 表示用の要素, box: 失敗時に本文を出す要素})
     WardCopy.copy("本文") → Promise<true|false>
     WardCopy.clean("本文") → 貼り付け用に整えた文字列
   仕様（高血圧ナビの「カルテ用にコピー」と同じ動き：押すとクリップボードに入れ「コピーしました」）
     - プレーンテキストのみ（HTMLは入れない）。
     - 改行は Windows では CRLF、それ以外は LF。タブは空白2つ、行末の空白は削除、空行は最大1行。
     - メモ帳・電子カルテで化けやすい記号を置き換える：≥→≧ ≤→≦ ≈→約 〜(U+301C)→～ −→－ ²→2 ✓→（削除）
     - navigator.clipboard が使えない／失敗したとき（file://・古いブラウザ）は textarea＋execCommand で代替。
     - それでも失敗したら「コピーできませんでした」と表示し、opts.box があれば本文を選択できる形で出す。
   既存アプリの呼び出しは変えない（新しく使うアプリだけが読み込む）。 */
(function(){
"use strict";
if(window.WardCopy)return;
var MAP=[[/≥/g,"≧"],[/≤/g,"≦"],[/≈/g,"約"],[/〜/g,"～"],[/−/g,"－"],[/²/g,"2"],[/³/g,"3"],[/[✓✔]/g,""],[/•/g,"・"],[/ /g," "]];
function isWin(){try{return /Win/i.test(navigator.platform||"")||/Windows/i.test(navigator.userAgent||"");}catch(e){return false;}}
function clean(t){
  t=String(t==null?"":t).replace(/\r\n?/g,"\n").replace(/\t/g,"  ");
  MAP.forEach(function(m){t=t.replace(m[0],m[1]);});
  t=t.replace(/[ 　]+$/gm,"").replace(/\n{3,}/g,"\n\n").replace(/^\n+|\n+$/g,"");
  return isWin()?t.replace(/\n/g,"\r\n"):t;
}
function fallback(t){
  var ta=document.createElement("textarea"),ok=false;
  ta.value=t;ta.setAttribute("inputmode","none");ta.setAttribute("aria-hidden","true");
  ta.style.cssText="position:fixed;top:0;left:0;width:1px;height:1px;padding:0;border:0;opacity:0;font-size:16px;";
  document.body.appendChild(ta);
  try{ta.focus();ta.select();ta.setSelectionRange(0,t.length);ok=document.execCommand("copy");}catch(e){ok=false;}
  try{ta.blur();ta.remove();}catch(e){}
  return !!ok;
}
function copy(text){
  var t=clean(text);
  try{
    if(navigator.clipboard&&navigator.clipboard.writeText&&window.isSecureContext!==false){
      return navigator.clipboard.writeText(t).then(function(){return true;},function(){return fallback(t);});
    }
  }catch(e){}
  return Promise.resolve(fallback(t));
}
function bind(btn,getText,opts){
  opts=opts||{};if(!btn)return;
  var st=opts.status,timer=null;
  if(st){st.setAttribute("role","status");st.setAttribute("aria-live","polite");}
  btn.addEventListener("click",function(){
    var t="";try{t=getText();}catch(e){t="";}
    if(!t){say("コピーする内容がありません",false);return;}
    copy(t).then(function(ok){
      say(ok?"コピーしました":"コピーできませんでした。下の文を長押しして選択してください",ok);
      if(opts.box){
        if(ok){opts.box.hidden=true;}
        else{opts.box.hidden=false;var a=opts.box.querySelector("textarea")||opts.box;if("value" in a)a.value=clean(t);else a.textContent=clean(t);}
      }
    });
  });
  function say(m,ok){
    if(!st){try{alert(m);}catch(e){}return;}
    st.textContent=m;st.className=(st.className.replace(/\b(wcp-ok|wcp-ng)\b/g,"").trim()+" "+(ok?"wcp-ok":"wcp-ng")).trim();
    clearTimeout(timer);if(ok)timer=setTimeout(function(){st.textContent="";},2500);
  }
}
window.WardCopy={copy:copy,bind:bind,clean:clean};
})();
