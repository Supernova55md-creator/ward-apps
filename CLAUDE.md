# ward-apps の作業ルール（Claude Code 向け）
脳神経内科医が病棟・外来で使う自作ナビの集まり。GitHub Pages で公開（https://supernova55md-creator.github.io/ward-apps/）。公開リポジトリなので、患者情報と院内の情報（職員名・内線・院内の様式や手順書）は置かない。

## 1. 既定の仕様
- 使う人は本人。縦画面、オフラインで動く、入力は端末内（localStorage／IndexedDB）だけに保存。患者を特定する情報は入れない、外部に送らない。
- 根拠のガイドライン・文献を画面内に出す。文献は PubMed か公式サイトのリンクで、タイトルを確かめたものだけ。
- 診療判断の補助であり、最終判断は診察と原典で行う旨を画面に入れる。

## 2. 中身
- 薬は「一般名（商品名 規格）・用量・注意点」。薬効分類で挙げるときも、代表的な一般名2〜3個に商品名を添える。商品名は確かめたものだけ。
- 用量・基準の数値は、添付文書・原典と照合済みか未照合かを区別し、未照合は画面にもそう書く。
- 判定・推奨を出すアプリは、代表的な症例を何通りか入れて結果を確かめる。
- 判定基準・推奨内容は、依頼で明示されていない限り変えない。必要と思ったら出典つきで提案して止まる。
- 本の文章・図表をそのまま置かない。要点を自分の言葉でまとめる。

## 3. 形式
- 各アプリは <slug>/index.html の単一ファイル。外部CDN・Webフォントは使わない。
- 下部タブ、sticky ヘッダー、safe-area 対応。head は noindex,nofollow、アイコン、apple-mobile-web-app-*。manifest へのリンクは置かない。新しいアプリに専用 sw.js は置かない（既存アプリの <slug>/sw.js・<slug>/manifest.webmanifest は古い登録を消す廃止用なので消さない）。
- ダークモード対応。アイコンは基調色の正方形＋白い円リング＋白い漢字1文字（icon-192.png・icon-512.png・apple-touch-icon.png〈180〉）。
- 共通部品は既存アプリから流用し、アプリごとに作らない。
  - 入力クリア：wc-clear:start〜wc-clear:end のコメントで囲まれたブロック（</body> 直前）。変えるのはブロック内の KEYS（消す localStorage キー）だけ。家族用の study には入れない。
  - 結果の固定表示：blocks/wc-sum.html を </body> の前、wc-clear の前に貼る（SRC と HOST だけ書き換え）。
  - 患者プロファイル：../profile.js を defer で読み込み、data-wp 属性で連動（値と API は profile.js 冒頭と README「共通基盤」）。年齢・性別・体重・腎・肝・妊娠授乳・抗血栓はアプリ内で聞き直さない。
  - QR：../share.js を defer で読み込む（body の閉じタグ直前、profile.js の後）。
  - 上端の帯：../bar.js を defer で読み込む（share.js の後の1行だけ）。「‹ 一覧」・QR・入力クリアを1本の帯に並べ、場面タブ（role="tab"）の戻る操作も受け持つ。アプリ側で一覧リンクや戻る処理を作らない。service worker 登録部分に更新の知らせは置かない（知らせは一覧だけ）。
  - カルテ用コピー：../karte-copy.js（WardCopy.copy／bind／build。プレーンテキスト化・記号の置き換え・Windows は CRLF・コピーできない端末では選択済みの欄）を本体スクリプトより前で読み込み、結論の近くに「カルテ用にコピー」ボタンを置く（使い方は karte-copy.js 冒頭と README）。アプリごとにコピー部品を作らない。
  - 検査値の貼り付け：../lab-import.js（WardLab。Ubie テンプレート 23 の ward-v1 形式を読む。院内版だけ表示、貼った文字は保存しない）。アプリごとに読み取り部品を作らない。
- 版表示 verN_YYYY-MM-DDx と「最新版に更新」ボタンを総論・出典タブに置く。
- 更新内容の1行：<title> の直後に <script type="application/json" id="wc-log">[["verN_YYYY-MM-DDx","変更点1行"],…]</script>（新しい順、先頭＝APP_VER）。版を上げたら先頭に1件足す（表示は ../scene.js。bar.js が読み込むのでアプリ側に読み込みは書かない）。
- 前回の続きから開く・検索からの移動（#wq=）は scene.js が場面タブ（role="tab"）で行う。場面の切り替えは role="tab"・aria-selected で表す。
- service worker は ../sw.js を scope "../" で、https・localhost のときだけ（claude.ai 上では登録しない）、try/catch で登録する。登録部分は既存アプリ（例：ans）から流用する。
- claude.ai 専用機能（写真の読み取りなど）は window.claude がなければ隠す。

## 4. 使いやすさ
- 最初の画面は、入力なしでも役立つ早見表か、場面の選択。
- 最初の質問は3〜5問。答えを変えない項目は「詳しく」に畳む。チェックの既定は「なし」。
- 数値は区分ボタンにする（計算に要るときだけ数値）。
- 結論は上部に固定し、入力のたびに更新する。カルテ用コピーは結論の近くに置く。

