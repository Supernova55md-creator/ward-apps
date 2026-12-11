/* 病棟アプリ共通：場面の記憶・検索からの移動・更新内容の1行（ward-apps/scene.js）
   読み込み：各アプリでは書かない。bar.js が自分の最初で <script src="../scene.js"> を足す（bar.js を読むアプリはすべて対象）。
   カルテ端末版（tools/karte.py）は bar.js ごと外すので、この3つは動かない（エラーにもならない）。

   1. 前回の続きから開く
      - 最後に開いていた場面タブ（role="tab" の何番目か）とスクロール位置だけを localStorage「ward-scene」に保存する。
        { slug: { i: タブの番号（タブが無ければ -1）, y: スクロール位置, t: 保存した時刻 } }。入力値は保存しない。
      - 次に新しく開いたとき（再読み込み・戻る/進むではないとき）、URL に # が無ければ、そのタブを押してその位置へ戻す。
        開いてすぐ利用者が画面を触ったら戻すのをやめる。
      - 帯（bar.js）の「入力クリア」→「消す」で WardScene.reset()：そのアプリの記録を消し、再読み込みまで保存しない。
      - 患者プロファイル（profile.js）の12時間の扱いには関わらない。
   2. 検索からの移動（#wq=タブ番号:語）
      - 入口・Mac 用の入口の中身検索（find.js・search-index.json）が「../slug/#wq=2:レベチラセタム」で開く。
        タブ番号のタブを押し、語を含む要素（閉じた <details> の中なら開く）へスクロールして枠で示す。
        その番号のタブで見つからなければ、ほかのタブを順に探す。済んだら # を外す（履歴は積まない）。
      - タブ番号を空にした「#wq=:語」は、今の画面から順に探す。iframe（mac/）の中でも動く（hashchange でも動く）。
   3. 更新内容の1行
      - アプリの <head> に <script type="application/json" id="wc-log">[["verN_YYYY-MM-DDx","変更点1行"], …]</script>
        （新しい順。先頭が今の版）。先頭の版をこの端末でまだ閉じていなければ、帯の下に「更新：…」を1行出す。
      - × で閉じると localStorage「ward-log-seen」{ slug: 版 } に記録し、次の版まで出さない。
        閉じなければ12秒で消え、次に開いたときにまた出る。
      - この端末で初めて記録を見るアプリは、先頭の版の日付が7日以内のときだけ出す（古い版は黙って記録する）。
      - wc-log が無いアプリ・iframe の中では出さない。 */
