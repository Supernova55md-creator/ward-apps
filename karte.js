/* 病棟アプリ共通：カルテ用テキスト（ward-apps/karte.js）
   各アプリで <script src="../karte.js"></script> を本体スクリプトより前に読み込む（入口は src="karte.js"）。
   カルテ端末版（tools/karte.py）ではインライン化される。

   API（window.WardKarte）
     build(spec) → 文字列
       spec = {
         title:  "評価・方針",                    … 1行目の見出し（【】で囲む）
         subject:"高血圧（急性期脳卒中：脳出血）",  … 見出しの後ろに続ける対象（任意）
         sections:[ {h:"評価", lines:["血圧 182/96 mmHg", ...]}, ... ],  … h は ＜＞ で囲む。lines は「・」付きの箇条書き
         footer: "JSH2025 に基づく補助判定"         … 最後に（）で囲んで1行（任意）
       }
       lines の要素が {raw:"…"} のときは「・」を付けずにそのまま出す。空・null の行は出さない。
     clean(s) → 電子カルテで文字化けしやすい記号を置き換えた文字列
       （≦≧ 以外の不等号は「以下・以上・未満・超」に、〜/～ は「から」、ローマ数字・丸数字・単位記号・ダッシュ類・
        絵文字・異体字セレクタなどを置換または除去。改行は \n、行末の空白は削る）
     copy(text) → Promise<boolean>（Clipboard API、使えなければ textarea + execCommand。file:// でも動く）
     bind(button, getText, opts) … ボタンを押すと getText() を clean してコピーし、ボタンの文字を
       「コピーしました」に2秒変える。opts.onDone(ok) があれば呼ぶ（トースト表示など）。
   患者を特定する情報（氏名・ID・生年月日）は扱わない。外部へは送らない。 */