## 5. 組み込みと公開
- 全体で1つのPWA。新しいアプリは、<slug>/ に index.html とアイコン3つ → 入口 index.html の分類に1行（li の data-kw）→ manifest.webmanifest の shortcuts → sw.js の APPS → README.md の構成の順に足す。取り込みが必要なアプリ（暗号化データなど）は入口スクリプトの SETUP にも1件足す。mac/ は入口から一覧を作るので更新不要（mac/ は DXナビ〈dx-apps〉の入口も読んで並べる。sw.js は ward-apps の外のパスに手を出さない）。
- 家族用のアプリ（study）は入口の一覧と manifest の shortcuts に載せない（2026-12-16〜。Mac版の一覧も入口から作るので出ない）。sw.js の APPS には残し、URL直打ち・ホーム画面のアイコンから開けるようにしておく。
- アプリを直したら、必ず直下の sw.js の VERSION（ward-YYYY-MM-DDx）を上げる。
- 場面名・見出し・薬を足したり変えたりしたら、node tools/search_index.js <slug> で中身検索の索引（search-index.json）を作り直す。
- アイコン（icon-192.png・icon-512.png・apple-touch-icon.png）を差し替えたら、VERSION に加えて sw.js の ICON_REV も上げる（上げないと更新時に前の版のアイコンを写して使う）。
- 共通ファイル（入口 index.html・manifest.webmanifest・sw.js・README.md・profile.js・share.js・bar.js・blocks/wc-sum.html・tools/karte.py）は、書く直前に main の最新を取り直し、必要な行だけ足す。別のセッションが同時に直していることが多い。
- 公開の前に python3 tools/link_check.py（アプリ間リンクの先と名前、wc-log）を回し、エラーを0にする。
- 公開は main への push。反映後に公開版の表示と sw.js の版を確かめる。

## 6. カルテ端末版（毎回同時に作る）
- どのアプリも、直したら院内共有フォルダ用の単体HTMLを同じ版で作る：python3 tools/karte.py <slug> <出力先>（出力は版を付けない決まった名前 <title>.html〈2026-12-14〜。改訂しても名前が変わらず、院内では上書きするだけでリンクを直さずに済む。従来の <title>_<APP_VER>.html は --ver〉、出力先の既定は ./karte-dist）。版は画面の版表示（APP_VER）で確かめる。<title> を変えるとファイル名が変わるので、変えるときは --all で全アプリを作り直す。手で別に直さない。カルテ端末だけの処理は <slug>/src/karte_hook.py の hook(html, app) に書く（例：byomei）。外部ファイルを読む箇所は karte.py が警告するので、一緒に持ち込むか、その機能を使わない。
- 広い画面の左右2列（bar.js 後半、data-wide="side"）は、karte.py がその部分だけをカルテ端末版に内蔵し、条件を「幅700px以上（マウスでも）」に置き換える（各アプリの同じ @media も置き換える）。bar.js の2列の条件や冒頭の注記を変えるときは karte.py の WIDE_MQ・WIDE_START も合わせる（WIDE_MQ の文字列は bar.js に1回だけ）。Mac版（mac/、html の data-ward-mac）の枠の中で開いたアプリも、bar.js が枠の幅700px以上（マウスでも）で2列にし、アプリ独自の pointer:coarse 付き @media も同じ条件に読み替える。Mac版の枠の中とカルテ端末版（file://）では、2列のときアプリの幅の上限 1160px を外して窓いっぱいに広げる（html に wb-roomy。公開版を直接開いたときは 1160px のまま）。
- file:// で開き、pageerror がないこと、主な機能が動くこと、横長の画面で崩れないことを確かめる。
- 院内申請（USB持ち込み）：院内申請の手順はリポジトリの外の指示書に書く。
- 院内の情報を含むアプリ（院内内線 ext など）は、カルテ端末版でも平文にしない（暗号化データ方式のまま）。ext は 2026-12-16 から鍵ファイル方式（ext-key.json）も使える。鍵ファイルはリポジトリ・院内申請の一式に入れない。外注検査 lab は 2026-12-16 本人の決定でパスなし（データを index.html に平文で埋め込み、lab/data.enc は削除済み。公開ページの内容だけで院内の情報は入れない）。家族用のアプリ（study）はカルテ端末版を作らない。
- 権利のある尺度の設問文（score）は、公開版は暗号文だけ（score/tools/scoretext.py で埋め込む）、カルテ端末版は SCORE_QTEXT=<リポジトリ外の平文.json> または SCORE_PASS で karte.py を回して平文で内蔵する（score/src/karte_hook.py）。平文 JSON・平文入りの出力・パスフレーズはコミットしない（手順は README「score について」）。設問文は本人が正式な用紙から雛形（score/src/qtext-template_4.json：MMSE・MoCA-J・PDQ-8・ESS・PDSS-2）をリポジトリの外で埋め、本人の Mac で `SCORE_PASS='…' python3 score/tools/scoretext.py encrypt <埋めた.json>` で暗号化して埋め込む。Claude は設問文をネットから探して写さない・雛形に本文を入れない・パスフレーズを求めない。2026-12-16 から公開版の暗号化は鍵ファイル方式（SCORE_KEYFILE、score-key.json）が既定。鍵ファイルはコミットしない。

## 7. 確認
- python3 -m http.server で配信し、Playwright で確かめる：共通 sw.js が制御している、入力→オフライン→再読み込みで値が残る、主な判定が正しい、pageerror がない、入力クリアが動く、claude.ai 専用機能が隠れる、プロファイルが連動する、幅390pxのスクリーンショット。
- 実機（iPhone・Galaxy）や機内モードで確かめていないときは、報告にそう書く。

## 8. 報告
- 直したこと → 確かめたこと → 確認してほしい点（医学的な内容、未照合の数値、提案だけにしたこと）→ 公開URLとカルテ端末版のファイル名・版、の順に短く書く。
