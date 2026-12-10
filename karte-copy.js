/* 病棟アプリ共通：カルテ用コピー（ward-apps/karte-copy.js）
   2026-12-10：htn の karte.js・dm の karte-copy.js・lipid の copy.js を1つにまとめた。共通のコピー部品はこれだけ。
   読み込み：各アプリで本体スクリプトより前に、script 要素の src に ../karte-copy.js を指定して読み込む。
   カルテ端末版（tools/karte.py）ではインライン化される。file:// でも動く。

   API（window.WardCopy）
     WardCopy.copy(文, opts) → Promise<boolean>
       文をプレーンテキストに整えてクリップボードに入れ、「コピーしました」を表示する
       （画面下の小さな表示＋ボタンの文字を約2秒変える）。
       自動でコピーできない端末では、文を選択した欄を開く（長押し・Ctrl+C で手でコピー）。
       opts：button … 押したボタン（文字を一時的に「コピーしました」に）
             done   … 成功時の表示文（既定「コピーしました」）
             status … 結果の文を出す要素（任意。成功 wcp-ok／失敗 wcp-ng の class を付ける）
             box    … 失敗時に文を出す要素（任意。中に textarea があればそこへ。無ければ画面中央の欄を開く）
             onDone(ok, 整形後の文) … 終わったときに呼ぶ（任意）
     WardCopy.bind(ボタン, 文を返す関数, opts) … ボタンを押すと copy(関数(), {button:ボタン, ...opts})
     WardCopy.build(spec) → 文字列（【評価・方針】＜評価＞＜方針＞ の定型文を組み立てる）
       spec = { title:"評価・方針", subject:"高血圧…", sections:[{h:"評価", lines:[…]}, …], footer:"…" }
       lines の要素は「・」付きの1行。{raw:"…"} はそのまま1行。空・null は出さない。
     WardCopy.plain(文) → 整形だけ（貼り付けたときと同じ文字列。改行は端末に合わせる）
     WardCopy.clean(文) … plain と同じ（旧 copy.js・karte.js の名前）
     WardCopy.rich(html, 文, opts) → Promise<boolean>
       書式付き（Word 向け）。text/html（html をそのまま）と text/plain（plain(文)）を同時にクリップボードへ入れる。
       ClipboardItem＋navigator.clipboard.write → だめなら copy イベントで setData を2種類＋execCommand("copy")
       （古い Edge・Chrome のカルテ端末向け）→ それもだめなら「書式付きでコピーできませんでした。文字だけでコピーします」
       と出して copy(文, opts) に落とす。opts は copy と同じ。html は style 属性で書式を付けたもの（class の CSS は貼り先に付いてこない）。

   整形（メモ帳・電子カルテ〈Shift_JIS／CP932〉に貼っても化けない・崩れないように）
     - HTMLタグ（<br> <div> など英字で始まるもの）を外し、&lt; などの文字参照を戻す。「<140」のような不等号は残す
     - 改行は Windows では CRLF、それ以外は LF。タブは全角空白、行末の空白は消す、空行は最大1行
     - 置き換え表 MAP（下）で化けやすい記号を置き換え、半角カナは全角に、
       表にも「そのまま残してよい文字」OK にも無い文字（絵文字・異体字セレクタなど）は消す
   患者を特定する情報は扱わない。外部へは送らない（端末内でクリップボードに入れるだけ）。 */
