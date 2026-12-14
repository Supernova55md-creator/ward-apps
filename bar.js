/* 病棟アプリ共通：画面上端の帯（ward-apps/bar.js）
   各アプリの index.html で share.js の後に <script src="../bar.js" defer></script> を置く（1行だけ。見た目・動きはすべてここ）。
   - 帯：左に「‹ 一覧」、右に QR（share.js の #wcQrBtn）と入力クリア（wc-clear の #wcClrBtn）を移して並べる。ボタンの働きは元のまま。
     高さは --wb-h（44px + safe-area 上端）。本文・sticky のヘッダー・上端に固定した要素（結論の固定表示・患者プロファイルの帯など）は帯の下へずらす。
     帯があるときは data-wc-pad と share.js の place による右側の余白は付けない（share.js 側も帯があれば place しない）。
   - 一覧ボタン：一覧から開いたときは、アプリで積んだ履歴を戻りきってから一覧へ戻る。直接開いたとき（URL・QR・ショートカット）は
     アプリの最初の履歴まで戻ってから ../ に置き換える。どちらも、一覧に戻ったあとの「戻る」でアプリへ戻ってこない。
   - 場面タブ（role="tab"）：最初のタブ以外へ移ったら履歴を1段だけ積み、さらに別のタブへ移るときは置き換える。
     戻る1回で最初のタブ、もう1回で一覧。自前で履歴を扱うアプリ（SELF）はタブの履歴を扱わない。
   - iframe の中（Mac 用の一覧 mac/ など）では何もしない（元の浮いたボタンのまま）。印刷時は帯を出さない。
   - 場面の記憶・検索からの移動（#wq=）・更新内容の1行は scene.js（ここで読み込む。iframe の中でも）。
     入力クリアの「消す」で WardScene.reset()（そのアプリの場面の記憶を消す）。
   - カルテ端末版（tools/karte.py）では読み込みごと外す（scene.js も読まれない）。 */
