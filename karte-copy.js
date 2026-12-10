/* 病棟アプリ共通：カルテ用コピー（ward-apps/karte-copy.js）
   各アプリの body の最後で ../karte-copy.js を読み込む（script 要素）。カルテ端末版（tools/karte.py）ではインライン化される。

   API
     WardCopy.copy(text, {button: 要素（任意）, done: "コピーしました"（任意）}) → Promise<boolean>
       text をプレーンテキストに整えてクリップボードに入れ、「コピーしました」と表示する。
       クリップボードが使えない環境では文字を選択した欄を開き、手でコピーできるようにする。
     WardCopy.plain(text) → string
       コピーする前の整形だけを行う（画面の確認・テスト用）。

   整形の仕様（メモ帳・電子カルテに貼っても崩れないように）
     - HTMLタグを外し、&lt; などの文字参照を戻す
     - 改行は Windows では CRLF、それ以外は LF。タブは全角空白1つに、行末の空白は消す。3行以上の空行は1行に
     - Shift_JIS（CP932）で化ける記号を置き換える：〜→～、−→－、—→－、–→-、≥→≧、≤→≦、⚠→※、
       下付き・上付き数字（₃ ⁻ ² など）→通常の文字、絵文字・異体字セレクタは消す、ノーブレークスペース→空白
     - 送信はしない（端末内でクリップボードに入れるだけ） */
(function(){
"use strict";
if(window.WardCopy)return;

var MAP={"〜":"～","−":"－","—":"－","–":"-","―":"－",
  "≥":"≧","≤":"≦","⚠":"※"," ":" "," ":" ","​":"",
  "₀":"0","₁":"1","₂":"2","₃":"3","₄":"4","₅":"5","₆":"6","₇":"7","₈":"8","₉":"9",
  "⁰":"0","¹":"1","²":"2","³":"3","⁴":"4","⁵":"5","⁶":"6","⁷":"7","⁸":"8","⁹":"9",
  "⁺":"+","⁻":"-","₊":"+","₋":"-"};

function decode(s){
  return s.replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/&quot;/g,'"').replace(/&#39;/g,"'").replace(/&nbsp;/g," ").replace(/&amp;/g,"&");
}
function isWin(){
  try{ return /Win/i.test((navigator.userAgentData&&navigator.userAgentData.platform)||navigator.platform||navigator.userAgent||""); }catch(e){ return false; }
}
function plain(text){
  var s=String(text==null?"":text);
  s=s.replace(/<br\s*\/?>/gi,"\n").replace(/<\/(div|p|li|tr|h\d)>/gi,"\n").replace(/<[^>]+>/g,"");
  s=decode(s);
  s=s.replace(/[〜−—–―≥≤⚠  ​⁰-₟¹²³]/g,function(c){ return MAP[c]!==undefined?MAP[c]:c; });
  s=s.replace(/[︀-️]/g,"");
  s=s.replace(/[\uD83C-\uD83E][\uDC00-\uDFFF]/g,"");           // 絵文字（U+1F000〜1FAFF）
  s=s.replace(/[☀-⛿✀-➿]/g,function(c){ return /[★☆☎]/.test(c)?c:""; }); // 記号系の絵文字（★☆☎は残す）
  s=s.replace(/\t/g,"　");
  s=s.replace(/\r\n?/g,"\n").split("\n").map(function(l){ return l.replace(/[ 　]+$/,""); }).join("\n");
  s=s.replace(/\n{3,}/g,"\n\n").replace(/^\n+|\n+$/g,"");
  return isWin()? s.replace(/\n/g,"\r\n") : s;
}

var tEl=null, tTimer=null;
function toast(msg){
  try{
    if(!tEl){
      tEl=document.createElement("div");
      tEl.setAttribute("role","status");
      tEl.style.cssText="position:fixed;left:50%;bottom:calc(88px + env(safe-area-inset-bottom));transform:translateX(-50%);background:#1b2430;color:#fff;padding:9px 16px;border-radius:20px;font:700 14px/1.3 -apple-system,'Hiragino Sans','Noto Sans JP',Meiryo,sans-serif;z-index:2147483002;opacity:0;transition:opacity .2s;pointer-events:none;box-shadow:0 2px 8px rgba(0,0,0,.25)";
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
    btn.textContent=msg;
    clearTimeout(btn.__wcT); btn.__wcT=setTimeout(function(){ btn.textContent=btn.getAttribute("data-wc-label"); },1800);
  }catch(e){}
}
function execCopy(s){
  var ta=document.createElement("textarea"), ok=false;
  ta.value=s; ta.setAttribute("readonly","");
  ta.style.cssText="position:fixed;top:0;left:0;width:1px;height:1px;opacity:0;font-size:16px";
  document.body.appendChild(ta);
  try{
    ta.focus(); ta.select(); ta.setSelectionRange(0,s.length);
    ok=document.execCommand("copy");
  }catch(e){ ok=false; }
  document.body.removeChild(ta);
  return ok;
}
function manual(s){
  var bg=document.createElement("div");
  bg.style.cssText="position:fixed;inset:0;background:rgba(0,0,0,.45);z-index:2147483003;display:flex;align-items:center;justify-content:center;padding:16px";
  var bx=document.createElement("div");
  bx.style.cssText="background:#fff;color:#1b2430;border-radius:12px;max-width:560px;width:100%;padding:14px;font:14px/1.5 -apple-system,'Hiragino Sans','Noto Sans JP',Meiryo,sans-serif";
  bx.innerHTML='<b style="display:block;margin-bottom:6px">自動でコピーできませんでした</b><div style="font-size:13px;color:#5a6675;margin-bottom:8px">下の文が選択されています。長押し（または Ctrl+C）でコピーしてください。</div>';
  var ta=document.createElement("textarea"); ta.value=s; ta.readOnly=true;
  ta.style.cssText="width:100%;height:240px;font-size:13px;line-height:1.5;font-family:inherit;border:1px solid #d7dee7;border-radius:8px;padding:8px;box-sizing:border-box";
  var cl=document.createElement("button"); cl.type="button"; cl.textContent="閉じる";
  cl.style.cssText="margin-top:8px;width:100%;padding:11px;border-radius:9px;border:1px solid #d7dee7;background:#fff;font:inherit;font-weight:700";
  cl.onclick=function(){ document.body.removeChild(bg); };
  bx.appendChild(ta); bx.appendChild(cl); bg.appendChild(bx); document.body.appendChild(bg);
  try{ ta.focus(); ta.select(); }catch(e){}
}
function copy(text,opt){
  opt=opt||{};
  var s=plain(text), msg=opt.done||"コピーしました";
  function ok(){ toast(msg); flash(opt.button,msg); return true; }
  function fb(){ if(execCopy(s)) return ok(); manual(s); return false; }
  try{
    if(navigator.clipboard && navigator.clipboard.writeText && window.isSecureContext!==false){
      return navigator.clipboard.writeText(s).then(ok, fb);
    }
  }catch(e){}
  return Promise.resolve(fb());
}

window.WardCopy={copy:copy, plain:plain};
})();
