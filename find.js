/* 病棟アプリ共通：中身まで探す検索（ward-apps/find.js）
   入口 index.html と Mac 用の入口 mac/ が読み込む。索引は search-index.json（tools/search_index.js で作る静的JSON。
   service worker が保存するのでオフラインでも動く）。外部へは送らない。

   API（window.WardFind）
     WardFind.render(箱, 検索語, opts) … 箱の中に「アプリの中」の候補を描く（候補が無ければ箱を隠す）
       opts：base  … アプリへのパスの前置き（入口は ""、mac は "../"）
             limit … 最初に見せる件数（既定 8。残りは「さらに n 件」で開く）
             onOpen(slug, hash, 項目) … 押したとき（mac が自分の画面で開く）。無ければふつうのリンクで開く
     WardFind.search(検索語) → Promise<[{s, name, t, scene, alt, href, hash}]>（良い順）
     WardFind.norm(文字) … 検索用の正規化（NFKC・小文字・カタカナ→ひらがな・空白1つ）
   リンク先：../slug/#wq=タブ番号:語（scene.js がタブを開いて語の場所へスクロールする）。setsumei は #id。 */
(function(){
"use strict";
if(window.WardFind)return;
var SRC=(document.currentScript&&document.currentScript.src)?new URL("search-index.json",document.currentScript.src).href:"search-index.json";
var data=null,loading=null;
function norm(t){t=String(t||"");try{t=t.normalize("NFKC");}catch(e){}t=t.toLowerCase();return t.replace(/[ァ-ヶ]/g,function(c){return String.fromCharCode(c.charCodeAt(0)-0x60);}).replace(/\s+/g," ");}
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];});}
function load(){
  if(data)return Promise.resolve(data);
  if(loading)return loading;
  loading=fetch(SRC).then(function(r){if(!r.ok)throw new Error(String(r.status));return r.json();}).then(function(j){
    j.items.forEach(function(x){x.n=norm(x[3]);x.na=norm(x[5]||"");});
    data=j;return j;
  }).catch(function(e){loading=null;throw e;});
  return loading;
}
var KIND={s:0,i:1,d:1,h:2};
function search(q){
  var ws=norm(q).trim().split(" ").filter(Boolean);
  if(!ws.length)return Promise.resolve([]);
  return load().then(function(j){
    var out=[];
    j.items.forEach(function(x){
      var all=x.n+" "+x.na;
      if(!ws.every(function(w){return all.indexOf(w)>=0;}))return;
      var w0=ws[0],sc=x.n===w0?0:x.n.indexOf(w0)===0?1:x.n.indexOf(w0)>=0?2:3;
      out.push({x:x,sc:sc*10+(KIND[x[2]]||0)+Math.min(x[3].length,40)/100});
    });
    out.sort(function(a,b){return a.sc-b.sc;});
    /* 同じアプリ・同じ場面の重なり（一般名と商品名）は1つに */
    var seen={},res=[];
    out.forEach(function(o){
      var x=o.x,key=x[0]+"|"+x[1]+"|"+norm(x[2]==="d"&&x[5]?[x[3],x[5]].sort().join("/"):x[3]);
      if(seen[key])return;seen[key]=1;
      var hash=x[1]===-2?x[4]:"#wq="+(x[1]>=0?x[1]:"")+":"+encodeURIComponent(x[3]);
      res.push({s:x[0],name:j.apps[x[0]]||x[0],t:x[3],kind:x[2],scene:x[1]===-2?"":x[4],alt:x[2]==="d"?(x[5]||""):"",hash:hash,href:x[0]+"/"+hash});
    });
    return res;
  });
}
var CSS='.wf-box{margin:4px 12px 10px;padding:4px 0;border:1px solid #d7dee7;border-radius:12px;background:#fff}'
+'.wf-h{font-size:13px;font-weight:700;color:#0b5cad;padding:8px 12px 4px}'
+'.wf-r{display:flex;align-items:center;gap:10px;min-height:44px;box-sizing:border-box;padding:6px 12px;border-top:1px solid #eef1f4;text-decoration:none;color:inherit;cursor:pointer}'
+'.wf-r img{width:28px;height:28px;border-radius:7px;flex:none}'
+'.wf-r .wf-t{flex:1 1 auto;min-width:0;font-size:15px;line-height:1.4}'
+'.wf-r .wf-t b{font-weight:700}.wf-r .wf-t span{display:block;font-size:12.5px;color:#5a6675;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}'
+'.wf-r .wf-k{flex:none;font-size:11.5px;padding:2px 7px;border-radius:999px;background:#eef4fb;color:#0b5cad}'
+'.wf-more{display:block;width:100%;min-height:44px;border:0;border-top:1px solid #eef1f4;background:none;color:#0b5cad;font:inherit;font-size:14px;font-weight:700;cursor:pointer}'
+'.wf-none{font-size:13px;color:#5a6675;padding:6px 12px 8px}'
+'@media (prefers-color-scheme: dark){.wf-box{background:#1c232a;border-color:#2c3640}.wf-h,.wf-more{color:#7fb3ea}.wf-r{border-color:#26303a}.wf-r .wf-t span,.wf-none{color:#9aa7b4}.wf-r .wf-k{background:#16202b;color:#7fb3ea}}';
function style(){if(document.getElementById("wfCss"))return;var s=document.createElement("style");s.id="wfCss";s.textContent=CSS;document.head.appendChild(s);}
var KN={s:"場面",h:"見出し",d:"薬",i:"説明"};
var seq=0;
function render(box,q,opts){
  opts=opts||{};var base=opts.base||"",limit=opts.limit||8,my=++seq;
  style();box.classList.add("wf-box");
  if(!norm(q).trim()){box.hidden=true;box.innerHTML="";return Promise.resolve([]);}
  return search(q).then(function(res){
    if(my!==seq)return res;
    if(!res.length){box.hidden=true;box.innerHTML="";return res;}
    box.hidden=false;
    function row(r){
      var sub=r.name+(r.scene?" › "+r.scene:"");
      return '<a class="wf-r" href="'+esc(base+r.href)+'" data-i="'+res.indexOf(r)+'"><img src="'+esc(base+r.s)+'/icon-192.png" alt="" loading="lazy">'
        +'<span class="wf-t"><b>'+esc(r.t)+'</b>'+(r.alt?"（"+esc(r.alt)+"）":"")+'<span>'+esc(sub)+'</span></span><span class="wf-k">'+KN[r.kind]+'</span></a>';
    }
    function draw(n){
      box.innerHTML='<div class="wf-h">アプリの中（薬・病名・場面）'+res.length+'件</div>'+res.slice(0,n).map(row).join("")
        +(res.length>n?'<button type="button" class="wf-more">さらに '+(res.length-n)+' 件</button>':'');
      var mb=box.querySelector(".wf-more");if(mb)mb.addEventListener("click",function(){draw(Math.min(res.length,n+30));});
    }
    draw(limit);
    if(!box.__wf){box.__wf=1;box.addEventListener("click",function(e){
      var a=e.target.closest&&e.target.closest("a.wf-r");if(!a||!box.__res)return;
      var r=box.__res[+a.getAttribute("data-i")];
      if(r&&opts.onOpen&&!e.metaKey&&!e.ctrlKey){e.preventDefault();opts.onOpen(r.s,r.hash,r);}
    });}
    box.__res=res;
    return res;
  }).catch(function(){
    if(my!==seq)return [];
    box.hidden=false;box.innerHTML='<div class="wf-none">アプリの中の検索：索引を読めませんでした（一度オンラインで開くと使えます）</div>';return [];
  });
}
window.WardFind={search:search,render:render,norm:norm,load:load};
})();