(function(){
"use strict";
if(window.__wcBar)return;window.__wcBar=1;
/* 場面の記憶・検索からの移動・更新内容の1行（scene.js）を読み込む。iframe の中（mac/）でも読む */
try{if(!window.WardScene&&location.protocol!=="file:"){var sc=document.createElement("script");sc.src=new URL("../scene.js",location.href).href;document.head.appendChild(sc);}}catch(e){}
/* 入力クリア（wc-clear の「消す」）で場面の記憶も消す（消した直後の再読み込みで保存し直さない） */
document.addEventListener("click",function(e){var t=e.target;if(t&&t.closest&&t.closest("#wcClrYes")){try{if(window.WardScene)window.WardScene.reset();else{var a=JSON.parse(localStorage.getItem("ward-scene")||"{}"),k=(/\/([^\/]+)\/(?:index\.html)?$/.exec(location.pathname)||[])[1];if(a&&k&&a[k]){delete a[k];localStorage.setItem("ward-scene",JSON.stringify(a));}}}catch(x){}}},true);
var framed=true;try{framed=window.self!==window.top;}catch(e){}
if(framed)return;

var SELF={htn:1,sign:1,loc:1,setsumei:1,study:1,score:1}; // 自前で履歴を扱う（タブの履歴はさわらない）
var PRE={sign:1};                                // 起動時に帯より先に履歴を積むアプリ（積む段数）
var BARZ=2147482999;                              // QR・クリア・プロファイルの確認画面（2147483001〜）より下
var BH=44;                                        // 帯の高さ（safe-area を除く）
var m=/\/([^\/]+)\/(?:index\.html)?$/.exec(location.pathname),slug=m?m[1]:"";
var LIST=new URL(location.protocol==="file:"?"../index.html":"../",location.href).href;
var LISTP=new URL("../",location.href).pathname;
var H=history,oPush=H.pushState,oRep=H.replaceState;
function isObj(s){return Object.prototype.toString.call(s)==="[object Object]";}
function st(){try{return H.state;}catch(e){return null;}}

/* ---------- 一覧から開いたか ---------- */
var fromList=false;
try{var r=document.referrer?new URL(document.referrer):null;
  fromList=!!(r&&r.origin===location.origin&&(r.pathname===LISTP||r.pathname===LISTP+"index.html"));}catch(e){}

/* ---------- 見た目 ---------- */
var css=':root{--wb-sa:env(safe-area-inset-top,0px);--wb-h:calc('+BH+'px + var(--wb-sa))}'
+'#wbBar{position:fixed;top:0;left:0;right:0;z-index:'+BARZ+';height:var(--wb-h);box-sizing:border-box;margin:0;'
+'padding:var(--wb-sa) calc(8px + env(safe-area-inset-right,0px)) 0 calc(8px + env(safe-area-inset-left,0px));'
+'display:flex;align-items:center;gap:6px;background:#EEF1F4;border-bottom:1px solid #D3DAE0;color:#2B3A48;'
+'font:700 13px/1 -apple-system,"Hiragino Sans","Noto Sans JP",system-ui,sans-serif;-webkit-text-size-adjust:100%;text-size-adjust:100%}'
+'#wbBar .wbSp{flex:1 1 auto;min-width:0}'
+'#wbList{display:inline-flex;align-items:center;gap:2px;height:34px;box-sizing:border-box;padding:0 12px 0 8px;border-radius:999px;border:1.5px solid #9AA8B4;background:#fff;color:#2B3A48;'
+'font:700 13.5px/1 -apple-system,"Hiragino Sans","Noto Sans JP",system-ui,sans-serif;text-decoration:none;white-space:nowrap;cursor:pointer;-webkit-tap-highlight-color:transparent}'
+'#wbList .ch{font-size:20px;line-height:1;margin-top:-2px}'
+'#wbBar #wcQrBtn,#wbBar #wcClrBtn{position:relative!important;top:auto!important;right:auto!important;left:auto!important;margin:0!important;box-shadow:none!important;height:34px;min-height:34px;box-sizing:border-box;flex:none;white-space:nowrap}'
/* 押せる範囲：見た目は34pxのまま、::before を上下に6px広げて46px（帯の高さは変えない） */
+'#wbList{position:relative}'
+'#wbList::before,#wbBar #wcQrBtn::before,#wbBar #wcClrBtn::before{content:"";position:absolute;left:-2px;right:-2px;top:-6px;bottom:-6px}'
+'@media (prefers-color-scheme: dark){#wbBar{background:#1A1F23;border-bottom-color:#2E363C;color:#D5DEE5}#wbList{background:#1F2427;color:#D5DEE5;border-color:#6F808D}}'
+'@media print{#wbBar{display:none!important}}';

var bar,dyn,SA=0,base={},seq=0,P0=null,ready=false;

function measureSA(){
  var p=document.createElement("div");
  p.style.cssText="position:fixed;top:0;left:0;width:1px;height:var(--wb-sa);visibility:hidden;pointer-events:none";
  document.body.appendChild(p);var h=p.getBoundingClientRect().height;p.remove();return h||0;
}
var LEAF=/^(BUTTON|INPUT|SELECT|TEXTAREA|IMG|svg|SVG|CANVAS|VIDEO|LABEL)$/;
function hasText(el){for(var n=el.firstChild;n;n=n.nextSibling)if(n.nodeType===3&&/\S/.test(n.nodeValue))return true;return false;}
/* 要素が自分で safe-area 上端の余白を取っているか（中身の始まりが要素の上端から SA 以上下か） */
function reserves(el,cs){
  if(SA<1)return true;
  var r=el.getBoundingClientRect();
  if(!r.height)return parseFloat(cs.paddingTop)>=SA-1;
  var min=Infinity,n=0,w=document.createTreeWalker(el,1,null),d=el;
  while(d&&n<400){
    if(d!==bar&&!(bar&&bar.contains(d))&&(d===el?hasText(d):(LEAF.test(d.tagName)||!d.children.length||hasText(d)))){
      var dr=d.getBoundingClientRect();
      if(dr.height&&dr.width){var dc=getComputedStyle(d);
        if(dc.position!=="fixed"&&dc.visibility!=="hidden"){
          var t=dr.top+(d===el||!LEAF.test(d.tagName)?(parseFloat(dc.paddingTop)||0)+(parseFloat(dc.borderTopWidth)||0):0);
          if(t<min)min=t;}}
    }
    d=w.nextNode();n++;
  }
  if(min===Infinity)min=r.top+(parseFloat(cs.paddingTop)||0);
  return min-r.top>=SA-1;
}
function inScroller(el){
  for(var p=el.parentElement;p&&p!==document.body&&p!==document.documentElement;p=p.parentElement){
    var c=getComputedStyle(p);
    if(/(auto|scroll|hidden)/.test(c.overflowX+" "+c.overflowY))return true;
  }return false;
}
function inFixed(el){
  for(var p=el.parentElement;p&&p!==document.body;p=p.parentElement){if(getComputedStyle(p).position==="fixed")return true;}
  return false;
}
/* sticky・fixed で上端に付く要素を帯の下へずらす（規則は @media screen の style にまとめ、印刷では元のまま） */
function scan(){
  if(!bar)return;
  SA=measureSA();
  var rules=[],all=document.querySelectorAll("body *");
  for(var i=0;i<all.length;i++){
    var el=all[i];if(el===bar||bar.contains(el))continue;
    var cs=getComputedStyle(el),pos=cs.position;
    if(pos!=="sticky"&&pos!=="fixed")continue;
    if(el.style.top)continue; // アプリが位置を直接決めている要素はさわらない
    var id=el.getAttribute("data-wb-i"),t;
    if(id&&base[id]!=null)t=base[id];
    else{if(cs.top==="auto")continue;t=parseFloat(cs.top);if(isNaN(t))continue;}
    if(t>SA+60)continue;
    if(pos==="fixed"&&(parseInt(cs.zIndex,10)||0)>=BARZ)continue; // 確認画面などは帯の上にかぶせたまま
    if(pos==="sticky"&&inScroller(el))continue;                    // 表の見出しなど、枠の中で止まるもの
    if(inFixed(el))continue;
    if(!id){id=String(++seq);el.setAttribute("data-wb-i",id);base[id]=t;}
    var add=BH+((t>=SA-1||reserves(el,cs))?0:SA);
    rules.push('[data-wb-i="'+id+'"]{top:'+(t+add)+'px!important}');
  }
  var bo=BH+(reserves(document.body,getComputedStyle(document.body))?0:SA);
  var txt='@media screen{body{padding-top:'+(P0+bo)+'px!important}'+rules.join("")+'}';
  if(dyn.textContent!==txt)dyn.textContent=txt;
  document.documentElement.style.setProperty("--wb-o",bo+"px");
}
var scanT=0,scanAt=0;
function later(ms){clearTimeout(scanT);scanT=setTimeout(function(){scanAt=Date.now();scan();},ms==null?120:ms);}

/* ---------- 一覧へ ---------- */
var going=false,goT=0,pre=0;
function atBase(){var s=st();return !!(s&&s.wbBase);}
function toList(){location.replace(LIST);}
function finish(){
  clearTimeout(goT);
  if(fromList){goT=setTimeout(toList,1500);H.back();} // 一覧の画面へ戻る（戻れなければ置き換え）
  else toList();
}
var SKIP="wb-skip:"+location.pathname;
function step(){
  clearTimeout(goT);goT=setTimeout(finish,1500);
  if(atBase()){
    if(pre>0){ // 帯より先にアプリが積んだ履歴（sign の最初の画面）はアプリの popstate を通さずに越える
      clearTimeout(goT);
      if(fromList){goT=setTimeout(toList,1500);H.go(-(pre+1));}
      else{try{sessionStorage.setItem(SKIP,"1");}catch(x){}toList();}
      return;
    }
    finish();return;
  }
  H.back();
}
function goList(e){
  if(e){e.preventDefault();e.stopPropagation();}
  if(going)return;going=true;pre=PRE[slug]||0;step();
}
/* 一覧から「戻る」でアプリの残った最初の履歴に来たときは、もう一度一覧にする（直接開いた sign） */
function skipped(){
  try{if(!sessionStorage.getItem(SKIP))return false;sessionStorage.removeItem(SKIP);}catch(x){return false;}
  toList();return true;
}

/* ---------- 場面タブ ---------- */
var useTabs=!SELF[slug],last=-1,ignoreNext=false;
function tabs(){
  var ls=document.querySelectorAll('[role="tablist"]');
  for(var i=0;i<ls.length;i++){
    var t=Array.prototype.filter.call(ls[i].querySelectorAll('[role="tab"]'),function(x){var c=x.parentElement&&x.parentElement.closest('[role="tablist"]');return c===ls[i];});
    if(t.length>=2)return t;
  }
  return [];
}
function cur(){var t=tabs();for(var i=0;i<t.length;i++)if(t[i].getAttribute("aria-selected")==="true")return i;return -1;}
function onTab(){
  if(!useTabs||going)return;
  var i=cur();if(i<0||i===last)return;
  var s=st(),onTabEntry=!!(s&&s.wbTab!=null);
  last=i;
  if(i>0){
    if(onTabEntry)oRep.call(H,Object.assign({},s,{wbTab:i}),"");
    else oPush.call(H,{wbTab:i},"");
  }else if(onTabEntry){ignoreNext=true;H.back();} // 最初のタブへ自分で戻ったときは、積んだ1段を外す
}
function select(i){
  var t=tabs();if(!t[i])return;
  last=i;
  if(t[i].getAttribute("aria-selected")!=="true")t[i].click();
}

window.addEventListener("popstate",function(e){
  if(going){e.stopImmediatePropagation();step();return;}
  if(!useTabs)return;
  if(ignoreNext){ignoreNext=false;return;}
  var s=e.state;
  select(s&&s.wbTab!=null?s.wbTab:0);
},true);
window.addEventListener("pageshow",function(e){if(e.persisted){going=false;clearTimeout(goT);skipped();}});

/* アプリの replaceState で最初の履歴の目印が消えないようにする（loc・setsumei・study は replaceState(null…) を使う） */
H.replaceState=function(s,t,u){
  try{var c=st();if(c&&c.wbBase&&(s==null||isObj(s))&&!(s&&s.wbBase))s=Object.assign({},s||{},{wbBase:c.wbBase});}catch(x){}
  return oRep.apply(H,[s,t].concat(arguments.length>2?[u]:[]));
};

/* ---------- 組み立て ---------- */
function init(){
  if(bar||!document.body)return;
  try{var nv=performance.getEntriesByType("navigation")[0];if(nv&&nv.type==="back_forward"&&skipped())return;}catch(x){}
  var sEl=document.createElement("style");sEl.id="wbCss";sEl.textContent=css;document.head.appendChild(sEl);
  dyn=document.createElement("style");dyn.id="wbDyn";document.head.appendChild(dyn);
  P0=parseFloat(getComputedStyle(document.body).paddingTop)||0;
  bar=document.createElement("div");bar.id="wbBar";bar.setAttribute("role","navigation");bar.setAttribute("aria-label","病棟アプリの帯");
  var a=document.createElement("a");a.id="wbList";a.href=LIST;a.setAttribute("aria-label","病棟アプリの一覧に戻る");
  a.innerHTML='<span class="ch" aria-hidden="true">‹</span>一覧';
  a.addEventListener("click",goList);
  var sp=document.createElement("span");sp.className="wbSp";
  bar.appendChild(a);bar.appendChild(sp);
  ["wcQrBtn","wcClrBtn"].forEach(function(k){var b=document.getElementById(k);if(b){b.style.removeProperty("right");bar.appendChild(b);}});
  document.body.insertBefore(bar,document.body.firstChild);
  document.documentElement.classList.add("wb-on");
  // 帯があるときは右側の余白（data-wc-pad と share.js の place）を付けない
  Array.prototype.forEach.call(document.querySelectorAll("[data-wc-pad]"),function(e){e.removeAttribute("data-wc-pad");e.style.removeProperty("padding-right");});
  var h=document.querySelector("body>h1");if(h&&h.style.getPropertyValue("padding-right"))h.style.removeProperty("padding-right");
  // QR ボタンが後から作られたとき（share.js が遅れた場合）も帯へ
  if(!document.getElementById("wcQrBtn"))setTimeout(function(){var b=document.getElementById("wcQrBtn");if(b&&!bar.contains(b)){b.style.removeProperty("right");bar.insertBefore(b,document.getElementById("wcClrBtn"));}},400);

  // 履歴：今の項目を「アプリの最初の履歴」として目印を付ける（リロードでタブの項目にいるときは付けない）
  var s=st();
  if(!(s&&(s.wbBase||s.wbTab!=null))&&(s==null||isObj(s))){try{oRep.call(H,Object.assign({},s||{},{wbBase:fromList?2:1}),"");}catch(x){}}
  else if(s&&s.wbBase===2)fromList=true;
  if(useTabs&&tabs().length){
    var i=cur();
    if(s&&s.wbTab!=null){if(i>0){last=i;oRep.call(H,Object.assign({},s,{wbTab:i}),"");}else{last=i;ignoreNext=true;H.back();}}
    else{last=i;if(i>0)oPush.call(H,{wbTab:i},"");}
  } // タブが後から出るアプリ（lab・ext はデータを開いてから）は onTab で見張る

  scan();ready=true;
  var mo=new MutationObserver(function(ms){
    var tab=false,tree=false;
    for(var k=0;k<ms.length;k++){if(ms[k].type==="attributes")tab=true;else{var x=ms[k].target;if(!(bar&&(x===bar||bar.contains(x))))tree=true;}}
    if(tab||tree)onTab();
    if(tree)later(Date.now()-scanAt>600?60:300);
  });
  mo.observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:["aria-selected"]});
  window.addEventListener("resize",function(){later(80);});
  window.addEventListener("orientationchange",function(){later(250);});
  window.addEventListener("load",function(){later(0);});
  document.addEventListener("click",function(){later(150);},true);
  setTimeout(function(){later(0);},400);setTimeout(function(){later(0);},1500);
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();
})();