(function(){
"use strict";
if(window.WardScene)return;
var m=/\/([^\/]+)\/(?:index\.html)?$/.exec(location.pathname),slug=m?m[1]:"";
var noop={reset:function(){},jump:function(){return false;},save:function(){}};
if(!slug||slug==="study"||slug==="mac"||location.protocol==="file:"){window.WardScene=noop;return;}
var framed=true;try{framed=window.self!==window.top;}catch(e){}
var KEY="ward-scene",SEEN="ward-log-seen";

function rd(k){try{var v=JSON.parse(localStorage.getItem(k)||"null");return v&&typeof v==="object"?v:{};}catch(e){return {};}}
function wr(k,v){try{localStorage.setItem(k,JSON.stringify(v));}catch(e){}}

/* bar.js と同じ見つけ方：最初の tablist（直下の tab が2つ以上） */
function tabs(){
  var ls=document.querySelectorAll('[role="tablist"]');
  for(var i=0;i<ls.length;i++){
    var t=Array.prototype.filter.call(ls[i].querySelectorAll('[role="tab"]'),function(x){var c=x.parentElement&&x.parentElement.closest('[role="tablist"]');return c===ls[i];});
    if(t.length>=2)return t;
  }
  return [];
}
function cur(){var t=tabs();for(var i=0;i<t.length;i++)if(t[i].getAttribute("aria-selected")==="true")return i;return -1;}
function pick(i){var t=tabs();if(!t[i])return false;if(t[i].getAttribute("aria-selected")!=="true")t[i].click();return true;}

/* ---------- 1. 場面の保存と復元 ---------- */
var stopped=false,touched=false,restoring=false,sT=0;
function save(){
  if(stopped||restoring)return;
  var all=rd(KEY);
  all[slug]={i:cur(),y:Math.max(0,Math.round(window.scrollY||window.pageYOffset||0)),t:Date.now()};
  wr(KEY,all);
}
function later(){clearTimeout(sT);sT=setTimeout(save,400);}
function reset(){
  stopped=true;clearTimeout(sT);
  var all=rd(KEY);if(all[slug]){delete all[slug];wr(KEY,all);}
}
function navType(){
  try{var n=performance.getEntriesByType("navigation")[0];if(n&&n.type)return n.type;}catch(e){}
  try{var t=performance.navigation.type;return t===1?"reload":t===2?"back_forward":"navigate";}catch(e){}
  return "navigate";
}
function restore(){
  var s=rd(KEY)[slug];
  if(!s||location.hash||navType()!=="navigate")return;
  restoring=true;
  var n=0;
  function step(){
    if(touched){restoring=false;return;}
    if(s.i>0)pick(s.i);
    var y=s.y||0,max=Math.max(0,document.documentElement.scrollHeight-window.innerHeight);
    if(y>0)window.scrollTo(0,Math.min(y,max));
    /* 画面が後から伸びるアプリ（結果の描画・データの読み込み）に合わせて何度か合わせ直す */
    if(++n<6&&(y>max||(s.i>0&&cur()!==s.i)))setTimeout(step,250);
    else setTimeout(function(){restoring=false;},300);
  }
  step();
}
["touchstart","wheel","keydown","mousedown"].forEach(function(ev){
  window.addEventListener(ev,function(){touched=true;},{capture:true,passive:true});
});
window.addEventListener("scroll",later,{passive:true});
document.addEventListener("click",function(e){if(e.target&&e.target.closest&&e.target.closest('[role="tab"]'))setTimeout(save,60);},true);
window.addEventListener("pagehide",save);
document.addEventListener("visibilitychange",function(){if(document.visibilityState==="hidden")save();});

/* ---------- 2. 検索からの移動 ---------- */
var css='.wsq-hit{outline:3px solid #E0A800!important;outline-offset:3px;border-radius:4px;transition:outline-color 1.2s}'
+'.wsq-hit.wsq-out{outline-color:transparent!important}'
+'#wsqNote{position:fixed;left:8px;right:8px;top:calc(var(--wb-h,env(safe-area-inset-top,0px)) + 6px);z-index:2147482998;max-width:560px;margin:0 auto;box-sizing:border-box;'
+'display:flex;align-items:center;gap:8px;padding:6px 6px 6px 12px;border-radius:12px;border:1.5px solid #E0A800;background:#FFF8E1;color:#4A3A00;'
+'font:14px/1.45 -apple-system,"Hiragino Sans","Noto Sans JP",system-ui,sans-serif;box-shadow:0 4px 14px rgba(0,0,0,.18);transition:opacity .4s}'
+'#wsqNote .t{flex:1 1 auto;min-width:0;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}'
+'#wsqNote b{font-weight:700}'
+'#wsqNote button{flex:none;width:44px;height:44px;margin:-6px -2px -6px 0;border:0;background:none;color:inherit;font-size:22px;line-height:1;cursor:pointer}'
+'@media (prefers-color-scheme: dark){#wsqNote{background:#2B2410;border-color:#8A6D00;color:#F0D77A}.wsq-hit{outline-color:#F0C24B!important}}'
+'@media print{#wsqNote{display:none!important}}';
function style(){if(document.getElementById("wsqCss"))return;var s=document.createElement("style");s.id="wsqCss";s.textContent=css;(document.head||document.documentElement).appendChild(s);}

function nrm(t){t=String(t||"");try{t=t.normalize("NFKC");}catch(e){}return t.replace(/\s+/g," ").toLowerCase();}
var SKIPSEL="#wbBar,#wsqNote,#wcClrDlg,#wcClrBtn,#wcQrBtn,script,style,noscript,template";
function shown(el){return !!(el.getClientRects&&el.getClientRects().length);}
/* 語を含むいちばん内側の要素。見えている（または閉じた details の中の）ものを優先 */
function find(term){
  var w=nrm(term);if(!w)return null;
  var best=null,bestLen=1e9,hidden=null,hiddenLen=1e9;
  var walk=document.createTreeWalker(document.body,1,{acceptNode:function(n){return n.matches&&n.matches(SKIPSEL)?2:1;}});
  for(var el=walk.nextNode();el;el=walk.nextNode()){
    var tx=el.textContent;if(!tx||tx.length>4000)continue;
    if(nrm(tx).indexOf(w)<0)continue;
    var len=tx.length;
    if(shown(el)){if(len<bestLen){best=el;bestLen=len;}}
    else if(el.closest("details:not([open])")&&len<hiddenLen){hidden=el;hiddenLen=len;}
  }
  if(best)return best;
  if(hidden){for(var d=hidden.closest("details:not([open])");d;d=d.parentElement&&d.parentElement.closest("details:not([open])"))d.open=true;return shown(hidden)?hidden:null;}
  return null;
}
function mark(el){
  style();
  var top=0;try{top=parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--wb-o"))||0;}catch(e){}
  var r=el.getBoundingClientRect(),y=(window.scrollY||0)+r.top-Math.max(top+90,window.innerHeight*0.38);
  window.scrollTo(0,Math.max(0,y));
  el.classList.add("wsq-hit");
  setTimeout(function(){el.classList.add("wsq-out");},2200);
  setTimeout(function(){el.classList.remove("wsq-hit","wsq-out");},3600);
}
function clearHash(){
  try{history.replaceState(history.state,"",location.pathname+location.search);}catch(e){}
}
function jump(i,term){
  touched=true; /* 前回の場面には戻さない */
  var order=[],t=tabs(),k;
  if(i!=null&&i>=0&&t[i])order.push(i);
  if(!order.length&&cur()>=0)order.push(cur());
  for(k=0;k<t.length;k++)if(order.indexOf(k)<0)order.push(k);
  if(!t.length)order=[-1];
  var n=0,tries=0;
  function next(){
    if(n>=order.length){if(order[0]>=0)pick(order[0]);save();return;}
    var j=order[n];
    if(j>=0)pick(j);
    setTimeout(function(){
      var el=find(term);
      if(el){mark(el);setTimeout(save,500);return;}
      if(++tries<3&&n===0){setTimeout(next,250);return;} /* 最初のタブは描画を少し待つ */
      n++;tries=0;next();
    },n===0&&tries===0?120:80);
  }
  next();
  return true;
}
function fromHash(){
  var h=location.hash||"",mm=/^#wq=(-?\d*):(.*)$/.exec(h);
  if(!mm)return false;
  var term="";try{term=decodeURIComponent(mm[2]);}catch(e){term=mm[2];}
  clearHash();
  if(!term)return false;
  return jump(mm[1]===""?null:parseInt(mm[1],10),term);
}
window.addEventListener("hashchange",function(){fromHash();});

/* ---------- 3. 更新内容の1行 ---------- */
function logNote(){
  if(framed)return;
  var el=document.getElementById("wc-log");if(!el)return;
  var log;try{log=JSON.parse(el.textContent);}catch(e){return;}
  if(!Array.isArray(log)||!log.length||!Array.isArray(log[0]))return;
  var ver=String(log[0][0]||""),txt=String(log[0][1]||"");if(!ver||!txt)return;
  var seen=rd(SEEN);
  if(seen[slug]===ver)return;
  if(!seen[slug]){
    var dm=/(\d{4})-(\d{2})-(\d{2})/.exec(ver),d=dm?new Date(+dm[1],+dm[2]-1,+dm[3]):null;
    if(!d||Date.now()-d.getTime()>7*864e5){seen[slug]=ver;wr(SEEN,seen);return;}
  }
  style();
  var box=document.createElement("div");box.id="wsqNote";box.setAttribute("role","status");
  var sp=document.createElement("span");sp.className="t";
  var b=document.createElement("b");b.textContent="更新：";sp.appendChild(b);sp.appendChild(document.createTextNode(txt));
  sp.title=ver+"　"+txt;
  var x=document.createElement("button");x.type="button";x.setAttribute("aria-label","閉じる（次の更新まで出さない）");x.textContent="×";
  x.addEventListener("click",function(){var s=rd(SEEN);s[slug]=ver;wr(SEEN,s);box.remove();});
  box.appendChild(sp);box.appendChild(x);document.body.appendChild(box);
  setTimeout(function(){if(box.parentNode){box.style.opacity="0";setTimeout(function(){box.remove();},450);}},12000);
}

window.WardScene={reset:reset,jump:function(i,term){return jump(i,term);},save:save};

function init(){
  if(!fromHash())restore();
  logNote();
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",function(){setTimeout(init,0);});
else setTimeout(init,0);
})();
