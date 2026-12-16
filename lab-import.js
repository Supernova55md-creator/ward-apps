/* 病棟アプリ共通：検査値の貼り付け取り込み（ward-apps/lab-import.js）
   Ubie（電子カルテの生成AI）のテンプレート「23_検査値取り込み」の出力（【検査値取り込み】ward-v1 〜 【取り込みここまで】）を
   その場で読み取るだけの部品。通信しない・保存しない（貼り付けた文字列は変数に置くだけで localStorage にも入れない）。
   API：WardLab.parse(text) → {ok, base, fields:{key:{num,num2,txt,date,raw,warn}}, meds:[{text,cls:[],daily,warn}], cls:{}, unknown:[], errors:[]}
        WardLab.KEYS（行の名前と別名・単位・妥当範囲） / WardLab.DRUGS（薬の辞書） / WardLab.statinClass(med)
   WardLab.mount({host, map, onApplied}) … 貼り付け欄・確認表・反映の画面（院内版だけ。map の形は後半の説明） */
(function(root){
"use strict";

/* 行の名前（Ubie の出力どおり）と、手で書かれたときの別名。lo〜hi を外れた値は反映しない */
var KEYS=[
 {k:"base",  n:["基準日"],kind:"date"},
 {k:"age",   n:["年齢"],kind:"num",lo:18,hi:110},
 {k:"sex",   n:["性別"],kind:"sex"},
 {k:"ht",    n:["身長"],kind:"num",lo:100,hi:220},
 {k:"wt",    n:["体重"],kind:"num",lo:20,hi:250},
 {k:"bp",    n:["血圧","病棟血圧","診察室血圧"],kind:"bp"},
 {k:"hr",    n:["脈拍","心拍数","HR"],kind:"num",lo:20,hi:250},
 {k:"hbp",   n:["家庭血圧"],kind:"bp"},
 {k:"a1c",   n:["HbA1c","ヘモグロビンA1c","A1c"],kind:"num",lo:3,hi:20},
 {k:"bgmax", n:["血糖24時間最高","24時間の最高血糖","最高血糖"],kind:"num",lo:20,hi:1500},
 {k:"bg180", n:["血糖24時間180以上2回以上","血糖180以上2回以上"],kind:"yn"},
 {k:"bg70",  n:["血糖24時間70未満","血糖70未満"],kind:"yn"},
 {k:"cpr",   n:["空腹時CPR","CPR","Cペプチド"],kind:"num",lo:0,hi:30},
 {k:"cprbg", n:["CPR同時血糖"],kind:"num",lo:20,hi:1500},
 {k:"egfr",  n:["eGFR"],kind:"num",lo:1,hi:200},
 {k:"cr",    n:["Cr","クレアチニン","血清Cr"],kind:"num",lo:0.1,hi:20},
 {k:"k",     n:["K","カリウム","血清K"],kind:"num",lo:1.5,hi:9},
 {k:"ldl",   n:["LDL-C","LDL","LDLコレステロール"],kind:"num",lo:10,hi:1000},
 {k:"tg",    n:["TG","中性脂肪","トリグリセライド"],kind:"num",lo:10,hi:10000},
 {k:"hdl",   n:["HDL-C","HDL","HDLコレステロール"],kind:"num",lo:5,hi:200},
 {k:"tc",    n:["TC","総コレステロール","T-Cho"],kind:"num",lo:50,hi:1500},
 {k:"fast",  n:["採血条件"],kind:"fast"},
 {k:"lpa",   n:["Lp(a)","リポ蛋白(a)"],kind:"num",lo:0,hi:500},
 {k:"ck",    n:["CK","CPK"],kind:"num",lo:1,hi:100000},
 {k:"ckuln", n:["CK基準上限"],kind:"num",lo:50,hi:1000},
 {k:"alt",   n:["ALT","GPT"],kind:"num",lo:1,hi:10000},
 {k:"altuln",n:["ALT基準上限"],kind:"num",lo:10,hi:200},
 {k:"uacr",  n:["尿アルブミン/Cr比","UACR"],kind:"num",lo:0,hi:20000},
 {k:"upcr",  n:["尿蛋白/Cr比","UPCR"],kind:"num",lo:0,hi:50},
 {k:"meds",  n:["定期薬"],kind:"meds"},
 {k:"instdd",n:["インスリン1日総量"],kind:"num",lo:1,hi:300}
];

/* 薬の辞書：[分類コード, 名前…]。分類コード：dm 用 met dpp4 sglt2 glp1 tirz su glinide agi tzd imeg ins、
   htn 用 CCB ARB ACEI THZ BB ARNI MRA LOOP ALPHA、lipid 用 STATIN_STD STATIN_ATV STATIN_RSV STATIN_PTV eze bemp pcsk9 cyclo cyp warf。
   配合剤は分類を複数持つ。長い名前から先に照合し、照合した部分は消す（サクビトリルバルサルタン → ARNI のみ、バルサルタンに二重に当てない）。
   薬を足すときは、依頼者の確認を取ってから。 */
var DRUGS=[
 ["met","メトホルミン","メトグルコ","グリコラン"],
 ["dpp4","シタグリプチン","ジャヌビア","グラクティブ","ビルダグリプチン","エクア","リナグリプチン","トラゼンタ","テネリグリプチン","テネリア","アログリプチン","ネシーナ","アナグリプチン","スイニー","サキサグリプチン","オングリザ","トレラグリプチン","ザファテック","オマリグリプチン","マリゼブ"],
 ["sglt2","エンパグリフロジン","ジャディアンス","ダパグリフロジン","フォシーガ","カナグリフロジン","カナグル","イプラグリフロジン","スーグラ","トホグリフロジン","デベルザ","アプルウェイ","ルセオグリフロジン","ルセフィ"],
 ["glp1","セマグルチド","オゼンピック","リベルサス","デュラグルチド","トルリシティ","リラグルチド","ビクトーザ","リキシセナチド","リキスミア","エキセナチド","バイエッタ","ビデュリオン"],
 ["tirz","チルゼパチド","マンジャロ"],
 ["su","グリメピリド","アマリール","グリクラジド","グリミクロン","グリベンクラミド","オイグルコン","ダオニール"],
 ["glinide","ミチグリニド","グルファスト","レパグリニド","シュアポスト","ナテグリニド","スターシス","ファスティック"],
 ["agi","ボグリボース","ベイスン","アカルボース","グルコバイ","ミグリトール","セイブル"],
 ["tzd","ピオグリタゾン","アクトス"],
 ["imeg","イメグリミン","ツイミーグ"],
 /* 糖尿病ナビの「インスリン（配合注のゾルトファイ・ソリクアを含む）」に合わせ、配合注はインスリンだけに当てる */
 ["ins","ゾルトファイ","ソリクア","インスリン","ノボラピッド","ヒューマログ","アピドラ","フィアスプ","ルムジェブ","ランタス","レベミル","トレシーバ","グラルギン","デグルデク","ライゾデグ","ノボリン","ヒューマリン","イノレット"],
 ["dpp4,met","エクメット","イニシンク","メトアナ"],
 ["dpp4,sglt2","スージャヌ","カナリア","トラディアンス"],
 ["dpp4,tzd","リオベル"],
 ["tzd,su","ソニアス"],
 ["tzd,met","メタクト"],
 ["glinide,agi","グルベス"],

 ["ARNI","サクビトリルバルサルタン","サクビトリル","エンレスト"],
 ["CCB","アムロジピン","アムロジン","ノルバスク","ニフェジピン","アダラート","ベニジピン","コニール","シルニジピン","アテレック","アゼルニジピン","カルブロック","エホニジピン","ランデル","ニカルジピン","ペルジピン","ニルバジピン","ニバジール","マニジピン","カルスロット","バルニジピン","ヒポカ","フェロジピン","スプレンジール","ジルチアゼム","ヘルベッサー"],
 ["ARB","カンデサルタン","ブロプレス","テルミサルタン","ミカルディス","オルメサルタン","オルメテック","バルサルタン","ディオバン","ロサルタン","ニューロタン","イルベサルタン","イルベタン","アバプロ","アジルサルタン","アジルバ"],
 ["ACEI","エナラプリル","レニベース","イミダプリル","タナトリル","ペリンドプリル","コバシル","リシノプリル","ロンゲス","ゼストリル","カプトプリル","カプトリル","テモカプリル","エースコール","トランドラプリル","オドリック","デラプリル","アデカット"],
 ["THZ","ヒドロクロロチアジド","トリクロルメチアジド","フルイトラン","インダパミド","ナトリックス","テナキシル","クロルタリドン"],
 ["BB","ビソプロロール","メインテート","ビソノテープ","カルベジロール","アーチスト","メトプロロール","セロケン","ロプレソール","アテノロール","テノーミン","プロプラノロール","インデラル","アロチノロール","ラベタロール","トランデート","セリプロロール","セレクトール","ベタキソロール","ケルロング"],
 ["MRA","スピロノラクトン","アルダクトン","エプレレノン","セララ","エサキセレノン","ミネブロ","フィネレノン","ケレンディア"],
 ["LOOP","フロセミド","ラシックス","アゾセミド","ダイアート","トラセミド","ルプラック","ブメタニド","ルネトロン"],
 ["ALPHA","ドキサゾシン","カルデナリン","プラゾシン","ミニプレス","テラゾシン","ハイトラシン","バソメット","ウラピジル","エブランチル"],
 ["ARB,CCB","ミカムロ","エックスフォージ","ユニシア","レザルタス","アイミクス","ザクラス","アテディオ"],
 ["ARB,THZ","ミコンビ","コディオ","プレミネント","エカード","イルトラ"],
 ["ARB,CCB,THZ","ミカトリオ"],

 ["STATIN_STD","プラバスタチン","メバロチン","シンバスタチン","リポバス","フルバスタチン","ローコール"],
 ["STATIN_ATV","アトルバスタチン","リピトール"],
 ["STATIN_RSV","ロスバスタチン","クレストール"],
 ["STATIN_PTV","ピタバスタチン","リバロ"],
 ["eze","エゼチミブ","ゼチーア"],
 ["STATIN_ATV,eze","アトーゼット"],
 ["STATIN_RSV,eze","ロスーゼット"],
 ["CCB,STATIN_ATV","カデュエット"],
 ["bemp","ベムペド酸","ネクセトール"],
 ["pcsk9","エボロクマブ","レパーサ","インクリシラン","レクビオ","アリロクマブ","プラルエント"],
 ["cyclo","シクロスポリン","ネオーラル","サンディミュン"],
 ["warf","ワルファリン","ワーファリン"],
 ["cyp","クラリスロマイシン","クラリス","クラリシッド","イトラコナゾール","イトリゾール","ボリコナゾール","ブイフェンド","ポサコナゾール","ノクサフィル","リトナビル","ノービア"]
];
/* 名前は分かるが分類を決めない薬（確認表に「手で選ぶ」と出す） */
var ASK=["フルコナゾール","ジフルカン","ホスフルコナゾール","プロジフ"];

var Z2H={"０":"0","１":"1","２":"2","３":"3","４":"4","５":"5","６":"6","７":"7","８":"8","９":"9","．":".","，":",","／":"/","－":"-","−":"-","―":"-","：":":","（":"(","）":")","＜":"<","＞":">","≦":"<","≧":">","％":"%","　":" "};
function norm(s){return String(s).replace(/[０-９．，／－−―：（）＜＞≦≧％　]/g,function(c){return Z2H[c];});}
function nkey(s){return norm(s).replace(/\s+/g,"").replace(/[・\-‐]/g,"").toLowerCase();}

var KEYMAP={};
KEYS.forEach(function(d){d.n.forEach(function(n){KEYMAP[nkey(n)]=d;});});

var DATE_RE=/((?:19|20)\d{2})[-\/年.](\d{1,2})[-\/月.](\d{1,2})日?/;
function pdate(s){var m=norm(s).match(DATE_RE);if(!m)return null;
  var y=+m[1],mo=+m[2],d=+m[3];if(mo<1||mo>12||d<1||d>31)return null;
  return y+"-"+(mo<10?"0":"")+mo+"-"+(d<10?"0":"")+d;}
function stripDate(s){return s.replace(/\(\s*(?:測定日|記録日)?\s*(?:19|20)\d{2}[-\/年.]\d{1,2}[-\/月.]\d{1,2}日?[^)]*\)/g," ");}
function isNone(v){return /^(未記載|記載なし|不明|なし|-|ー|―|未測定|未検査)$/.test(v.replace(/\s/g,""))||v.replace(/\s/g,"")==="";}

/* 行を「名前」と「値」に分ける。太字記号・箇条書きの頭・前後の空白を落とす */
function splitLine(line){
  var s=norm(line).replace(/\*\*|__|`/g,"").replace(/^\s*(?:[-・●○■▼*]|\d+[.)])\s*/,"").trim();
  var i=s.indexOf(":");if(i<0)return null;
  return {name:s.slice(0,i).trim(),val:s.slice(i+1).trim()};
}

function parseNum(d,val){
  var v=stripDate(val).trim(),o={raw:val,date:pdate(val)};
  if(isNone(v)){o.none=true;return o;}
  if(/^[<>]/.test(v)||/[<>]\s*\d/.test(v)){o.warn="不等号つきの値は反映しません";return o;}
  var m=v.match(/-?\d+(?:\.\d+)?/);if(!m){o.warn="数値が読めません";return o;}
  var n=parseFloat(m[0]);
  if(d.k==="cr"&&/μmol|umol/i.test(v)){o.warn="単位がmg/dLではありません";return o;}
  if((d.k==="a1c")&&/mmol\/mol/i.test(v)){o.warn="単位が%ではありません";return o;}
  if(d.lo!=null&&(n<d.lo||n>d.hi)){o.warn="ありえない範囲の値です（"+d.lo+"〜"+d.hi+"）";return o;}
  o.num=n;return o;
}
function parseBP(val){
  var v=stripDate(val),o={raw:val,date:pdate(val)};
  if(isNone(v)){o.none=true;return o;}
  var m=norm(v).match(/(\d{2,3})\s*\/\s*(\d{2,3})/);if(!m){o.warn="血圧の形（収縮期/拡張期）で読めません";return o;}
  var s=+m[1],di=+m[2];if(s<50||s>300||di<20||di>200||di>=s){o.warn="ありえない血圧です";return o;}
  o.num=s;o.num2=di;return o;
}

/* 1日量（mg）。「1日5mg」「5mg/日」「1回5mg 1日2回」「5mg 1日2回」を読む。読めなければ null */
function dailyMg(t){
  var s=norm(t).replace(/\s+/g,"");
  var m=s.match(/1日(\d+(?:\.\d+)?)mg/);if(m)return parseFloat(m[1]);
  m=s.match(/(\d+(?:\.\d+)?)mg\/日/);if(m)return parseFloat(m[1]);
  m=s.match(/(?:1回)?(\d+(?:\.\d+)?)mg.*?1日(\d)回/);if(m)return parseFloat(m[1])*(+m[2]);
  m=s.match(/1日(\d)回.*?(?:1回)?(\d+(?:\.\d+)?)mg/);if(m)return parseFloat(m[2])*(+m[1]);
  return null;
}
var NAMES=[];
DRUGS.forEach(function(r){var c=r[0].split(",");r.slice(1).forEach(function(n){NAMES.push({n:n,c:c});});});
NAMES.sort(function(a,b){return b.n.length-a.n.length;});

function classify(text){
  var s=norm(text),cls=[],hit=[],ask=false;
  NAMES.forEach(function(x){if(s.indexOf(x.n)>=0){hit.push(x.n);x.c.forEach(function(c){if(cls.indexOf(c)<0)cls.push(c);});s=s.split(x.n).join("〓");}});
  ASK.forEach(function(n){if(s.indexOf(n)>=0)ask=true;});
  return {cls:cls,hit:hit,ask:ask};
}
/* スタチンの強さ（脂質異常症ナビの選択肢 none/std/strongLow/strongHigh に合わせる。境目はナビの表示どおり） */
function statinClass(med){
  var c=med.cls,d=med.daily;
  if(med.combo)return {v:null,warn:"配合剤のため強さは手で選んでください"};
  if(c.indexOf("STATIN_STD")>=0)return {v:"std"};
  var t=c.indexOf("STATIN_ATV")>=0?"atv":c.indexOf("STATIN_RSV")>=0?"rsv":c.indexOf("STATIN_PTV")>=0?"ptv":null;
  if(!t)return null;
  if(d==null)return {v:null,warn:"1日量が読めないため強さは手で選んでください"};
  if(t==="atv"){if(d===10)return {v:"strongLow"};if(d>=20)return {v:"strongHigh"};}
  if(t==="rsv"){if(d>=2.5&&d<=5)return {v:"strongLow"};if(d>=10)return {v:"strongHigh"};}
  if(t==="ptv"){if(d>=1&&d<=2)return {v:"strongLow"};if(d===4)return {v:"strongHigh"};}
  return {v:null,warn:"1日"+d+"mgはナビの区分にないため手で選んでください"};
}
/* スタチンを含む配合剤（スタチン＋他の分類、または「配合」の字）。成分量が書かれていても強さは手で選ばせる */
function isCombo(cls,t){return cls.some(function(c){return /^STATIN/.test(c);})&&(cls.length>1||/配合/.test(t));}
function parseMeds(val){
  var v=stripDate(val);if(isNone(v))return [];
  return norm(v).split(/\s\/\s|\/(?![日回])|、|;|；|\n/).map(function(t){return t.trim();}).filter(function(t){return t&&!isNone(t);}).map(function(t){
    var c=classify(t),m={text:t,cls:c.cls,daily:dailyMg(t),ask:c.ask,combo:isCombo(c.cls,t)};
    if(!c.cls.length)m.warn=c.ask?"分類は手で選んでください":"辞書にない薬です（反映しません）";
    return m;});
}

function parse(text){
  var r={ok:false,base:null,fields:{},meds:[],cls:{},unknown:[],errors:[]};
  if(!text||!String(text).trim()){r.errors.push("貼り付けた文字がありません");return r;}
  var lines=String(text).replace(/\r/g,"").split("\n"),inBlock=null,seen=0;
  for(var i=0;i<lines.length;i++){
    var L=lines[i];
    if(/【検査値取り込み】/.test(L)){inBlock=true;if(!/ward-v1/i.test(norm(L)))r.errors.push("形式の版（ward-v1）が見つかりません。読める行だけ読みます");continue;}
    if(/【取り込みここまで】|【AI生成/.test(L)){if(inBlock)break;else continue;}
    var p=splitLine(L);if(!p)continue;
    var d=KEYMAP[nkey(p.name)];
    if(!d){if(p.name)r.unknown.push(norm(L).trim());continue;}
    seen++;
    var o;
    if(d.kind==="num")o=parseNum(d,p.val);
    else if(d.kind==="bp")o=parseBP(p.val);
    else if(d.kind==="date"){o={raw:p.val,date:pdate(p.val)};r.base=o.date;}
    else if(d.kind==="sex"){var sv=stripDate(p.val).replace(/\s/g,"");o={raw:p.val};if(/^(男|男性|M|m|male)$/.test(sv))o.txt="m";else if(/^(女|女性|F|f|female)$/.test(sv))o.txt="f";else if(isNone(sv))o.none=true;else o.warn="性別が読めません";}
    else if(d.kind==="yn"){var yv=stripDate(p.val).replace(/\s/g,"");o={raw:p.val};if(/^あり/.test(yv))o.txt="yes";else if(/^なし$/.test(yv))o.txt="no";else if(/^(未記載|記載なし|不明|-)$/.test(yv)||!yv)o.none=true;else o.warn="あり／なしで読めません";}
    else if(d.kind==="fast"){var fv=stripDate(p.val).replace(/\s/g,"");o={raw:p.val};if(/^空腹/.test(fv))o.txt="1";else if(/^随時|^食後/.test(fv))o.txt="0";else o.none=true;}
    else if(d.kind==="meds"){r.meds=parseMeds(p.val);o={raw:p.val};}
    if(r.fields[d.k]&&!r.fields[d.k].none)continue; /* 同じ行が2回あれば最初を使う */
    r.fields[d.k]=o;
  }
  r.meds.forEach(function(m){m.cls.forEach(function(c){r.cls[c]=true;});});
  r.ok=seen>0;
  if(!seen)r.errors.push("読める行がありません。Ubie のテンプレート「23_検査値取り込み」の出力をそのまま貼ってください");
  return r;
}
/* 基準日（なければ今日）から何日前か */
function daysAgo(date,base){if(!date)return null;var b=base?new Date(base+"T00:00:00"):new Date();b.setHours(0,0,0,0);var d=new Date(date+"T00:00:00");return Math.round((b-d)/86400000);}

/* ===== 画面（貼り付け欄 → 確認表 → 反映） =====
   WardLab.mount({host, map, onApplied})。院内版（file: か window.KARTE_LINKS）だけ描く。公開版にも出すときは SHOW_PUBLIC を true にする。
   map = {fields:[{k:行のキー, label:表示名, unit:単位, to:function(o){return [[セレクタ, 値], …];}, note:表示だけのときの注意}],
          meds:{分類コード:[セレクタ, 表示名]}, medsAlso:[[セレクタ, 値], …]（薬を1つでも入れたとき一緒に入れる）,
          statin:スタチンの select のセレクタ, ask:分類を決めない薬があるときの案内}
   値の入れ方は要素で決まる：checkbox・radio は true／false、input・select は文字、区分ボタン（role="group" の箱）は data-v。
   薬の欄はチェックを入れるだけで外さない。反映前の値は変数に持つだけ（「元に戻す」は次に入力するまで1回）。 */
var OLD_DAYS=91;
var CSS=''
+'.wlab{--wl-bg:#fff;--wl-ink:#1B2428;--wl-mu:#5B666B;--wl-ln:#D0D7DA;--wl-ac:#1D5FA8;--wl-acink:#fff;--wl-red:#B42318;--wl-or:#8A5200;--wl-orbg:#FFF1D6;font:16px/1.55 -apple-system,"Hiragino Sans","Yu Gothic UI","Meiryo",system-ui,sans-serif;color:var(--wl-ink)}'
+'.wlab *{box-sizing:border-box}'
+'.wlab button{font:inherit;font-weight:700;min-height:44px;padding:8px 16px;border-radius:10px;border:1.5px solid var(--wl-ac);background:var(--wl-bg);color:var(--wl-ac);cursor:pointer}'
+'.wlab button.p{background:var(--wl-ac);color:var(--wl-acink)}.wlab button:disabled{opacity:.45;cursor:default}'
+'.wlab-host{margin:0 0 12px}.wlab-host>button{width:100%}'
+'.wlab-msg{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-top:8px;padding:8px 12px;border:1px solid var(--wl-ln);border-radius:10px;background:var(--wl-bg)}'
+'.wlab-dlg{position:fixed;inset:0;z-index:2147483002;display:flex;align-items:center;justify-content:center;background:rgba(0,0,0,.45);padding:12px}'
+'.wlab-bx{background:var(--wl-bg);color:var(--wl-ink);border-radius:14px;width:100%;max-width:860px;max-height:100%;overflow:auto;padding:16px}'
+'.wlab-bx h2{font-size:18px;margin:0 0 6px;padding:0;border:0;color:inherit;background:none}.wlab-bx p{margin:6px 0}'
+'.wlab-bx textarea{width:100%;min-height:240px;font:16px/1.5 inherit;font-family:inherit;padding:10px;border:1.5px solid var(--wl-ln);border-radius:10px;background:var(--wl-bg);color:var(--wl-ink)}'
+'.wlab-rw{display:flex;flex-wrap:wrap;gap:8px;justify-content:flex-end;margin-top:12px}'
+'.wlab-bx table{width:100%;border-collapse:collapse;font-size:16px}.wlab-bx th{text-align:left;font-weight:700;color:var(--wl-mu);padding:6px;border-bottom:2px solid var(--wl-ln)}'
+'.wlab-bx td{padding:6px;border-bottom:1px solid var(--wl-ln);vertical-align:top;overflow-wrap:anywhere}'
+'.wlab-bx td label{display:flex;align-items:center;justify-content:center;min-width:44px;min-height:44px;cursor:pointer}.wlab-bx td input{width:24px;height:24px;margin:0}'
+'.wlab .r{color:var(--wl-red);font-weight:700}.wlab .o{color:var(--wl-or);font-weight:700}.wlab .g{color:var(--wl-mu)}'
+'.wlab .ob{background:var(--wl-orbg);color:var(--wl-or);padding:8px 10px;border-radius:8px}'
+'@media (max-width:600px){.wlab-bx thead{display:none}.wlab-bx tr{display:grid;grid-template-columns:1fr 48px;border-bottom:1px solid var(--wl-ln);padding:8px 0}.wlab-bx td{border:0;padding:1px 0;grid-column:1}.wlab-bx td.c{grid-column:2;grid-row:1/span 4}.wlab-bx td[data-l]:before{content:attr(data-l) "：";color:var(--wl-mu)}.wlab-bx td:empty{display:none}}'
+'@media (prefers-color-scheme:dark){.wlab{--wl-bg:#1F2427;--wl-ink:#ECEFF0;--wl-mu:#A9B3B6;--wl-ln:#3A4246;--wl-ac:#8DB7F2;--wl-acink:#10233B;--wl-red:#FF8A80;--wl-or:#F2B85B;--wl-orbg:#3A2A12}}'
+'@media print{.wlab{display:none!important}}';
function mk(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e;}
function q(s){return document.querySelector(s);}
function isSeg(e){return e.getAttribute("role")==="group";}
function pressed(e){return e.querySelector('button[aria-pressed="true"]');}
function group(e){return e.name?Array.prototype.slice.call(document.querySelectorAll('input[type=radio][name="'+e.name+'"]')):[e];}
function optTxt(s){var o=s.options[s.selectedIndex];return o?o.textContent.split("（")[0].trim():"";}
/* いまの値（確認表の表示用） */
function nowTxt(sel){
  var e=q(sel);if(!e)return "";
  if(isSeg(e)){var b=pressed(e);return b?b.textContent.trim():"未入力";}
  if(e.type==="checkbox")return e.checked?"チェックあり":"チェックなし";
  if(e.type==="radio"){var c=group(e).filter(function(x){return x.checked;})[0];return c?(c.closest("label")||c.parentNode).textContent.trim():"未入力";}
  if(e.tagName==="SELECT")return optTxt(e);
  return e.value===""?"未入力":e.value;
}
/* 反映前の状態を関数で持つ（呼ぶと戻る） */
function keep(sel){
  var e=q(sel);
  if(isSeg(e)){var b=pressed(e);return function(){Array.prototype.forEach.call(e.querySelectorAll("button"),function(x){x.setAttribute("aria-pressed",x===b?"true":"false");});};}
  if(e.type==="radio"){var g=group(e),c=g.map(function(x){return x.checked;});return function(){g.forEach(function(x,i){x.checked=c[i];});};}
  if(e.type==="checkbox"){var k=e.checked;return function(){e.checked=k;};}
  var v=e.value;return function(){e.value=v;};
}
function put(sel,v){
  var e=q(sel);
  if(isSeg(e)){var b=e.querySelector('button[data-v="'+v+'"]');if(b&&b.getAttribute("aria-pressed")!=="true")b.click();}
  else if(e.type==="checkbox"||e.type==="radio")e.checked=!!v;
  else e.value=String(v);
}
function fire(sel){var e=q(sel);if(isSeg(e))return;["input","change"].forEach(function(t){e.dispatchEvent(new Event(t,{bubbles:true}));});}
function setProf(p){try{if(root.WardProfile)root.WardProfile.set(p);}catch(e){}}
function visible(){return WL.SHOW_PUBLIC||location.protocol==="file:"||!!root.KARTE_LINKS;}

/* 確認表の行を作る */
function rowsOf(r,map){
  var rows=[],unused=0,used={};
  map.fields.forEach(function(f){used[f.k]=1;});
  Object.keys(r.fields).forEach(function(k){if(k!=="base"&&k!=="meds"&&!used[k]&&!r.fields[k].none)unused++;});
  map.fields.forEach(function(f){
    var o=r.fields[f.k];if(!o||o.none)return;
    var w={name:f.label,ops:null,k:f.k,o:o,on:true},v=o.num!=null?o.num+(o.num2!=null?"/"+o.num2:""):null;
    if(o.warn){w.val=String(o.raw).replace(/\*\*/g,"").replace(/[（(].*$/,"").trim();w.bad=o.warn;}
    else{
      w.val=o.txt!=null?({m:"男性",f:"女性",yes:"あり",no:"なし","1":"空腹時","0":"随時"}[o.txt]||o.txt):v+(f.unit?" "+f.unit:"");
      if(f.note)w.note=f.note;
      else{w.ops=f.to(o);w.now=w.ops.map(function(p){return nowTxt(p[0]);}).filter(function(x,i,a){return a.indexOf(x)===i||a.length===2;}).join("/");if(w.now==="未入力/未入力")w.now="未入力";if(f.show)w.val+=" → "+f.show(o);}
    }
    if(o.date){var n=daysAgo(o.date,r.base);w.date=o.date.replace(/-/g,"/")+(n<0?"（基準日より後）":n===0?"（当日）":"（"+n+"日前）");
      if(n>=OLD_DAYS){w.old="古い値";w.on=false;}else if(n<0){w.old="日付を確認";w.on=false;}}
    rows.push(w);
  });
  var st=r.meds.filter(function(m){return m.cls.some(function(c){return /^STATIN/.test(c);});}),have={};
  r.meds.forEach(function(m){
    var w={name:m.text,ops:[],on:true,med:true},lab=[];
    if(!m.cls.length){
      if(m.ask){if(!map.ask){unused++;return;}w.ops=null;w.warn=map.ask;}
      else{w.ops=null;w.gray="辞書にない薬。反映しません";}
      rows.push(w);return;
    }
    m.cls.forEach(function(c){
      if(map.meds[c]){have[c]=1;w.ops.push([map.meds[c][0],true]);lab.push(map.meds[c][1]);}
    });
    if(map.statin&&st.indexOf(m)>=0){
      have.STATIN=1;
      var s=st.length>1?{v:null,warn:"スタチンが2つ以上あるため手で選んでください"}:statinClass(m);
      if(s.v){w.ops.push([map.statin,s.v]);var op=q(map.statin+' option[value="'+s.v+'"]');lab.push(op?op.textContent.split("（")[0]:s.v);}
      else{lab.push("スタチン");w.warn="スタチン："+s.warn;}
    }
    if(!lab.length){unused++;return;}
    w.val=lab.join("＋");
    if(!w.ops.length)w.ops=null;else w.now=w.ops.map(function(p){return nowTxt(p[0]);}).join("/");
    rows.push(w);
  });
  var left=Object.keys(map.meds).filter(function(c){var e=q(map.meds[c][0]);return e&&e.checked&&!have[c];}).map(function(c){return map.meds[c][1];});
  if(map.statin&&!have.STATIN){var se=q(map.statin);if(se&&se.value&&se.value!=="none")left.push("スタチン");}
  return {rows:rows,unused:unused,left:left};
}

function mount(opts){
  if(!opts||!opts.host||!visible())return;
  var map=opts.map,host=opts.host,dlg=null,undo=null,msg=null;
  if(!document.getElementById("wlabCss")){var st=mk("style");st.id="wlabCss";st.textContent=CSS;document.head.appendChild(st);}
  host.className+=" wlab wlab-host";
  var open=mk("button","","検査値を貼り付け（Ubie）");open.type="button";host.appendChild(open);
  function btn(t,fn,c){var b=mk("button",c||"",t);b.type="button";b.addEventListener("click",fn);return b;}
  function close(){if(!dlg)return;var t=dlg.querySelector("textarea");if(t)t.value="";dlg.remove();dlg=null;open.focus();}
  function box(title){
    if(dlg)dlg.remove();
    dlg=mk("div","wlab wlab-dlg");dlg.setAttribute("role","dialog");dlg.setAttribute("aria-modal","true");dlg.setAttribute("aria-label",title);
    var b=mk("div","wlab-bx");b.appendChild(mk("h2","",title));dlg.appendChild(b);document.body.appendChild(dlg);return b;
  }
  function paste(){
    var b=box("検査値を貼り付け（Ubie）");
    b.appendChild(mk("p","","貼り付けた文字は保存しません。読み取りはこの端末の中だけで行います"));
    var t=mk("textarea");t.setAttribute("autocomplete","off");t.setAttribute("spellcheck","false");t.setAttribute("aria-label","Ubie の出力");t.placeholder="【検査値取り込み】ward-v1 から【取り込みここまで】まで";
    var er=mk("p","r");er.setAttribute("role","alert");
    var rw=mk("div","wlab-rw");
    rw.appendChild(btn("やめる",close));
    rw.appendChild(btn("読み取る",function(){var r=parse(t.value);if(!r.ok){er.textContent=r.errors.join("。");return;}t.value="";confirm(r);},"p"));
    b.appendChild(t);b.appendChild(er);b.appendChild(rw);t.focus();
  }
  function confirm(r){
    var b=box("読み取った値の確認"),R=rowsOf(r,map),n=0;
    b.appendChild(mk("p","",r.base?"基準日 "+r.base.replace(/-/g,"/"):"基準日の記載がないため、今日から数えています"));
    r.errors.forEach(function(x){b.appendChild(mk("p","ob",x));});
    var tb=mk("table"),th=mk("thead"),hr=mk("tr"),bd=mk("tbody");
    ["項目","取り込む値","測定日","今の値","反映"].forEach(function(x){hr.appendChild(mk("th","",x));});
    th.appendChild(hr);tb.appendChild(th);tb.appendChild(bd);
    var go=btn("チェックした項目を反映",function(){apply(R.rows.filter(function(w){return w.ops&&w.cb.checked;}));},"p");
    function cnt(){go.disabled=!R.rows.some(function(w){return w.ops&&w.cb.checked;});}
    R.rows.forEach(function(w){
      var tr=mk("tr"),c;
      c=mk("td");c.appendChild(mk("b","",w.name));tr.appendChild(c);
      c=mk("td");c.setAttribute("data-l",w.med?"分類":"取り込む値");
      if(w.val)c.appendChild(mk("span","",(w.med?"→ ":"")+w.val));
      [["bad","r"],["warn","o"],["note","o"],["gray","g"]].forEach(function(x){if(w[x[0]]){if(c.childNodes.length)c.appendChild(document.createElement("br"));c.appendChild(mk("span",x[1],w[x[0]]+(x[0]==="bad"&&!/反映しません/.test(w.bad)?"（反映しません）":"")));}});
      tr.appendChild(c);
      c=mk("td");if(w.date){c.setAttribute("data-l","測定日");c.appendChild(mk("span","",w.date));if(w.old){c.appendChild(document.createTextNode(" "));c.appendChild(mk("span","o",w.old));}}tr.appendChild(c);
      c=mk("td");if(w.now){c.setAttribute("data-l","今の値");c.appendChild(mk("span","",w.now));}tr.appendChild(c);
      c=mk("td","c");if(w.ops){var l=mk("label");w.cb=mk("input");w.cb.type="checkbox";w.cb.checked=w.on;w.cb.setAttribute("aria-label",w.name+" を反映");w.cb.addEventListener("change",cnt);l.appendChild(w.cb);c.appendChild(l);}tr.appendChild(c);
      bd.appendChild(tr);n++;
    });
    if(n)b.appendChild(tb);else b.appendChild(mk("p","","このナビで使う値がありません"));
    if(R.left.length)b.appendChild(mk("p","ob","取り込みにない薬の欄がチェックされたままです："+R.left.join("、")));
    if(R.unused)b.appendChild(mk("p","g","このナビでは使わない値："+R.unused+"件"));
    if(r.unknown.length)b.appendChild(mk("p","g","名前が分からず読まなかった行："+r.unknown.map(function(x){return x.replace(/^[-・*\s]+/,"");}).join(" ／ ")));
    var rw=mk("div","wlab-rw");rw.appendChild(btn("やめる",close));rw.appendChild(btn("貼り直す",paste));rw.appendChild(go);b.appendChild(rw);cnt();go.focus();dlg.querySelector(".wlab-bx").scrollTop=0;
  }
  function done(){if(opts.onApplied)try{opts.onApplied();}catch(e){}}
  function note(t,u){if(msg)msg.remove();msg=mk("div","wlab-msg");msg.setAttribute("role","status");msg.appendChild(mk("span","",t));if(u)msg.appendChild(u);host.appendChild(msg);}
  function apply(ws){
    var ops=[],p={},prev=null,anyMed=false;
    ws.forEach(function(w){
      ops=ops.concat(w.ops);if(w.med)anyMed=true;
      if(w.k==="age")p.age=w.o.num<65?"lt65":w.o.num<75?"65-74":"ge75";
      if(w.k==="sex")p.sex=w.o.txt;
      if(w.k==="wt")p.weight=w.o.num;
    });
    if(anyMed&&map.medsAlso)ops=map.medsAlso.concat(ops);
    ops=ops.filter(function(o){return q(o[0]);});
    try{prev=root.WardProfile?root.WardProfile.get():null;}catch(e){}
    var back=ops.map(function(o){return keep(o[0]);});
    /* profile.js は人の操作だけを書き戻すので、年齢区分・性別・体重はここで書く（前の患者の値で上書きされないよう先に） */
    if(Object.keys(p).length)setProf(p);
    ops.forEach(function(o){put(o[0],o[1]);});
    ops.forEach(function(o){fire(o[0]);});
    done();close();
    undo=function(){
      undo=null;
      function vals(){back.forEach(function(f){f();});}
      function prof(){if(prev){var x={};Object.keys(prev).forEach(function(k){if(k!=="v"&&k!=="updatedAt")x[k]=prev[k];});setProf(x);}}
      vals();prof();vals();ops.forEach(function(o){fire(o[0]);});prof();vals();done();
      note("反映前の値に戻しました");
    };
    note(ws.length+"項目を反映しました",btn("元に戻す",function(){if(undo)undo();}));
  }
  /* 次に手で入力したら「元に戻す」を消す */
  function drop(e){
    if(!undo||!e.isTrusted||(dlg&&dlg.contains(e.target)))return;
    if(e.type==="click"&&!(e.target.closest&&e.target.closest('[role="group"] button,[data-load],#clrBtn,#btnExample')))return;
    undo=null;if(msg){msg.remove();msg=null;}
  }
  ["input","change","click"].forEach(function(t){document.addEventListener(t,drop,true);});
  document.addEventListener("keydown",function(e){if(e.key==="Escape"&&dlg)close();});
  open.addEventListener("click",paste);
}

var WL=root.WardLab={SHOW_PUBLIC:false,mount:mount,KEYS:KEYS,DRUGS:DRUGS,parse:parse,classify:classify,dailyMg:dailyMg,statinClass:statinClass,daysAgo:daysAgo,norm:norm};
})(typeof window!=="undefined"?window:globalThis);