/* 広い画面（折りたたみ端末を開いた内側・iPad を横）：入力を左、結論・カルテ用コピー・結果を右に並べる
   - 指で操作する画面で幅 700px 以上・高さ 600px 以上のときだけ（閉じた外側・iPhone・パソコンのブラウザは今のまま。カルテ端末版は karte.py が条件を置き換え、Mac版は下記）。
   - アプリ側は右に置きたい要素に data-wide="side" を付けるだけ（その要素の親が「場面」になる）。印のないアプリは何もしない。
   - 場面の子要素を左右の入れ物へ移し、条件を外れたら元の順番に戻す（要素そのものを動かすので id・イベントは元のまま）。
   - 本のように半開きのとき（horizontal-viewport-segments: 2、Chrome 138 以降）は、折り目で左右を分ける。
   - Mac版（mac/、html に data-ward-mac）の枠の中で開いたときだけは、枠の幅 700px 以上（マウスでも）で2列にする。
     アプリ独自の「開いた折りたたみ画面」用の @media（pointer:coarse 付き）も、Mac版の枠の中では同じ条件に読み替える。
   - Mac版の枠の中とカルテ端末版（file:// で開く）では、2列のときアプリの幅の上限（1160px）を外して窓の幅いっぱいに広げる（html に wb-roomy）。
     公開版をスマホ・Fold・iPad で直接開いたときは上限 1160px のまま。 */