(function(){
"use strict";
if(window.WardKarte)return;

/* 置き換え表（文字 → 置換後）。Shift_JIS（CP932）・JIS X 0208 に無い、または機種依存の文字 */
var MAP={
  "〜":"から","～":"から",                     /* 〜 ～（WAVE DASH 問題） */
  "—":"-","―":"-","–":"-","‒":"-","‐":"-","‑":"-","−":"-","－":"-","─":"-",
  "…":"...","‥":"..",
  "Ⅰ":"I","Ⅱ":"II","Ⅲ":"III","Ⅳ":"IV","Ⅴ":"V",
  "ⅰ":"i","ⅱ":"ii","ⅲ":"iii","ⅳ":"iv","ⅴ":"v",
  "µ":"μ",                                    /* MICRO SIGN → ギリシャ文字の μ（JIS にある方） */
  "㎎":"mg","㎏":"kg","㎖":"mL","㎗":"dL","㎕":"μL","㎜":"mm","㎝":"cm","㎞":"km","㎡":"m2","㏄":"cc","㍉":"ミリ","㌔":"キロ","㌢":"センチ","㍍":"メートル","㌘":"グラム",
  "≒":"≒",
  " ":" ","　":" ","\t":" ","​":"","‌":"","‍":"","﻿":"",
  "‘":"'","’":"'","“":"\"","”":"\"",
  "■":"","□":"","●":"","○":"","◆":"","◇":"","▲":"","△":"","▼":"","▽":"","★":"","☆":"","✓":"","✔":"","✕":"x","✖":"x","×":"×"
};
/* 丸数字 ①〜⑳ → (1)〜(20) */
for(var i=0;i<20;i++)MAP[String.fromCharCode(0x2460+i)]="("+(i+1)+")";

/* そのまま残してよい文字：ASCII・ひらがな・カタカナ・漢字・全角英数と記号（～を除く）・和文の句読点と括弧・ギリシャ文字・JIS の記号 */
var OK=/[\n\x20-\x7E、-〛〝-〿぀-ヿ一-鿿！-｝Α-Ωα-ω°±×÷§¶†‡‰′″※←-↓⇒⇔∀∃∆∇∈∋√∝∞∠∧-∬∴∵∽≒≠≡≦≧≪≫⊂⊃⊆⊇⊥⌒○℃№℡Å♀♂♪♭♯々]/;

function clean(s){
  s=String(s==null?"":s);
  try{s=s.normalize("NFC");}catch(e){}
  s=s.replace(/\r\n?/g,"\n");
  /* 不等号は日本語に（数値の前にある記号を「以下・以上・未満・超」として後ろに回す） */
  var NUM="(\\d+(?:\\.\\d+)?(?:\\s*\\/\\s*\\d+(?:\\.\\d+)?)?)";
  s=s.replace(/(?:<|＜)\s*(\d+(?:\.\d+)?)\s*[〜～~-]\s*(\d+(?:\.\d+)?)/g,"$1から$2未満")   /* <120〜140 */
     .replace(new RegExp("(?:≤|≦|<=)\\s*"+NUM,"g"),"$1以下")
     .replace(new RegExp("(?:≥|≧|>=)\\s*"+NUM,"g"),"$1以上")
     .replace(new RegExp("(?:<|＜)\\s*"+NUM,"g"),"$1未満")
     .replace(new RegExp("(?:>|＞)\\s*"+NUM,"g"),"$1超")
     .replace(/≤/g,"<=").replace(/≥/g,">=");
  /* 半角カタカナ → 全角 */
  s=s.replace(/[｡-ﾟ]+/g,function(m){try{return m.normalize("NFKC");}catch(e){return m;}});
  var out="";
  for(var j=0;j<s.length;j++){
    var c=s.charAt(j),code=s.charCodeAt(j);
    if(code>=0xD800&&code<=0xDBFF){j++;continue;}         /* 絵文字などサロゲートペアは落とす */
    if(code>=0xFE00&&code<=0xFE0F)continue;               /* 異体字セレクタ */
    if(MAP.hasOwnProperty(c)){out+=MAP[c];continue;}
    if(OK.test(c)){out+=c;continue;}
    /* 上記以外の記号は落とす（意味を持つ記号は上の表に足す） */
  }
  return out.split("\n").map(function(l){return l.replace(/ +$/,"");}).join("\n").replace(/\n{3,}/g,"\n\n").replace(/^\n+|\n+$/g,"");
}

function build(spec){
  spec=spec||{};
  var L=[];
  L.push("【"+(spec.title||"評価・方針")+"】"+(spec.subject||""));
  (spec.sections||[]).forEach(function(sec){
    var lines=(sec.lines||[]).filter(function(x){return x!=null&&x!==""&&!(x.raw!=null&&x.raw==="");});
    if(!lines.length)return;
    if(sec.h)L.push("＜"+sec.h+"＞");
    lines.forEach(function(x){L.push(typeof x==="object"&&x.raw!=null?String(x.raw):"・"+String(x));});
  });
  if(spec.footer)L.push("（"+spec.footer+"）");
  return clean(L.join("\n"));
}

function copy(text){
  text=String(text);
  return new Promise(function(res){
    var done=false;function fin(ok){if(!done){done=true;res(ok);}}
    function fb(){
      var ok=false,t=null;
      try{
        t=document.createElement("textarea");t.value=text;t.setAttribute("readonly","");
        t.style.cssText="position:fixed;top:0;left:0;width:1px;height:1px;opacity:0;font-size:16px;border:0;padding:0";
        document.body.appendChild(t);
        t.focus();t.select();
        try{var r=document.createRange();r.selectNodeContents(t);var sel=window.getSelection();sel.removeAllRanges();sel.addRange(r);}catch(e){}
        try{t.setSelectionRange(0,text.length);}catch(e){}
        ok=document.execCommand("copy");
      }catch(e){ok=false;}
      try{if(t)t.remove();}catch(e){}
      fin(!!ok);
    }
    try{
      if(navigator.clipboard&&navigator.clipboard.writeText){
        navigator.clipboard.writeText(text).then(function(){fin(true);},fb);return;
      }
    }catch(e){}
    fb();
  });
}

function bind(btn,getText,opts){
  if(!btn)return;opts=opts||{};
  var label=btn.textContent,timer=null;
  btn.addEventListener("click",function(){
    var t="";try{t=clean(getText());}catch(e){t="";}
    if(!t){if(opts.onDone)opts.onDone(false);return;}
    copy(t).then(function(ok){
      btn.textContent=ok?(opts.doneText||"コピーしました"):"コピーできませんでした";
      btn.setAttribute("data-copied",ok?"1":"0");
      clearTimeout(timer);timer=setTimeout(function(){btn.textContent=label;btn.removeAttribute("data-copied");},2000);
      if(opts.onDone)opts.onDone(ok,t);
    });
  });
}

window.WardKarte={build:build,clean:clean,copy:copy,bind:bind};
})();