(function(){
"use strict";
if(window.WardCopy)return;

/* 置き換え表（文字 → 置換後） */
var MAP={
  /* 波ダッシュ・マイナス・ダッシュ類（Mac と Windows で別の文字になるもの） */
  "〜":"～", "−":"－", "—":"－", "―":"－", "–":"-", "‒":"-", "‐":"-", "‑":"-", "─":"－",
  /* 不等号・約 */
  "≥":"≧", "≤":"≦", "≈":"約",
  /* 注意・箇条書き・チェック */
  "⚠":"※", "•":"・", "✓":"", "✔":"", "✕":"x", "✖":"x",
  /* ローマ数字（機種依存） */
  "Ⅰ":"I","Ⅱ":"II","Ⅲ":"III","Ⅳ":"IV","Ⅴ":"V","Ⅵ":"VI","Ⅶ":"VII","Ⅷ":"VIII","Ⅸ":"IX","Ⅹ":"X",
  "ⅰ":"i","ⅱ":"ii","ⅲ":"iii","ⅳ":"iv","ⅴ":"v",
  /* 単位記号（機種依存） */
  "µ":"μ","㎎":"mg","㎏":"kg","㎖":"mL","㎗":"dL","㎕":"μL","㎜":"mm","㎝":"cm","㎞":"km","㎡":"m2","㏄":"cc",
  "㍉":"ミリ","㌔":"キロ","㌢":"センチ","㍍":"メートル","㌘":"グラム",
  /* 上付き・下付きの数字と符号 */
  "⁰":"0","¹":"1","²":"2","³":"3","⁴":"4","⁵":"5","⁶":"6","⁷":"7","⁸":"8","⁹":"9","⁺":"+","⁻":"-",
  "₀":"0","₁":"1","₂":"2","₃":"3","₄":"4","₅":"5","₆":"6","₇":"7","₈":"8","₉":"9","₊":"+","₋":"-",
  /* 空白・ゼロ幅・引用符 */
  " ":" "," ":" "," ":" "," ":" "," ":" ","\t":"　",
  "​":"","‌":"","‍":"","﻿":"",
  "‘":"'","’":"'","“":"\"","”":"\""
};
/* 丸数字 ①〜⑳ → (1)〜(20)（機種依存） */
for(var i=0;i<20;i++)MAP[String.fromCharCode(0x2460+i)]="("+(i+1)+")";

/* そのまま残してよい文字：ASCII・全角空白・和文の記号と括弧・かな・漢字・全角英数記号（～￠￡￢含む）・ギリシャ文字・キリル文字・JIS X 0208 の記号 */
var OK=/[\n\x20-\x7E　-〛〝-〿぀-ヿ一-鿿！-～￠-￥Α-ωЁА-яё°±×÷§¨´¶†‡‰′″※←-↓⇒⇔∀∂∃∇∈∋∑√∝∞∠∧-∬∮∴∵∽≒≠≡≦≧≪≫⊂⊃⊆⊇⊥⌒■□◆◇○◎●△▲▽▼★☆♀♂♪♭♯℃№℡Å‥…々〆〇]/;

function decode(s){
  return s.replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/&quot;/g,'"').replace(/&#39;/g,"'").replace(/&nbsp;/g," ").replace(/&amp;/g,"&");
}
function isWin(){
  try{ return /Win/i.test((navigator.userAgentData&&navigator.userAgentData.platform)||navigator.platform||"")||/Windows/i.test(navigator.userAgent||""); }catch(e){ return false; }
}
/* 改行は LF のまま整える（表示・テスト用の中身） */
function tidy(text){
  var s=String(text==null?"":text);
  s=s.replace(/\r\n?/g,"\n");
  s=s.replace(/<br\s*\/?>/gi,"\n").replace(/<\/(div|p|li|tr|h\d)>/gi,"\n").replace(/<\/?[A-Za-z][^<>]*>/g,"");
  s=decode(s);
  try{ s=s.normalize("NFC"); }catch(e){}
  s=s.replace(/[｡-ﾟ]+/g,function(m){ try{ return m.normalize("NFKC"); }catch(e){ return m; } }); /* 半角カナ → 全角 */
  var out="";
  for(var j=0;j<s.length;j++){
    var c=s.charAt(j), code=s.charCodeAt(j);
    if(code>=0xD800&&code<=0xDBFF){ j++; continue; }   /* 絵文字などサロゲートペアは消す */
    if(MAP.hasOwnProperty(c)){ out+=MAP[c]; continue; }
    if(OK.test(c)){ out+=c; continue; }
    /* それ以外（異体字セレクタ・記号系の絵文字など）は消す。意味を持つ記号は MAP に足す */
  }
  out=out.split("\n").map(function(l){ return l.replace(/[ 　]+$/,""); }).join("\n");
  return out.replace(/\n{3,}/g,"\n\n").replace(/^\n+|\n+$/g,"");
}
function plain(text){
  var s=tidy(text);
  return isWin()? s.replace(/\n/g,"\r\n") : s;
}

function build(spec){
  spec=spec||{};
  var L=["【"+(spec.title||"評価・方針")+"】"+(spec.subject||"")];
  (spec.sections||[]).forEach(function(sec){
    var lines=(sec.lines||[]).filter(function(x){ return x!=null&&x!==""&&!(typeof x==="object"&&(x.raw==null||x.raw==="")); });
    if(!lines.length) return;
    if(sec.h) L.push("＜"+sec.h+"＞");
    lines.forEach(function(x){ L.push(typeof x==="object"?String(x.raw):"・"+String(x)); });
  });
  if(spec.footer) L.push("（"+spec.footer+"）");
  return L.join("\n");
}

var FONT="-apple-system,'Hiragino Sans','Noto Sans JP',Meiryo,sans-serif";
var tEl=null, tTimer=null;
function toast(msg){
  try{
    if(!tEl){
      tEl=document.createElement("div");
      tEl.setAttribute("role","status"); tEl.setAttribute("aria-live","polite");
      tEl.style.cssText="position:fixed;left:50%;bottom:calc(88px + env(safe-area-inset-bottom));transform:translateX(-50%);background:#1b2430;color:#fff;padding:9px 16px;border-radius:20px;font:700 14px/1.3 "+FONT+";z-index:2147483002;opacity:0;transition:opacity .2s;pointer-events:none;box-shadow:0 2px 8px rgba(0,0,0,.25);max-width:90vw;text-align:center";
      document.body.appendChild(tEl);
    }
    tEl.textContent=msg; tEl.style.opacity="1";
    clearTimeout(tTimer); tTimer=setTimeout(function(){ tEl.style.opacity="0"; },1800);
  }catch(e){}
}
function flash(btn,msg){
  if(!btn) return;
  try{
    if(!btn.hasAttribute("data-wc-label")) btn.setAttribute("data-wc-label",btn.textContent);
    btn.textContent=msg; btn.setAttribute("data-copied","1");
    clearTimeout(btn.__wcT); btn.__wcT=setTimeout(function(){ btn.textContent=btn.getAttribute("data-wc-label"); btn.removeAttribute("data-copied"); },2000);
  }catch(e){}
}
function status(el,msg,ok){
  if(!el) return;
  try{
    el.setAttribute("role","status"); el.setAttribute("aria-live","polite");
    el.textContent=msg;
    el.className=(el.className.replace(/\b(wcp-ok|wcp-ng)\b/g,"").trim()+" "+(ok?"wcp-ok":"wcp-ng")).trim();
    clearTimeout(el.__wcT); if(ok) el.__wcT=setTimeout(function(){ el.textContent=""; },2500);
  }catch(e){}
}
function execCopy(s){
  var ta=document.createElement("textarea"), ok=false;
  ta.value=s; ta.setAttribute("readonly",""); ta.setAttribute("aria-hidden","true");
  ta.style.cssText="position:fixed;top:0;left:0;width:1px;height:1px;padding:0;border:0;opacity:0;font-size:16px";
  document.body.appendChild(ta);
  try{
    ta.focus(); ta.select();
    try{ ta.setSelectionRange(0,s.length); }catch(e){}
    ok=document.execCommand("copy");
  }catch(e){ ok=false; }
  try{ document.body.removeChild(ta); }catch(e){}
  return !!ok;
}
function selectAll(ta){ try{ ta.focus(); ta.select(); ta.setSelectionRange(0,ta.value.length); }catch(e){} }
/* 自動でコピーできないとき：文を選択した欄を開く */
function manual(s,box){
  if(box){
    var a=box.querySelector&&box.querySelector("textarea");
    box.hidden=false;
    if(a){ a.value=s; selectAll(a); } else box.textContent=s;
    return;
  }
  var bg=document.createElement("div");
  bg.className="wcp-manual";
  bg.style.cssText="position:fixed;inset:0;background:rgba(0,0,0,.45);z-index:2147483003;display:flex;align-items:center;justify-content:center;padding:16px";
  var bx=document.createElement("div");
  bx.setAttribute("role","dialog"); bx.setAttribute("aria-label","手でコピー");
  bx.style.cssText="background:#fff;color:#1b2430;border-radius:12px;max-width:560px;width:100%;padding:14px;box-sizing:border-box;font:14px/1.5 "+FONT;
  bx.innerHTML='<b style="display:block;margin-bottom:6px">自動でコピーできませんでした</b><div style="font-size:13px;color:#5a6675;margin-bottom:8px">下の文が選択されています。長押し（または Ctrl+C）でコピーしてください。</div>';
  var ta=document.createElement("textarea"); ta.value=s; ta.readOnly=true;
  ta.style.cssText="width:100%;height:240px;font-size:13px;line-height:1.5;font-family:inherit;border:1px solid #d7dee7;border-radius:8px;padding:8px;box-sizing:border-box";
  var cl=document.createElement("button"); cl.type="button"; cl.textContent="閉じる";
  cl.style.cssText="margin-top:8px;width:100%;padding:11px;border-radius:9px;border:1px solid #d7dee7;background:#fff;color:#1b2430;font:inherit;font-weight:700";
  cl.onclick=function(){ try{ document.body.removeChild(bg); }catch(e){} };
  bx.appendChild(ta); bx.appendChild(cl); bg.appendChild(bx); document.body.appendChild(bg);
  selectAll(ta);
}
function copy(text,opt){
  opt=opt||{};
  var s=plain(text), msg=opt.done||"コピーしました";
  function end(ok){ try{ if(opt.onDone) opt.onDone(ok,s); }catch(e){} return ok; }
  if(!s){ status(opt.status,"コピーする内容がありません",false); toast("コピーする内容がありません"); return Promise.resolve(end(false)); }
  function ok(){
    toast(msg); flash(opt.button,msg); status(opt.status,msg,true);
    if(opt.box) try{ opt.box.hidden=true; }catch(e){}
    return end(true);
  }
  function fb(){
    if(execCopy(s)) return ok();
    status(opt.status,"自動でコピーできませんでした。下の文を長押しして選択してください",false);
    manual(s,opt.box);
    return end(false);
  }
  try{
    if(navigator.clipboard&&navigator.clipboard.writeText&&window.isSecureContext!==false){
      return navigator.clipboard.writeText(s).then(ok,fb);
    }
  }catch(e){}
  return Promise.resolve(fb());
}
/* 書式付き：text/html と text/plain を同時に書く */
function rich(html,text,opt){
  opt=opt||{};
  var h=String(html==null?"":html), s=plain(text), msg=opt.done||"コピーしました";
  function end(ok){ try{ if(opt.onDone) opt.onDone(ok,s); }catch(e){} return ok; }
  if(!s||!h){ status(opt.status,"コピーする内容がありません",false); toast("コピーする内容がありません"); return Promise.resolve(end(false)); }
  function ok(){
    toast(msg); flash(opt.button,msg); status(opt.status,msg,true);
    if(opt.box) try{ opt.box.hidden=true; }catch(e){}
    return end(true);
  }
  /* copy イベントの中で setData を2種類（選択した欄を置いて execCommand） */
  function evCopy(){
    var set=false, r=false;
    function on(e){
      try{ e.clipboardData.setData("text/html",h); e.clipboardData.setData("text/plain",s); e.preventDefault(); set=true; }catch(x){ set=false; }
    }
    var ta=document.createElement("textarea");
    ta.value=s; ta.setAttribute("readonly",""); ta.setAttribute("aria-hidden","true");
    ta.style.cssText="position:fixed;top:0;left:0;width:1px;height:1px;padding:0;border:0;opacity:0;font-size:16px";
    document.addEventListener("copy",on,true);
    try{
      document.body.appendChild(ta); ta.focus(); ta.select();
      try{ ta.setSelectionRange(0,s.length); }catch(e){}
      r=document.execCommand("copy");
    }catch(e){ r=false; }
    document.removeEventListener("copy",on,true);
    try{ document.body.removeChild(ta); }catch(e){}
    return !!(r&&set);
  }
  function fb(){
    if(evCopy()) return ok();
    var m="書式付きでコピーできませんでした。文字だけでコピーします";
    toast(m); status(opt.status,m,false);
    var o={}, k; for(k in opt) o[k]=opt[k];
    o.onDone=function(okk,t){ if(okk) toast("書式付きでコピーできませんでした。文字だけでコピーしました"); try{ if(opt.onDone) opt.onDone(okk,t); }catch(e){} };
    return copy(text,o);
  }
  try{
    if(window.ClipboardItem&&navigator.clipboard&&navigator.clipboard.write&&window.isSecureContext!==false){
      var item=new window.ClipboardItem({"text/html":new Blob([h],{type:"text/html"}),"text/plain":new Blob([s],{type:"text/plain"})});
      return navigator.clipboard.write([item]).then(ok,fb);
    }
  }catch(e){}
  return Promise.resolve(fb());
}
function bind(btn,getText,opt){
  if(!btn) return;
  btn.addEventListener("click",function(){
    var t=""; try{ t=getText(); }catch(e){ t=""; }
    var o={}, k; opt=opt||{}; for(k in opt) o[k]=opt[k]; o.button=btn;
    copy(t,o);
  });
}

window.WardCopy={copy:copy, rich:rich, bind:bind, build:build, plain:plain, clean:plain, tidy:tidy, MAP:MAP};
})();