(function(){
"use strict";
var framed=true;try{framed=window.self!==window.top;}catch(e){}
var mac=false;if(framed){try{mac=window.parent.document.documentElement.hasAttribute("data-ward-mac");}catch(e){}}
if((framed&&!mac)||window.__wcWide||!window.matchMedia)return;window.__wcWide=1;
var MQ=window.matchMedia(mac?"screen and (min-width:700px)":"screen and (min-width:700px) and (min-height:600px) and (pointer:coarse)");
function macCss(){ // Mac版の枠の中：アプリ独自の折りたたみ画面用 @media を「幅700px以上」に読み替える
  function walk(rules){
    if(!rules)return;
    for(var i=0;i<rules.length;i++){var r=rules[i];
      if(r.media&&r.cssRules){var t=r.media.mediaText;
        if(/pointer\s*:\s*coarse/i.test(t)&&/min-width\s*:\s*700px/i.test(t))r.media.mediaText="screen and (min-width: 700px)";
        walk(r.cssRules);}}
  }
  for(var j=0;j<document.styleSheets.length;j++){try{walk(document.styleSheets[j].cssRules);}catch(e){}}
}
var roomy=mac||location.protocol==="file:";
var css='html.wb-wide main,html.wb-wide body>.app,html.wb-wide header.top .brand,html.wb-wide nav.tabs{max-width:1160px!important}'
+'html.wb-wide.wb-roomy main,html.wb-wide.wb-roomy body>.app,html.wb-wide.wb-roomy header.top .brand,html.wb-wide.wb-roomy nav.tabs{max-width:none!important}'
+'.wb-wcols{display:flex;align-items:flex-start;gap:16px;width:100%}'
+'.wb-wl,.wb-wr{flex:1 1 0;min-width:0}'
+'@media (horizontal-viewport-segments:2){'
+'.wb-wcols{gap:calc(env(viewport-segment-left 1 0) - env(viewport-segment-right 0 0) + 16px)}'
+'.wb-wl{flex:0 0 calc(env(viewport-segment-width 0 0) - var(--wb-wx,0px) - 8px)}}'
+'html.wb-wide .wb-wr{position:sticky;top:calc(var(--wb-wt,0px) + 8px);max-height:calc(100vh - var(--wb-wt,0px) - var(--wb-wb,0px) - 16px);max-height:calc(100dvh - var(--wb-wt,0px) - var(--wb-wb,0px) - 16px);overflow-y:auto;overscroll-behavior:contain;-webkit-overflow-scrolling:touch;border-radius:12px}'
+'html.wb-wide .wb-wr.wb-empty::before{content:"左で選ぶと、ここに結果が出ます";display:block;box-sizing:border-box;padding:28px 16px;border:2px dashed #c7cdd6;border-radius:12px;color:#5b6573;text-align:center;font-size:16px;line-height:1.6}'
+'@media print{.wb-wcols{display:block}.wb-wr{position:static!important;max-height:none!important;overflow:visible!important}.wb-wr.wb-empty::before{display:none}}';
var hosts=[],on=false;
function setup(){
  var marks=document.querySelectorAll('[data-wide="side"]');
  for(var i=0;i<marks.length;i++){var p=marks[i].parentElement;if(p&&hosts.indexOf(p)<0)hosts.push(p);}
  if(!hosts.length)return false;
  var s=document.createElement("style");s.id="wbWideCss";s.textContent=css;document.head.appendChild(s);
  return true;
}
function wrapper(host,cls){
  var d=document.createElement("div");d.className=cls;
  // 場面が縦並びの flex（gap あり）なら入れ物も同じ間隔にする。隠れた場面は display が none なので gap で見分ける
  var cs=getComputedStyle(host),g=cs.rowGap;
  if(g&&g!=="normal"&&cs.flexDirection!=="row"){d.style.display="flex";d.style.flexDirection="column";d.style.gap=g;}
  return d;
}
function split(host){
  if(host.__wbKids)return;
  var kids=Array.prototype.slice.call(host.children);
  host.__wbKids=kids;
  var row=document.createElement("div");row.className="wb-wcols";
  var l=wrapper(host,"wb-wl"),r=wrapper(host,"wb-wr");
  kids.forEach(function(k){(k.getAttribute("data-wide")==="side"?r:l).appendChild(k);});
  row.appendChild(l);row.appendChild(r);host.appendChild(row);
}
function join(host){
  var kids=host.__wbKids;if(!kids)return;host.__wbKids=null;
  var row=host.querySelector(":scope>.wb-wcols");
  // 元の順番に戻す（入れ物の中でアプリが足した要素も、その入れ物の並びのまま後ろに戻す）
  var extra=row?Array.prototype.slice.call(row.querySelectorAll(":scope>.wb-wl>*,:scope>.wb-wr>*")).filter(function(k){return kids.indexOf(k)<0;}):[];
  kids.concat(extra).forEach(function(k){host.appendChild(k);});
  if(row)row.remove();
}
function edge(){ // 半開きのとき、左列の始まり（画面の左端からの距離）を折り目の計算に使う
  var h=hosts[0];if(!h)return;
  document.documentElement.style.setProperty("--wb-wx",Math.max(0,Math.round(h.getBoundingClientRect().left))+"px");
}
function bounds(){ // 上に固定された帯・見出しと、下に固定されたタブの高さを測り、右列の貼りつく位置と高さに使う
  var vw=window.innerWidth,vh=window.innerHeight,top=0,bot=0;
  var els=document.querySelectorAll("body>*,body>*>*,body>*>*>*");
  for(var i=0;i<els.length;i++){
    var e=els[i];if(e.closest(".wb-wcols"))continue;
    var cs=getComputedStyle(e),p=cs.position;if(p!=="fixed"&&p!=="sticky")continue;
    if(cs.display==="none"||cs.visibility==="hidden")continue;
    var r=e.getBoundingClientRect();if(!r.height||r.width<vw/2||r.height>vh/3)continue;
    if(p==="fixed"){if(r.top<=4)top=Math.max(top,r.bottom);else if(r.bottom>=vh-4)bot=Math.max(bot,vh-r.top);}
    else{var t=parseFloat(cs.top),b=parseFloat(cs.bottom);
      if(!isNaN(t))top=Math.max(top,t+r.height);else if(!isNaN(b))bot=Math.max(bot,b+r.height);}
  }
  // 左右の並びの下にページの続き（注意書き・タブの余白）があると、最下部で右列が押し上げられて見出しに隠れる。その分も下の余白に数える
  hosts.forEach(function(h){
    var row=h.querySelector(":scope>.wb-wcols");if(!row||!row.getClientRects().length)return;
    var tail=document.body.getBoundingClientRect().bottom-row.getBoundingClientRect().bottom;
    if(tail>bot&&tail<vh/2)bot=tail;
  });
  var st=document.documentElement.style;
  st.setProperty("--wb-wt",Math.round(top)+"px");st.setProperty("--wb-wb",Math.round(bot)+"px");
}
function empties(){ // 右列に見えるものが無いときは「左で選ぶと、ここに結果が出ます」を出す
  hosts.forEach(function(h){
    var r=h.querySelector(":scope>.wb-wcols>.wb-wr");if(!r)return;
    var has=false;for(var i=0;i<r.children.length;i++){if(r.children[i].getBoundingClientRect().height>1){has=true;break;}}
    if(r.classList.contains("wb-empty")===has)r.classList.toggle("wb-empty",!has);
  });
}
var tick=0;
function soon(){if(!on||tick)return;tick=setTimeout(function(){tick=0;if(on){empties();bounds();}},60);}
function apply(){
  var want=MQ.matches;
  if(want===on){if(on){edge();soon();}return;}
  on=want;
  var y=window.scrollY;
  document.documentElement.classList.toggle("wb-wide",on);
  if(roomy)document.documentElement.classList.add("wb-roomy");
  hosts.forEach(on?split:join);
  if(on){edge();empties();bounds();}
  window.scrollTo(0,y);
  try{window.dispatchEvent(new Event("resize"));}catch(e){}
}
function init(){
  if(mac)macCss();
  if(!setup())return;
  apply();
  if(MQ.addEventListener)MQ.addEventListener("change",apply);else if(MQ.addListener)MQ.addListener(apply);
  window.addEventListener("resize",function(){if(on){edge();soon();}});
  ["click","input","change","hashchange"].forEach(function(t){window.addEventListener(t,function(){soon();setTimeout(soon,350);},true);});
  window.addEventListener("load",soon);setTimeout(soon,500);setTimeout(soon,1500);
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();
})();
