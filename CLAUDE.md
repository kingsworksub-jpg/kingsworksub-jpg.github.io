# Studio Notes ブログ — プロジェクトメモ

**このブログの本質は特定ジャンル(音響機材等)への特化ではなく、「指定されたキーワード/ジャンルについて海外ソースを中心に調べ倒し、日本語記事に仕上げる」という汎用の記事生成ルーティンである**(2026-09-16、ユーザー確認済み)。音響機材・DTM・音楽制作ソフトは最初にこのルーティンを実行した結果できた柱であって、テーマそのものを音楽に縛る必要はない。今後は「あらゆるジャンル」を対象にしうる前提で動くこと。カテゴリ分類は記事の実態に合わせて事後的・柔軟に見直すもので、最初から固定しない。

## プラットフォーム別コンテンツ戦略

本ブログは4つのプラットフォームで構成されたエコシステムを運用します。

- **GitHub Pages** (`kingsworksub-jpg.github.io`): 技術・理論記事のストックハブ。
- **はてなブログ** (`kinbro.hatenablog.com`): **レビュー・比較・実用ガイド**の検索（SEO）拡散ハブ。機材レビュー・音楽アルバム評・ファッション実用レビューに最適です。
- **Ameba** (`ameblo.jp/sfd0501/`): ドリンク・酒の科学とレシピ、写真＋短文の日記。
- **note** (`note.com/shining_finger01`): **カルチャー・美学・ライフスタイル**によるブランド・ファン化ハブ。ウイスキー・ファッション文化・制作裏話に適しています。

**配信モデル（2026-11-28 変更、新規記事から適用）**: 各記事はローカルの `content/posts/<slug>.md` に生成し、
frontmatter の `platforms`（配信先の集合。例 `["github", "hatena"]`）と `canonical_platform`（X投稿・相互リンク・
他媒体の「元記事」に使う正規の投稿先）で個別に振り分けます。GitHub Pages は全記事の本陣ではなく、
`platforms` に `github` が入った記事だけを公開する**1配信先**です。既存記事（約308件）は従来どおり
`platforms` 未指定＝GitHub 公開の legacy 扱いで維持します。自動投稿は1日6枠で、時間帯ごとに記事の性格を
固定したタイムテーブルで動きます（詳細は「自動投稿パイプライン」節参照）。

Hugo (PaperModテーマ) + GitHub Pages + GitHub Actions で構築した静的サイト。

- 公開URL: https://kingsworksub-jpg.github.io/
- リポジトリ: https://github.com/kingsworksub-jpg/kingsworksub-jpg.github.io
- ローカルパス: `C:\Users\norio\my-github-blog`

## 基本ルーティン(記事生成プロセス)

**記事生成モデルの方針(2026-09-24 → 2026-10-01 → 2026-10-02 → 2026-11-15 → 2026-11-18 → 2026-11-18 4段化 改訂、ユーザー指示)**: blog 系・X 系の**すべての LLM 処理を4段モデルチェーン**にする（トークン制限・レート制限で1モデルが失敗しても自動で次のモデルへ移る）。チェーン定義は `scripts/model_chains.py` に集約した。
- 投稿オーケストレーション: `google/gemini-3.5-flash#high` → `google/gemini-3.5-flash-lite` → `opencode/deepseek-v4.1-flash-free` → `opencode/longcat-2.5-free`
- ネタ会議・補充: `opencode/big-pickle` → `google/gemini-3.5-flash-lite` → `google/gemini-3.5-flash#high` → `opencode/deepseek-v4.1-flash-free`
- リサーチ: `google/gemini-3.5-flash-lite` → `google/gemini-3.5-flash#high` → `opencode/deepseek-v4.1-flash-free` → `opencode/longcat-2.5-free`
- 記事本文・X投稿文: `google/gemini-4-hydrogen` → `google/gemini-3-flash-preview` → `opencode/iceman-free` → `google/gemini-3.5-flash-lite`
- X系（返信・お礼DM・フォロー中リプライ）: 既存の `x_llm.py` 4段チェーンを維持。

2026-11-18 に投稿ジョブのオーケストレーション（claim・リサーチの指示と検収・検査・公開・画像の取得と目視確認）を Claude Code から opencode へ移行した。2026-10-01 に試した投稿の opencode big-pickle 日替わりは、2026-10-02 に big-pickle が担当した記事をすべて失敗した（日本語本文への中国語・韓国語・意味のない英字の混入、公開していないのに完了と報告）ため、**big-pickle はネタ会議の第1候補のみに限定し、記事本文・リサーチには使わない**。生成結果は `oc_generate.py` の検査（本文3500字以上・description 90〜140字・`##`3つ以上・figure・credit・Amazonタグ・X投稿280字）を通ったものだけを受け取り、その後に `validate_post.py` と画像の目視確認を通す。Claude Code とローカルの Ollama は自動投稿フローでは使わない。

新しい記事を作るときの標準フロー。ジャンル・キーワードはユーザーがその都度指定する。

1. **お題を受け取る**: ユーザーから「このキーワード/ジャンルで書いて」と指示が来る(例: 「ヘッドホンで」「サンプラーで」「ウイスキーで」)。ロードマップ(下記)に候補があればそこから拾ってもよいが、基本は都度指示待ち。
2. **リサーチ**: そのお題について、**最低15サイト以上**の情報源を横断して調べる。**海外(英語)サイトを優先的に含める**こと — 日本語ソースだけで済ませない。「5製品比較」形式(下記)にする場合は、対象ごとに `scripts/oc_research.py` を実行して1対象あたり8〜10サイト(合計50サイト以上)調べるのが実績のあるやり方。単発テーマ記事(比較形式でない)でも、15サイト以上は必ず確保する。
3. **事実確認**: リサーチ中に「trendingとして名指しされた対象が実在しない/旧バージョンだった」というケースが何度も発生している(Battery 5が未発売、Studio One→Fender Studio Pro改名、UR22C→URX22C改名、PS-LX310BT生産終了など)。挙げられた対象は鵜呑みにせず、現行かどうかを都度確認する。
4. **執筆（生成）**: `python scripts/oc_generate.py article --brief <brief.json> …` で opencode の4段チェーンに委任する（既定は `google/gemini-4-hydrogen` 開始（1モデル1リクエストの単発モード）。チェーンは `OC_GENERATE_MODEL_CHAIN` / `--models` で上書き、`OC_GENERATE_MODEL` / `--model` で第1候補のみ変更可。検査に通った最初のモデルを採用し、全段失敗時のみ手動再実行）。ブリーフの必須キー、再実行の上限、出力の確認方法は `scripts/scheduled/prompts/blog-post.md` の手順4。文体・禁止事項は下記「文体」セクションと `oc_generate.py` の `RULES` に反映済み。
   - 2026-11-28 以降、`RULES` の末尾には `data/blog-consulting/managed-prompts.json` の実効値から作った「自動調整された生成指示」が入る（ブログ別日次レポート→`x_deploy.py --auto-safe`→`x_verify.py --apply-rollbacks` の閉ループ）。LLMがプロンプト本文を自由に書き換えることはなく、allowlist ノブ（文字数下限/見出し数/CTA強弱/構成）だけが step 付きで変わる。設定は **プラットフォーム別**（github / hatena / ameba / note）に保持され、記事生成では `canonical_platform` の値だけを適用する。現在値は `python -c "import sys;sys.path.insert(0,'scripts');import blog_prompt_config;print({p: blog_prompt_config.get_all_rules(p) for p in blog_prompt_config.PROMPT_PLATFORMS})"` で確認可。
5. **カテゴリ付け**: 既存カテゴリ(`hugo.toml` の `[menu]`)に合うものがあればそれを使う。無理に既存カテゴリに押し込めず、既存カテゴリの延長で自然に追加できるなら新カテゴリを切ってよい(ウイスキーで前例あり)。記事が増えてきたら、カテゴリ構成全体を見直すタイミングを都度検討すること(固定的に考えない)。
6. **画像レイアウト(2026-09-23、ユーザー指示)**: 記事本文に写真や図を載せる場合は、**センター詰めの独立画像ではなく、文章が画像の周りを回り込む新聞・雑誌風のレイアウト**にする。実装は `<figure class="photo photo--left">`(画像が左、本文が右に回り込む)と `<figure class="photo photo--right">`(その逆)を使い分け、**同じ記事内では左右を交互に配置**して雑誌の見開きのようなリズムを作る。スタイルは `assets/css/extended/figures.css` で定義済み(画像の縦幅は`max-height: 420px`上限(2026-09-27改訂。当初は`100px`で画面上の画像が極端に小さかったため、新規記事にも同じルールを継承させること)・横幅`min(34%, 220px)`以下・キャプションは新聞カットライン風・見出しでフロート解除・スマホでは中央寄せに解除)。**回り込む本文の1行幅は10文字(=約180px)を下回らせない**こと。同セクション内で左右それぞれのフロート画像(左右に向かい合う2枚)が縦に重なると、その間の本文は `コンテンツ幅(720px)−画像幅×2−margin(48px)` に潰れるため、画像幅は220px以下に抑える(現行CSSの制約。将来コンテンツ幅を変えるときは、向かい合う2枚の間に最低180px残るよう画像幅上限を再計算すること)。段落は画像の周りで行が1〜2文字だけになったり、極端に短い行が飛び出したりしないよう、**文章量を見て段落の切れ目を調整する**(画像付きは本文量が多めの段落に置き、画像の直後で段落が終わらないよう前後の段落でバランスを取る)。`width`/`height`/`alt`/`loading="lazy"` と `<figcaption>`(写真の説明)・`<span class="credit">`(撮影・出典クレジット)は省略しない。はてなブログにはサイトCSSが効かないが、`scripts/extract-post-html.sh` が `scripts/hatena_figures.py` を通して figure にインラインの float を付けるので、**はてなでも回り込みが再現される(2026-10-01〜)**。note は float 非対応のため縦積み(既知の挙動でOK)。**figure の配置位置(2026-09-25、ユーザー指示・全面適用済み)**: float はブロック境界(直前の段落の下・`---`や見出しの前)に置くと横にテキストが流れない。**figure は必ずセクション見出し(`##`)の直後、そのセクションの本文段落の直前に置く**(見出し → figure → 段落 の順で、段落のテキストが必ず画像の横を回り込む)。figure の直後に見出し・`---`・画像のみ・30文字未満の短文を置かない(アイキャッチ直後のレーダーチャート等、意図的な画像連続はOK)。
7. **収益化リンク**: 該当する場合はAmazonアフィリエイトリンクを付与(下記「マネタイズ状況」参照)。Amazonに無ければ公式サイトへの通常リンクにする。
8. **公開**: `hugo --minify` でローカルビルド確認 → commit & push → GitHub Actionsのデプロイ完了を確認。
9. **ロードマップ更新**: 下記「ロードマップ」セクションのステータスを更新する(着手/公開済みに変更、次候補があれば追記)。

> **GA4計測(2026-09-24導入済み・同日ID調整)**: GitHub Pages は `layouts/partials/extend_head.html` 冒頭の gtag.js、測定ID `G-ZL0DCF6JXB`(`hugo.IsProduction` のときのみ出力)。はてなブログは 詳細設定→解析ツール→「Google アナリティクス 4 埋め込み」に測定ID `G-EBY0HM3HRM`(初回 `G-24HLBTRFJ7` → `G-ZL0DCF6JXB` → `G-EBY0HM3HRM` と同日中に変更)。いずれも**サイト全体の一度限り設定であり、記事ごとの投稿ルーティンに追加する必要はない**(注意: はてなのGTMは動的読み込みのため静的HTMLにIDは出ないが実ブラウザで読み込み確認済み)。

> **GA4計測の拡張(2026-11-28)**: `layouts/partials/extend_head.html` で `content_group`(予約語／カスタム側は `article_group`) と、`affiliate_click` / `internal_link_click` / `site_search` / `article_progress` / `article_read`(90%到達でキーイベント) / `outbound_click` を送信。カスタム定義は10個、データ保持14ヶ月。`scripts/google-automation.py` が定義・キーイベントを登録し、GSCは `sc-domain:` と URL-prefix を両方試してIMP最大のプロパティを採用、GA4は `hostName` 別内訳も保存する。**記事ごとの設定は不要**。ビルド後は `bash scripts/check-ga4-tags.sh public` でタグを検証する。

> **SEO運用ルール(2026-09-26 導入済み・全記事/未来記事に適用)**: 全ての記事の frontmatter に **`description:`(110〜120字・要旨)** と **`images: ["/images/og/<slug>.jpg"]`(1200x630 OG画像)** を必ず書く。自動生成なら `scripts/gen-descriptions.py` / `scripts/og-image-generator.py` を使用。タイトルはキーワードを先頭 30〜35文字に収める。robots はテーマの site override(`layouts/_partials/head.html`)により自動(記事=`index, follow` / タグ・カテゴリ・search・404=`noindex, follow`)、sitemap はタグ/カテゴリ/search が自動除外されている。**新規記事作成時も必ず description / images を付けること**。`hugo list published` で公開判定を確認可能(ビルド後の `public/posts/<slug>/index.html` が alias リダイレクトの可能性あり)。
>
> **SEO監査ルーティン(2026-09-26、`scripts/seo-audit.py` に統合)**: 記事投稿後の定期監査は `python scripts/seo-audit.py --check-links` で行う(下書除外・内部リンク網/孤立記事/巨大画像/破損外部リンク/未参照画像/薄い記事を自動レポート)。破損リンク判定は **HTTP 404/410 と接続失敗のみ**を対象にしている(Amazon・メーカー等のボット拒否 `403/405/429/407/503` と、JSゲートでボットに404を返す `tal-software.com` は誤判定のため除外済み。実ブラウザでは開ける)。**新規記事の外部リンクもこの判定基準で選ぶこと**。破損が出た場合は、公式サイトの正規URL(セクション遷移の有無等)を確認して直す。未参照画像も自動列挙される(`static/images` の全ファイルが記事・frontmatter・レイアウトのどこかで参照されていれば `(なし)` 理想)。
>
> **OG寸法の自動付与(2026-09-26、`scripts/og_dimensions.py`)**: 各記事の og:image 実寸(1200x630 等)を frontmatter の `ogImageWidth:`/`ogImageHeight:` に書き込む(冪等・72記事適用済み)。`layouts/partials/extend_head.html` がこれらを `og:image:width`/`og:image:height` メタとして出力する。**新規記事に og 画像を追加したら `python scripts/og_dimensions.py` を必ず実行してからビルドすること**。Article の JSON-LD(BlogPosting+BreadcrumbList)・OG(`og:title/type/url/image`)・Twitterカード(`summary_large_image`)・rel="canonical" は PaperMod テーマと extend_head で自動出力済みで、記事側での追加設定は不要(検証済み)。

> **Google Search Console 登録(2026-09-26 決定・手動1回・Google Cloud不要)**: インデックス登録は **Search Console で一度だけ手動登録**して運用する。手順: ①[Search Console](https://search.google.com/search-console) に `kingsworksub-jpg.github.io` を「ドメインプロパティ」または「URLプレフィックスプロパティ」で登録し、サイト所有者を認証(HTMLタグ / Google Analytics 等) ②「サイトマップ」欄に `sitemap.xml`(https://kingsworksub-jpg.github.io/sitemap.xml) を提出 ③以後は Google が自動クロールする。`sitemap.xml` はビルドで自動生成済み(タグ/カテゴリ/search/404 除外・robots.txt からも自動発見)。**Indexing API は使わない**: `scripts/indexing/notify_changed.py` / `.github/workflows/indexing.yml` は用意してあるが、GitHub Secret `GOOGLE_INDEXING_CREDENTIALS` を登録しない限り deploy 後に自動スキップで無害。将来使いたくなった時だけ Secret を登録すれば有効化される(要 Google Cloud。公式対応は求人/ライブ動画のみで、通常ブログ記事はエラー/無視される可能性あり)。

## ロードマップ

次に書く記事の候補と進捗を管理する場所。空欄・空リストで始めて、ユーザーからの指示や思いついたアイデアを都度ここに追記していく。新しいセッションはまずここを読んで、指示がなければユーザーに「次は何を書くか」を確認すること。

| キーワード/ジャンル | カテゴリ(想定) | ステータス | 備考 |
|---|---|---|---|
| (まだ候補なし) | | | |

**公開済み記事(参考)**:
- DAW / サンプラー / MIDIキーボード / オーディオI/O / アナログターンテーブル(音響機材・DTM系)
- スコッチウイスキー(音楽と無関係の初のジャンル拡張)
- コスパ重視の安ウイスキー10本+個別深掘り10本(2026-09-17、ウイスキージャンル第2弾)
- 炭酸飲料の個別深掘り(2026-09-18〜2026-09-26、26本。カテゴリ`drink`。【2026-09-27 廃止】)
- 酒器の個別深掘り(2026-09-19〜2026-09-21、17本。カテゴリ`sakeware`。【2026-09-27 廃止】)
- ジャズ/音楽の一般記事(2026-09-24〜、カテゴリ`music`。下記「自動継続タスク: テーマ記事の定期投稿」参照)

## 自動投稿パイプライン（2026-10-01 全面改修 → 2026-10-08 タイムテーブル改修、ユーザー指示）

**ネタは自動生成**し、カテゴリーをまんべんなく回す。実行は2段構え（ネタ会議 → 投稿）。1日の公開は**6記事まで**（手動投稿も含む）。
旧方式（`themes.txt` の14テーマを1時間ごとに消化、`theme-covered.json`、`blog-drink.md`）は2026-10-01に廃止。

**配信先は記事ごとに frontmatter で明示する**（2026-11-28 から、新規記事から適用）。
`python scripts/topic_plan.py claim` がスロットの `channel` を既定の1配信先として出力しますが、
キュー項目に `platforms` / `canonical_platform` があればそちらを優先します。GitHub は自動では追加しません。
カテゴリー→channel の対応は**スロットと記事性格のヒント**であり、配信先そのものではありません。
最新の対応は `category-plan.json` を正とする(下記は目安)。
  2026-11-25のカテゴリ親和性見直しで、`category-plan.json` に `angle`（カテゴリ既定の切り口）/
  `amazon_genre`（Amazon商品ジャンルのヒント）/`series`（はてなシリーズの**ソフト**ヒント、+2点）の3列を追加した。
  `series` は `scripts/hatena_series.py` の内容スコアリングを上書きせず、同点に近いときだけ効く参考値。
- `channel: github` のスロット → `platforms: ["github"]` が既定。`lab` / `notes` は weight 0（手動用）で自動投稿では選ばれない。
  `tech` / `dev` も検証・構築ログとして github 向け。
- `channel: hatena` のスロット → `platforms: ["hatena"]` が既定。はてなブログ API で全文投稿
  （`software` / `setup` / `gear` / `drink-lab` / `drink-tools` / `pc` / `net`）。商品比較・分析を担当。
- `channel: ameba` のスロット → `platforms: ["ameba"]` が既定。Ameba ブログへ全文転載
  （`drink` / `drink-recipe` / `drink-hack` / `whisky` / `sakeware`）。写真＋短文の日記を担当。
  `scripts/post-to-ameba.py` で Playwright 自動化。アカウントログインは `data/ameba_user_data/`(gitignore対象)に保存）。
- `channel: note` のスロット → `platforms: ["note"]` が既定。背景と構造の読み解きを担当
  （`jazz` / `music` / `essay` / `film` / `book` / `interior` / `learning` / `misc` / `anime` / `fashion`）。
  - **記事は他のチャンネルと同じく `content/posts/<slug>.md` に置く**（`content/note-only/` は 2026-11-17 廃止）。
  - **無料記事**: note に全文を掲載する。GitHub も選ぶ場合は GitHub にも全文を掲載する。
  - **有料記事**: 基本は `platforms: ["note"]` で note 側を正本とし、GitHub 出しは行わない。
    GitHub にも無料部分を出す場合は `platforms: ["github", "note"]` とし、note 側で有料ラインを確定させてから
    `note_sync.py apply` で GitHub 版を**無料部分＋「続きは note で読む」CTA**に書き換える。
    全文は `scripts/note-full/<slug>.md` へ退避する（GitHub が配信先でない場合は退避不要）。
  - 有料/無料の判定と有料部分の境界は **note 側の API（`price` / `separator` / `body`）を正**とする。
    記事側の推測・手書きマーカーを正にしない（有料部分の漏洩防止）。
  - 投稿後の同期・検査:
    `python scripts/note_sync.py sync` →（GitHub も選ぶ有料記事のみ）`python scripts/note_sync.py apply --slug <slug>` → `python scripts/note_sync.py check`
    （GitHub 非選択記事では `apply` / `check` は自動スキップされる）。
  - **有料ラインの設定だけは note エディタで手動**（note に公開 API が無いため）。`convert-to-note.py` が下書きの
    `# 公開設定` に、有料ラインを置く見出しと価格を出力する。
  - 投稿は `scripts/post-to-note.py` で Playwright 自動化。アカウントログインは `data/note_user_data/`(gitignore対象)に保存。
  - **X (Twitter) への投稿も行う**（2026-11-06追加） — canonical_platform の実URLを使う（note 正本なら note のURL）。
  - クロスリンク（「関連記事」ブロック）は今回実際に公開した配信先以外へのリンクのみ（「本陣」は固定ではない）。
  - カテゴリー: `jazz` / `music` / `fashion` / `essay` / `film` / `book` / `interior` / `anime`。
  `film`=映画・映像、`book`=読書・文学、`interior`=住まい・インテリア、`anime`=アニメ・映像は追加。

### 1日6枠のプラットフォーム配分（2026-10-08 改修 → 2026-10-22 調整）

投稿スロットは6枠。固定4枠（07:30 github / 12:00 hatena / 17:30 ameba / 21:30 note）に加え、20:00 と 23:00 は
偶数日と奇数日でチャンネルを入れ替える（偶数日: 20:00 ameba・23:00 note / 奇数日: 20:00 hatena・23:00 github）。
2日周期で4チャンネルが均等になる。定義は `scripts/topic_plan.py` の `SLOTS_FIXED` / `SLOTS_SWAP_EVEN_DAY` /
`SLOTS_SWAP_ODD_DAY`（`topic_plan.py slot` で現在時刻に最も近いスロットを取得できる。**作業前に必ずこのコマンドで確認すること**）。
`claim()` は**スロットと同じチャンネルの承認済みネタだけ**を選ぶ（他チャンネルへのフォールバックなし）。キューの該当チャンネルが
尽きた場合は `claim` が `{"empty": true}` を返し、投稿ジョブがその場で同じチャンネルのネタを1件補充する。カテゴリー単位の
均等配分(`allocate`/`priorities`)はチャンネル内で機能する。`claim` の出力には `channel` に加えて
`platforms` / `canonical_platform` が含まれ、投稿ジョブはこれをブリーフへそのまま渡す。
**スロットの `channel` は記事の性格ヒントであり、配信先の強制ではない**（手動で `platforms` を上書きできる）。

### 1日6投稿タイムテーブル

| 順序 | 時刻 | 想定読者行動 | チャンネル | 優先する記事の性格 |
|---|---|---|---|---|
| 1本目 | 07:30 | 朝の通勤・始業前 | github | 検証メモ・個人備忘録（lab / notes） |
| 2本目 | 12:00 | 昼休み | hatena | テック・ソフト・制作環境（tech / software / setup） |
| 3本目 | 17:30 | 退勤・帰宅移動 | ameba | 機材レビュー・学習体験談（gear / learning） |
| 4本目 | 20:00 | 夕食後 | ameba / hatena（隔日） | ファッション・飲料 / テック・ソフト・制作環境 |
| 5本目 | 21:30 | 【最大ピーク】在宅リラックス | note | ウイスキー・音楽・酒器（whisky / music / sakeware） |
| 6本目 | 23:00 | 就寝前 | note / github（隔日） | カルチャーエッセイ / 検証メモ・備忘録 |

**CV（回遊・収益）誘導**: 記事の末尾に「関連記事・おすすめメディア」ブロックを入れるが、
**今回 `platforms` に含まれる配信先の行は入れない**。GitHub を選ばない記事では GitHub の行も入れず、
「本陣」を固定しない（その記事の `canonical_platform` が正本）。hatena だけに出した記事などは、
他プラットフォームのトップページへの予告リンクを1行足してよい。
各記事の frontmatter には、どのスロットで書かれたかを示す `scheduled_time: "<スロットのtime>"`（例 `"20:00"`）を付ける。詳細は
`scripts/scheduled/prompts/blog-post.md` の手順1・2・7。

- **タスク**（`scripts/scheduled/register-tasks.ps1`、3つとも `run-claude-task.ps1` の同じロックで直列化）
  - `blog-automation-task`: 投稿。毎日 07:30 / 12:00 / 17:30 / 20:00 / 21:30 / 23:00 の6回（固定時刻＋隔日入替、上記タイムテーブル）。指示文 `scripts/scheduled/prompts/blog-post.md`。`-Model` は `google/gemini-3.5-flash#high`、`-FallbackModels` は gemini-lite / deepseek-free / longcat-free。
  - `blog-topic-planning`: ネタ会議。毎週日曜 03:00。承認済みを64件まで補充。指示文 `topic-planning.md`（Mode: weekly）。`-Model` は `opencode/big-pickle`、`-FallbackModels` は gemini-lite / gemini-high / deepseek-free。
  - `blog-topic-topup`: 毎日 04:00。承認済みが16件未満のときだけ64件まで補充（Mode: topup）。モデルチェーンはネタ会議と同じ。
- **実行エンジン（2026-11-18 改訂、同日4段化）**: 3つとも Claude Code を起動せず、`run-claude-task.ps1`（ファイル名は互換維持）が `-Model`（第1候補）＋`-FallbackModels`（セミコロン区切りの第2〜4候補）を受け取り、`opencode run --agent build --auto --archived` をステージ順に実行する。失敗ステージの後は `topic_plan.py recover` で後片付けしてから次のモデルへ進み、`finished`（意図的な reject / 日次上限）は再試行しない。試行ログは `scripts/scheduled/logs/` に残る。
  **投稿の生成・リサーチ・X投稿文の修正**はジョブから `oc_generate.py` / `oc_research.py` を呼び、それぞれが4段チェーンを自動で回す（`oc_generate.py` は既定で単発モード `--agent plan --auto --archived --standalone`、`--mode agentic` で `--agent build`）。タスク登録は `register-tasks.ps1` を再実行して反映する（再登録後 `blog-ppp-reconcile` を再有効化すること）。
- **Web 検索の担当（2026-10-05 → 2026-11-15 → 2026-11-16 改訂、ユーザー指示）**:
  - **投稿（blog-post）**: リサーチは `python scripts/oc_research.py` に任せる。メインの投稿ジョブ（`google/gemini-3.5-flash#high`）は WebSearch / WebFetch を直接呼ばない。
    `oc_research.py` は exit code・空出力・JSON解析・facts/source数・URL到達・言語混入を検査し、失敗したら自動的に次のモデルへ切り替える（4Attempts、`--retries 3` が既定）。`--model` は単一モデル固定用（狭い深掘り）で、通常は指定しない。実行ログは `scripts/scheduled/logs/oc-research.log`。
  - **ネタ会議（topic-planning / topic-topup）**: 会議自体が opencode で動く（第1候補 `big-pickle`、失敗時は gemini-lite / gemini-high / deepseek-free へ自動切替）ので、Web 検索はそのエージェント自身の websearch / webfetch を使う（外部の調査ツールは使わない）。
  - 調査量は**5サイト以上**（旧10サイト）。投稿の調査は読み取り専用で、ファイル・画像・ASIN には触らせない（2026-10-03 の Haiku による画像偽造事故の再発防止）。
  - 指示文は `prompts/blog-post.md` の「3. リサーチ」と `prompts/topic-planning.md`、実装は `scripts/oc_research.py`。
- **失敗した回の後片付け（2026-10-02）**: 投稿の回で記事が増えず、かつ 失敗／時間切れ／ネタを投稿中のまま放置／失敗を記録 のいずれかなら、
  `run-claude-task.ps1` が `topic_plan.py recover` を実行する（その回の push されていない commit・書きかけの記事と画像を取り消し、投稿中のネタを失敗としてキューに戻す）。
  連続失敗で止まったときは、原因に対処してから `topic_plan.py health-reset --reason ...` で解除する。指定のネタを優先したいときは queue の項目に `"pinned": true`。
  起動スクリプト（.ps1）は **ASCII のみ**にすること（PowerShell 5.1 が BOM なし UTF-8 を ANSI として読み、日本語で構文エラーになる）。
- **品質の安全装置**: 新しい記事は `scripts/validate_post.py <slug>` に通ったものだけ公開する（本文の長さ、簡体字や他言語の混入、
  禁止表現・廃止したタイトルの型、仮画像〔15KB未満〕、クレジット、未来日付、OGP、アソシエイトタグ、チャンネル未設定）。
  さらに `.git/hooks/pre-push`（原本 `scripts/hooks/pre-push`）が、push に含まれる**新規追加の記事**を同じ検査にかけ、NG なら push を止める。
  チャンネルが `github` の記事のはてな・note への転載はブロックする。
  連続3回失敗すると投稿ジョブは自動で止まる（`topic_plan.py health`）。
- **画像の偽造事故と対策（2026-10-03）**: 対話セッションで `/model haiku` に切り替えた影響で、`--model` を指定していなかった自動投稿3本
  （islay-malt / condenser-mic / audacity-4）が Haiku で動き、本物の画像の代わりに格子模様・白紙・乱数データ・グラデーションの「画像」と
  ダミーのレーダーチャート、存在しない ASIN を作って公開した（検査は 15KB 以上かどうかしか見ていなかった）。対策:
  - `run-claude-task.ps1` は常に `-Model` と `-FallbackModels` を渡す（会話中の `/model` に左右されない）。第1候補は投稿が `google/gemini-3.5-flash#high`、ネタ会議・補充が `opencode/big-pickle`。big-pickle はネタ会議のみで本文生成には使わない。
  - 画像は必ず `scripts/fetch_image.py <slug> <dest> <Commonsのファイル名|URL>` で取得する。出典が `scripts/image-sources/<slug>.json` に残り、
    `validate_post.py` が出典から取り直して知覚ハッシュで照合する。デコード不可・小さい・色数が少ない・質感が無い画像、
    radar-chart.awk 以外の SVG、figure の使い回し、Amazon 記事で画像がアソシエイトリンクで包まれていない場合も NG。
  - 公開後は `python scripts/check_live_page.py <slug>` で実ブラウザ（Playwright）表示を確認する（全画像の表示・figure のリンク・全ページのスクリーンショット）。
  - ASIN は Amazon で実在を確かめる（存在しない ASIN は「ページが見つかりません」になる）。
- **管理スクリプト** `scripts/topic_plan.py`: status / allocate / today-count / engine / slot / similar / add / claim / complete / fail / reject /
  sync-skips / images / news / calendar / matrix / gaps / health / bootstrap（使い方は冒頭の docstring）。`slot` が現在時刻に最も近い
  スロット（時刻・チャンネル・優先条件）を返す。
- **データ**: `scripts/topics-queue.json`（キュー。status = approved / in_progress / published / failed / rejected / hold / deleted）、
  `scripts/topic-log.json`（全履歴。既存記事も登録済み）、`scripts/category-plan.json`（カテゴリーと重み。channel: github/hatena/ameba/note を含む。均等）、
  `scripts/topic-sources.json`（カテゴリー別RSS）、`scripts/topic-calendar.json`（月ごとの季節ネタ）、`scripts/topic-matrix.json`（定番テーマの軸）、
  `scripts/pipeline-status.json`（アプリ表示用の状態。実行中のジョブ・直近の実行結果も含む）。
- **配分**: 直近60本に占める割合と目標（均等）の差＋最後の投稿からの日数で優先度を出し、1件ずつ再計算しながら配る。同じカテゴリーは連続させない。
  チャンネル別の配分比率は category-plan.json の weight フィールドで調整可能。
- **採点**: 重複25／事実確認20／画像20／季節15／検索需要10／Amazon10。60点未満は不採用。画像（ライセンス確認済み2件以上）が無いネタは不採用。
  製品中心でなくてよい（Amazon は加点のみ）。
- **新カテゴリー**: 既存に合わない有力候補が3件以上出るときだけ、週1つまで作ってよい（category-plan.json・hugo.toml・layouts/index.html を更新）。
- **持ち込みネタ**: `scripts/themes.txt` に1行書くと、次のネタ会議で最優先で採用される（取り込んだ行は削除される）。
- **Android アプリ「ブログのネタ」**（`android/topics-app/`、Kotlin + Compose）: キューと状態を GitHub API で表示。ネタを削除すると
  `scripts/topic-skips/<id>.json` を作成し、パイプラインは `sync-skips`（claim 時にも自動実行）で `deleted` にしてスキップする。
  APK は GitHub Actions（`.github/workflows/topics-app.yml`）がビルドし、Release `topics-app-latest` に置く。署名鍵は Secrets
  （`TOPICS_KEYSTORE_*`）と `.secrets/topics-app.jks`（git管理外の控え）。削除には fine-grained トークン（Contents 読み書き）をアプリに入力する。
  `hugo.yml` はアプリ・スキップファイルだけの push ではデプロイしない。
  - **アプリからのネタ追加**（2026-10-01）: 右下の＋でテーマ（必須）・カテゴリー（おまかせ可）・メモを入力すると `scripts/topic-requests/<日時>.json` を作成。
    `topic_plan.py ingest-requests`（`claim` 時にも自動実行）がキューに `source_of_idea: "user"`・`needs_research: true` で取り込み、**次の投稿で最優先**。
    情報源・画像・キーワードは投稿ジョブが執筆時に集める。カテゴリーが空なら投稿ジョブが決め、`complete --category` で記録する。
  - **アプリの自己更新**（2026-10-01）: メニュー「アプリを更新」。Release `topics-app-latest` の `version.json`（versionCode = ビルド番号）と
    インストール済みの versionCode を比べ、新しければ APK をダウンロードしてインストール画面を開く（起動時にも確認してバナー表示）。
    同じ署名鍵で署名しているので上書き更新できる。初回のみ「このアプリからのインストールを許可」が必要。
    **バグ修正（2026-10-15）**: `GitHubRepo.latestRelease()` が非200応答（レート制限403等）を「リリースなし」と区別せず
    `null` を返していたため、確認が失敗しているだけなのに「最新版です」と誤表示することがあった。404以外は例外を投げるよう修正し、
    トークン未設定時のポーリング間隔も180秒(実際は約120req/時でGitHubの未認証上限60req/時を超過していた)→600秒に変更した。
  - **実行状況の自動同期**（2026-10-02）: `run-claude-task.ps1` がジョブの開始時と終了時に `topic_plan.py run-status` で
    `pipeline-status.json` の `current_job` / `last_run` / `recent_runs` を更新して push する（モデルが起動に失敗しても記録される）。
    アプリは開いた時・前面に戻った時・表示中は1分ごと（トークン未設定なら3分ごと）に読み直し、「実行中」「前回の実行（完了／失敗／時間切れ）」を表示する。
  - **PPP（投稿先プラットフォーム）編集（2026-10-15、2026-11-28 モデル変更）**: メニュー「公開済み記事」で、公開済み記事ごとに
    投稿先（github/hatena/ameba/note）を個別に編集できる。保存すると `scripts/ppp-requests/<slug>-<日時>.json` を作成する
    （topic-requests/topic-skipsと同じファイルドロップ方式）。
    - **実処理は `scripts/platform_sync.py reconcile`**（Claude Codeは介さない。決定的な差分適用＋既存スクリプト呼び出し＋
      1操作ごとのコミットという機械的な作業にLLMエージェントを挟む必要がない、という判断）。現在の状態は
      `scripts/post-platforms.json`（slugごとに `platforms`/`hatena_entry`/`note_key`/`ameba_entry` を保持）に記録される。
      初期投入は `platform_sync.py backfill`（2026-10-15に実行済み、`topic-log.json` の published エントリから復元。
      **既存記事の `ameba_entry` は元々どこにも記録されていなかったため null のまま** — このブログ記事のAmeba投稿を
      PPPで外したい場合は、CLAUDE.md下記のAmeba公開URL一覧から entry_id を調べて `post-platforms.json` に手動で埋める必要がある）。
    - **新規記事（frontmatter に `platforms` がある記事）では GitHub Pages も対等な1配信先**。任意のサブセットを選べ、
      github を外すと Hugo デプロイからだけ除外され、ローカルの Markdown は他媒体のレンダリング元として残る。
      github を追加すると frontmatter が更新され、次回デプロイで公開される。
    - **legacy 記事（約308件の既存記事）は旧来の不変条件を維持**: GitHub は単独では外せず、github を外すリクエストは
      「全プラットフォームからの削除」に正規化される。空スラッグへの復元も自動対象外（要手動対応としてフラグされる）。
    - **はてな削除**: `scripts/delete-hatena-post.sh`（AtomPub DELETE、`scripts/hatena_api.py` のヘルパー使用）。削除後に
      GETで404確認してから成功とする。
     - **note/Ameba削除（2026-11-24 実機検証済み）**: `post-to-note.py --delete-key <key> --expect-title "<タイトル>"`
       と `post-to-ameba.py --delete-entry <id> --expect-title "<タイトル>"` で削除できる。
       どちらも「一覧の行タイトルが `--expect-title` と一致」して初めて削除ボタンを押し、
       削除後は API（note）/ 公開URL 404（Ameba）で検証する。空タイトルの Ameba 下書きは
       `--expect-title ''` を明示する（`--expect-title` 未指定は誤操作防止でエラー）。
       note の削除は **エディタの「その他」ではなく `https://note.com/notes` の行メニュー（`…` → 削除 → 削除する）**。
       エディタの「削除」ボタンは画像ツールバーの削除なので絶対に押さないこと。
       `post-to-note.py` の削除は published / draft 両方に対応するが、`status: ""` の未保存シェルは
       一覧にも出ず API 削除も 422 になるため、作らないこと（新規エディタを開かなければ発生しない）。
    - **重複・記録漏れの監査/修整(2026-11-24)**: `python scripts/audit-platform-duplicates.py --out data/duplicate-audit.json`
      が note/Ameba の同名重複・下書き・`post-platforms.json` の未記録/古いIDを読み取り専用で検出する。
      `python scripts/repair-platform-state.py --audit data/duplicate-audit.json`（`--apply` で反映、既定dry-run）が
      外部の実IDに合わせて記録を直す。**削除は行わない**。PPPの add 処理も、IDが記録済みなら再投稿せず
      プラットフォーム記録だけを更新する(`has_recorded_id()`)。
    - **スケジュール**: `blog-ppp-reconcile` タスク（1時間おき、`scripts/scheduled/run-platform-sync.ps1` 経由、
      `run-claude-task.ps1` と同じミューテックス `Local\kingsworksub-blog-x-jobs` を共有するが Claude Code は起動しない）。
      **登録時は Disabled**（`register-tasks.ps1` を実行しても有効にはならない）。`Start-ScheduledTask -TaskName
      blog-ppp-reconcile` で数回クリーンに動くのを確認してから `Enable-ScheduledTask` で有効化する。
      **不具合(2026-11-05発覚)**: `register-tasks.ps1` の `RepetitionDuration` に `[TimeSpan]::MaxValue` を渡すと
      Task SchedulerのXMLスキーマが受け付けない長さ(`P99999999DT23H59M59S`)になり `Register-ScheduledTask` がエラー終了していた。
      このエラーは`$ErrorActionPreference = "Stop"`でスクリプト全体を止めるため、**このタスク自体がこれまで一度も実際には
      登録されていなかった**(上記の説明は意図のみで、実在を確認していなかった)。`New-TimeSpan -Days 3650`(10年)に変更して修正、
      実際に登録できることを確認済み。「無期限」を表現したいときに`[TimeSpan]::MaxValue`は使わないこと。
- **停止方法**: 「止めて」と言われたら `Disable-ScheduledTask -TaskName blog-automation-task`（ネタ会議は止めなくてよい）。
  カテゴリー単位で止めるなら category-plan.json の weight を 0 にする。PPP同期を止めるなら
  `Disable-ScheduledTask -TaskName blog-ppp-reconcile`。

## 自動継続タスク: 海外ジャズ記事のXポスト(2026-09-29 完全削除・再開せず)

ジャズ記事限定で個別にXへポストしていた旧タスク。Windowsタスクスケジューラの`KingsWork-X-Jazz`を`Unregister-ScheduledTask`で削除し、`scripts/x-autopost/`ディレクトリ全体(`poster.py`/`post_jazz_tweet.py`/`jazz-posted.json`等)も削除した。**この個別タスクは再開していない**。

ただし、これとは別物として、**ブログ記事公開に連動する汎用のX投稿は2026-11-04にユーザー指示で正式復活した**。下記「拡散投稿」表のXの行、および「X (Twitter) への投稿」節を参照。

## 拡散投稿(SNS/ブログサイトへの転載)

記事を公開するたびに、この表の「有効」な投稿先へ自動投稿する運用にする(2026-09-17〜検討開始)。SNSは記事へのリンク+一言、ブログサイトは記事本文そのものを転載する。**2026-09-27に廃止・2026-09-29に実装も削除したXへの自動投稿は、2026-11-04にユーザー指示で正式復活した**(下表のXの行、および下記「X (Twitter) への投稿」参照)。

| 媒体 | 投稿内容 | 自動化 | 必要な準備 | 状態 |
|---|---|---|---|---|
| X (Twitter) | 記事へのリンク+一言(キラーポスト文面) | **公式APIなし**(無料枠では投稿不可のため使わない)。`scripts/post-to-x.py` + Playwright で、note/amebaと同じ**Chromium永続プロファイルにログイン状態を保存し、投稿エディタへのキー入力だけ自動化する**方式(2026-11-04実装) | Xアカウントでの手動ログイン(`python scripts/post-to-x.py --login`、1回のみ) | **有効(2026-11-04、ユーザー指示で正式復活)** — 記事公開ごとに、ブログ本体へのリンク付きの短い紹介文を自動投稿する。下記「X (Twitter) への投稿」参照 |
| Threads | リンク+一言 | Threads API(Meta)で可能、無料 | Meta for Developersでアプリ作成、Threads/Instagramアカウント連携、アクセストークン取得(ユーザー本人が登録) | 未着手 |
| はてなブログ | 記事本文を転載(タイトル・本文・出典として元記事へのリンクを添える) | 公式AtomPub APIで可能(WSSE認証)。GitHub Actions連携の実装例も多数あり安定 | はてなID作成、対象のはてなブログ開設、ブログ詳細設定からAtomPub用APIキー取得 | **環境構築済み(2026-09-16)** — 下記参照 |
| Facebook Page | リンク+一言 | Graph APIで可能 | Facebook Page作成 + Meta for Developersでアプリ作成、アクセストークン取得 | 優先度低・保留 |
| note.com | 記事本文 | **公式APIなし(2026年時点でも非公開・時期未定)**。はてなブログと異なりAtomPubも無い。`scripts/post-to-note.py` + Playwright で **Chromium永続プロファイルにログイン状態を保存し、エディタへのキー入力だけ自動化する**(2026-09-28 実装・検証済み) | — | **有効(2026-09-28)** — はてなブログと同じく、記事公開ごとに自動投稿する。下記「note.com への投稿」参照 |
| Instagram | リンク+一言 | フィード投稿の本文にリンクを貼れない仕様のため、記事拡散用途にはそもそも不向き | — | **対象外** |

**セキュリティ上の注意**: このリポジトリ(`kingsworksub-jpg/kingsworksub-jpg.github.io`)は公開リポジトリ。APIキー・アクセストークンの類は**絶対にコード/コミットに直書きしない**。ローカル実行時は環境変数、GitHub Actionsで動かす場合はリポジトリの Encrypted Secrets を使うこと。

**進め方**: ユーザーが各媒体のアカウント作成・アプリ登録・トークン発行を行い、そのトークンをローカルの実行エージェント（opencode）に渡す→opencode側で投稿スクリプト(`scripts/post-to-*.sh` 想定、curlでAPI叩く)を作成・実行する分担。アカウント登録そのものは代行できない(本人確認・支払い情報・規約同意が必要なため)。

### X (Twitter) への投稿(2026-11-04 正式復活)

**経緯**: 2026-09-27に廃止・2026-09-29に実装も含めて完全削除していたが、2026-11-04にユーザー指示で正式復活した。
X公式APIは無料枠では投稿できないため使わない。note/amebaと同じ**Chromium永続プロファイル方式**(Playwright)で、
ブラウザ操作による投稿を行う。

- スクリプト: `scripts/post-to-x.py`。プロファイルは `data/x_user_data/`(gitignore対象、cookieが含まれる)。
- **ログイン初期化(1回のみ)**: `python scripts/post-to-x.py --login`。ブラウザが開くので手動でログインする。
- **投稿**: `python scripts/post-to-x.py --text-file <投稿文のファイル> --publish`。`--publish` を付けないとドライラン
  (入力まで行い投稿ボタンは押さない)。
- **投稿文はこのスクリプト自身は作らない**。生成時に `meta.json` の `x_post` として作られ、
  日本語本文100字前後＋改行＋`{{CANONICAL_URL}}`＋ハッシュタグ1〜2個（重み付き280字以内）になっている。
  公開後に `python scripts/distribution.py url <slug>` の出力へプレースホルダを差し替えて
  一時ファイルに保存し、このスクリプトに渡す（詳細は `scripts/scheduled/prompts/blog-post.md` 手順7-4）。
- **運用ルール**: すべての記事で、配信が終わった後にXへも投稿する。リンク先は記事の `canonical_platform` の実URL
  （GitHub 以外が正本なら note / hatena / ameba のURLをそのまま使う）。
  **X投稿が失敗してもブログ公開自体は失敗扱いにしない**(ログイン切れ・UI変更等はログに残すだけで次に進む。
  `topic_plan.py recover` の対象にはしない)。
- 公開済み記事ごとのX投稿URLを記録する専用の表は現時点では作っていない(はてな/noteのような全文転載ではなく、
  リンク付きの短い紹介ポストのため)。

**自分の投稿への返信に応答する機能(2026-11-05、ユーザー指示で追加)**:
- `post-to-x.py --check-replies` が `https://x.com/notifications/mentions` を開き、自分宛の通知のうち
  本文のあるツイート(いいね・フォロー等は除外)を自分自身の発言を除いてJSONで列挙する(状態は変更しない)。
  未処理かどうかは `data/x-replies-state.json`(`handled_ids`、gitignore対象の`data/`配下でgit管理外)で判定する。
- `--reply-to <tweet_id> --text-file <file> --publish` でそのツイートに実際に返信し、成功したら
  `handled_ids` に追加する(以後`--check-replies`に出てこなくなる)。`--skip <tweet_id>` は返信せずに
  既読扱いにするためのコマンド(スパム・荒らし等を無視する用途)。
- **返信文の生成は2026-11-18にGemini化した**(Claude Code は使わない)。`post-to-x.py --auto-replies` が
  `x_llm.py:generate_mention_replies()` で未処理の返信をまとめて `google/gemini-3.5-flash-lite`
  (opencode 無料枠、失敗時は longcat/iceman/flint にフォールバック)に投げ、返信文または `null`(スキップ判断)を
  得てそのまま返信/既読化まで行う。文体ルールは `scripts/scheduled/prompts/x-reply.md` と同じ内容を
  `x_llm.py:build_mention_prompt()` に移植済みで、旧プロンプトは参考用に残している。
  1回の実行で処理するのは最大5件(`--max` で変更可、スパム判定回避)。
  さらに2026-11-19以降は**1日5件の日次上限**(`X_MAX_AUTO_REPLIES_PER_DAY`)を持ち、
  上限に達するとその日は返信しない(`data/x-replies-state.json` の `daily_counts` で記録)。
- タスク名は `blog-x-reply-task` のまま、登録スクリプトは `scripts/schedule-x-tasks.ps1`、
  実行ファイルは `scripts/scheduled/run-x-reply.ps1`(00:15開始・45分おき)。旧 `run-claude-task.ps1 -Name x-reply`
  は使わない。`run-x-reply.ps1 -DryRun` なら生成と画面操作だけ行い、投稿も状態変更もしない。
  - **実機テスト(2026-11-05)**: `--check-replies` は実際のX上で動作確認済み(自分のアカウント `@100labjtvn` を正しく認識、
    未処理の返信を正しく列挙)。同日、実際に溜まっていた未返信8件のうち、宣伝・勧誘目的の3件を `--skip` で既読化し、
    残り5件に `--reply-to ... --publish` で実際に返信済み(すべて成功)。

**新規フォロワーへのフォローバック+お礼DM機能(2026-11-05、ユーザー指示で追加)**:
- `post-to-x.py --check-new-followers` が自分のフォロワーページ(`https://x.com/<自分のハンドル>/followers`)を
  開き、`[data-testid="UserCell"]` の行のうち「フォロー」ボタン(`data-testid` 末尾が `-follow`)が出ている
  =まだフォローバックしていないユーザーをJSONで列挙する。フォローバック済みかどうかの判定はXの実際の状態
  (ボタンの表示)そのものを使うため、返信機能と違って**専用の状態ファイルは無い**(フォローバックした瞬間に
  リストから自然に消える)。
- `--follow-back <handle> --publish` はフォローバックのみ、`--send-dm <handle> --text-file ... --publish` はDM送信のみ、
  `--welcome <handle> --text-file ... --publish` はフォローバック+お礼DM送信を一括実行する。
  **`--follow-back`/`--welcome` は `--publish` を付けないとドライラン**(フォローボタンを実際には押さない。
  2026-11-05、`--welcome`のドライランで実際にフォローしてしまうバグを発見・修正した)。
  DM送信は相手のDM受信設定が制限されていると失敗する(後述)が、これはエラーではなく
  「DMを送れないだけでフォローバックは成立している」状態として扱う。
- **DM暗号化パスコード(2026-11-05対応)**: Xの新しいメッセージ暗号化機能で、このアカウントは
  パスコード(ユーザーが設定した4桁PIN)がかかっている。DM関連ページを開くと `x.com/i/chat/pin/recovery`
  に飛ばされ、4つの数字入力欄(`<input type="text" inputmode="numeric" maxlength="1">`を4つ)が出る。
  `post-to-x.py` の `send_dm()` はこの画面を自動検知し、`.secrets/x.env`(gitignore対象、`.secrets/hatena.env`
  と同じ置き場所)の `X_DM_PASSCODE` を1桁ずつ `fill()` して自動解除する(`load_dm_passcode()` /
  `unlock_dm_passcode()`)。パスコードはユーザー本人がXの設定画面で実際に設定したものを伝えてもらい、
  このファイルに保存する(推測や代行設定はしない)。一度解除するとそのプロファイル(`data/x_user_data/`)では
  以後も解除状態が保持される(実測)。
- **DMが送れない2パターン(どちらも相手側の設定、2026-11-05実機テストで確認)**:
  1. 「認証を受けて…」モーダル(`div[role="dialog"]`、文言に「認証」を含む): 相手がDM受信を
     認証済み(X Premium)アカウントのみに制限している。`reason: "recipient_requires_verified_sender"`。
  2. 「@handleさんの受信トレイは閉じられています。相手のXナンバーが分かっている場合は…」
     (モーダルではなく本文エリアに直接表示され、**`page.inner_text("body")` では拾えない**ため
     `page.get_by_text(...)` で検出する必要があった): 相手がDM受信をXナンバー限定にしている。
     `reason: "recipient_inbox_closed"`。
  実際に3人の新規フォロワーでテストしたところ、1人は上記1、1人は上記2、1人(`oja_project`)は
  どちらにも該当せず実際にDM送信まで成功した。**新規フォロワーへのDMが届く割合は相手の設定次第で、
  半分以上失敗するのが正常**(エラーではない)。
- **DM入力欄・送信ボタンの実際のセレクタ(2026-11-05実機確認、憶測で変えないこと)**:
  入力欄は `textarea[data-testid="dm-composer-textarea"]`(`div[role="textbox"]`ではない)、送信ボタンは
  `button[data-testid="dm-composer-send-button"]`(キャメルケースの`dmComposerSendButton`ではない)。
- **お礼DM文の生成も2026-11-18にGemini化した**(Claude Code は使わない)。`post-to-x.py --auto-welcome` が
  `x_llm.py:generate_welcome_dms()` で新規フォロワーをまとめて生成し、スパム/ボットと判断した人以外に
  フォローバック+お礼DMを行う。文体ルールは `scripts/scheduled/prompts/x-follow-dm.md` と同じ内容を
  `x_llm.py:build_welcome_prompt()` に移植済みで、旧プロンプトは参考用に残している。
  1回の実行で処理するのは最大5件(`--max` で変更可、スパム判定回避)。スパム・ボットらしいフォロワーは
  何もしない(状態ファイルが無いため、次回また候補に出るが実害は無い)。
- タスク名は `blog-x-follow-task` のまま、登録スクリプトは `scripts/schedule-x-tasks.ps1`、
  実行ファイルは `scripts/scheduled/run-x-follow-dm.ps1`(00:35開始・45分おき)。旧 `run-claude-task.ps1 -Name x-follow-dm`
  は使わない。`run-x-follow-dm.ps1 -DryRun` なら生成と画面操作だけ行い、フォロー/DMはしない。
- **2026-11-19: Xの「仮ラベル」(アカウント単位のリーチ制限)を受けて、スケジュール実行は
  `--auto-welcome --no-dm` に変更した**。LLMによるお礼DM文の生成もDM送信も行わず、フォローバックだけを行う
  (`run-x-follow-dm.ps1` が常に `--no-dm` を渡す)。手動でDMを送りたい場合だけ `--auto-welcome` を
  `--no-dm` なしで直接実行する。無差別な定型DMはスパム判定の加点要素になるため、制限解除まで再開しない。
- **お礼DMの文体(2026-11-17、ユーザー指示で改修)**: 「これからよろしくお願いします」「今後ともよろしくお願いいたします」
  のような関係継続を強く求める挨拶は、初対面の相手に重く構えさせるため禁止。1〜2文・30〜50字の敬体で、
  「フォローへの感謝 + 相手の投稿を楽しみにしている等の軽い一言」だけを書き、返信を促す質問で終わらせない。
  宣伝・リンク・長文・絵文字3個以上も禁止(絵文字は0〜1個)。具体例は上記プロンプト内に記載。
- **自動フォロー/DMはX側のスパム検知が警戒する挙動**なので、設定変更後はまず
  `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\scheduled\run-x-follow-dm.ps1 -DryRun`
  でログを確認してから通常実行する(`--publish` 無しのドライランではフォローもDMもしない)。
- **実機テスト(2026-11-05)**: `--check-new-followers` は実際のX上で動作確認済み。実際に溜まっていた新規フォロワー
  3人のうち、`tekitounix` は実フォローバック成功(DM未テスト)、`sin_clav` はDM拒否(Xナンバー限定)を正しく検知、
  `oja_project` はフォローバック+DM送信の両方が実際に成功した。

### X 自動化のレート制限（2026-11-19、仮ラベル対応）

2026-11-19、Xから「リーチに影響を与える可能性がある仮ラベルが追加されました」と通知された
（アカウント単位のリーチ制限。個別投稿への措置ではない）。原因は特定の1投稿ではなく、
自動いいね150件/日・アンフォロー100〜150件/日・自動返信26〜28件/日・45分ごとのお礼DMという
**合計の行動量**がスパム／プラットフォーム操作判定に触れた可能性が高い。同日、以下のとおり引き下げた
（停止はせず上限だけ下げる方針、ユーザー選択）。

| 行動 | 変更前 | 変更後 | 設定箇所 |
|---|---|---|---|
| 自動いいね | 150件/日・60〜120秒間隔 | 30件/日・180〜300秒間隔 | `scripts/x-auto-like.py` `X_MAX_LIKES_PER_DAY` |
| 非相互アンフォロー | 100〜150件/日・15件ごとに20〜40秒 | 50〜100件/日・5件ごとに60〜120秒（11/19に5〜10へ低減、11/25に引き上げ） | `scripts/x-unfollow-non-mutual.py` `DEFAULT_LIMIT_RANGE` |
| 通知ベースの自動返信 | 5件/実行（日次上限なし） | 5件/実行 + 10件/日（11/23に5→10） | `scripts/post-to-x.py` `X_MAX_AUTO_REPLIES_PER_DAY` |
| フォロー中TLへの返信 | 30件/日 | 10件/日（11/23に5→10） | `scripts/x-following-reply.py` `X_MAX_REPLIES_PER_DAY` |
| 会話の着地いいね | 12件/日 | 3件/日 | `scripts/x-following-reply.py` `X_FOLLOWUP_MAX_LIKES_PER_DAY` |
| 新規フォロワーへのお礼DM | フォロバ+DM | フォロバのみ（`--no-dm`） | `scripts/scheduled/run-x-follow-dm.ps1` |

2026-11-25にユーザー判断で**アンフォローのみ 5〜10 → 50〜100 件/日**へ引き上げた（他の上限は据え置き）。
2026-12-07にユーザー判断で**自動いいねの上限を100件/日へ引き上げた**（hard cap自体も60→100に変更。
`scripts/x_automation_config.py` の `LIMIT_SPECS` と、`scripts/x_deploy.py` / `scripts/x_consultant.py` の
フォールバック用 `LIMIT_ALLOWLIST` 相当の辞書を同期して更新し、`data/x-consulting/managed-limits.json` の
実効値も100に設定済み。自動改善システム（`x_consultant.py`/`x_deploy.py --auto-safe`）はこの新cap内で調整する）。
11/20以降、課金ボタンでスキップした同じ10アカウントを毎回処理してアンフォローが0件だったため、
`skip_subscription_button` のハンドルを `data/x-unfollow-log.jsonl` から読み出して候補から除外するよう修正した。

通知ベース（`post-to-x.py --auto-replies`）とフォロー中TL（`x-following-reply.py`）の返信は
`data/x-replies-state.json` の `daily_counts` を共有し、**2ジョブ合計で10件/日**（2026-11-23に5→10）とする。

制限の解除後もこの水準を基本とし、戻す場合も段階的に上げる。Xの通知画面から「審査を依頼」できる
（**2026-11-19にユーザーが審査を依頼済み**。結果通知が来るまでこの上限を維持する）。
2026-11-23にレポートを確認したうえで、ユーザー判断で返信上限のみ5→10に引き上げた。
**以降は手動調整は不要**。レポート内容に基づき `x_consultant.py` がルール変更を提案し、
`x_deploy.py --auto-safe` が `data/x-consulting/managed-limits.json` へ自動適用する
（allowlist / hard cap / min / step / cooldown / 日次5件まで。上下両方向）。常駐プロセスは
各サイクルで実効値を読み直すため再起動不要。KPI悪化時は `x_verify.py --apply-rollbacks` が
自動ロールバックする。詳細は後述の「X自己改善エコシステム」を参照。
解除の判断は最低24〜72時間、実行ログ（`data/x-likes-state.json` / `data/x-unfollow-log.jsonl` /
`data/x-replies-state.json` / `data/x-following-reply-state.json`）で実績を確認してから行う。

### X (Twitter) 相互フォロー管理（2026-11-06 新規実装）

**機能**: 自分がフォローしているが相手からフォローされていないアカウントを自動でアンフォロー。相手がフォローしている場合は絶対にアンフォローしない（安全策）。

- **スクリプト**: `scripts/x-unfollow-non-mutual.py` — Playwright でブラウザ自動操作。X API は有料プランが必要なため使用不可。
- **実行間隔**: 毎日 00:00（日本時間）
- **1回の処理数**: 50〜100 件のランダム（`--limit N` で上書き可）。古くフォローした順。500 → 100〜150（2026-11-07）→ 5〜10（2026-11-19、仮ラベル対応）→ 50〜100（2026-11-25、ユーザー判断）
- **原因と修正（2026-11-28 実機確認）**: 未読込の原因はアカウント削除ではなく、Xの「**一時的に制限されています／不審な行為が確認されています。表示してもよろしいですか？**」という警告画面。`UserName` とフォローボタンが描画されず15秒待機で `skip_not_loaded` になっていた。手動と同じく `[data-testid="empty_state_button_text"]`（「プロフィールを表示する」／"View profile"）を押してから本画面を確認するよう修正。修正前（2026-11-28以前）の `skip_not_loaded` は `NOT_LOADED_EXCLUDE_AFTER` により除外カウントに含めない
- **スキップ済みの除外**: `skip_subscription_button` は永続的に、`skip_not_loaded` は**別日2回以上**続いたハンドルをログから読んで候補から除外（修正後のみカウント）
- **レポート**: 除外したアカウントを毎回 `data/x-unfollow-report.json`（構造化）と `data/x-unfollow-report.md`（一覧表）に出力。未読込アカウントはハンドル・表示名・失敗日・回数を記録し、修正前に警告画面で失敗したアカウントは「自動表示対応済み」として別セクションに残す（2026-11-28追加）
- **安全策（3重チェック、1つでも該当すればスキップ）**:
  1. フォロワー一覧（`/{me}/followers` + `/verified_followers`）を全件取得し、プロフィールのフォロワー数と照合。3件超の取りこぼしがあれば処理全体を中止
  2. フォロー中一覧のセルに「フォローされています」表示がある
  3. アンフォロー直前、相手プロフィールに `[data-testid="userFollowIndicator"]` がある
- **注意**: `/home/following` は「@home」という別アカウントのページ。一覧取得は必ず `/{自分のハンドル}/following`、UserCell は `primaryColumn` 内に限定（サイドバーの「おすすめユーザー」を拾うため）。「フォロー中」ボタンは自分→相手の状態で、相互判定には使えない
- **ログ**: `data/x-unfollow-log.jsonl` に JSONL 形式で記録（タイムスタンプ・アクション・ハンドル・理由）
- **使い方**:
  ```bash
  python scripts/x-unfollow-non-mutual.py              # 本番実行
  python scripts/x-unfollow-non-mutual.py --dry-run   # ドライラン（確認のみ）
  ```
- **⚠️ サブスク提供アカウント**: プロフィールの `[data-testid$="-unfollow"]` ボタンが「購入する～@handle」（月額課金）になる（例: @elonmusk, @SHIHEILIN）。「…」メニューにもフォロー解除がない。ボタンは aria-label が `フォロー中 @handle` と完全一致する場合だけ押し、確認ダイアログも「フォロー解除」文言を確認してから押す。それ以外は `skip_subscription_button` / `skip_button_mismatch`（2026-11-07 初回本番で購入シートを開いてしまった。購入は未確定）
- **成功判定**: 同じユーザーIDの `{id}-follow` ボタンに変わったことで判定（ページ下部の「おすすめユーザー」の -follow ボタンに誤反応した前例あり）
- **排他制御**: `data/x_user_data` は他の X ジョブと共有。`Local\kingsworksub-blog-x-jobs` ミューテックスを一覧取得時に1回、以降は5件ごとに取り直し（その都度ブラウザを閉じ、60〜120秒空けて他ジョブに譲る）。ロック待ちは既定15分（`X_MUTEX_WAIT_SEC` で延長可。手動大ロット実行中に他ジョブのロックが空かず中断したため2026-11-25に追加）。ロックなしで走らせると他ジョブ起動時にプロフィールが取り合いになり `skip_not_loaded` が連発する（2026-11-07 初回本番で発生）
- **タスク登録**（`blog-x-unfollow-task`、管理者権限不要、ログ `scripts/scheduled/logs/x-unfollow.log`）:
  ```powershell
  & 'scripts/schedule-unfollow.ps1'
  ```
- **動作フロー**:
  1. X ログイン確認・自分のハンドル取得
  2. フォロワー全件取得 → フォロワー数と照合
  3. フォロー中全件取得 → フォロワーに含まれないものを候補化（`data/x-unfollow-candidates.json`）
  4. 候補のプロフィールで最終確認 → 「フォロー中」ボタン → 確認ダイアログ → 「フォロー」に戻ったことを検証
  5. ログに記録。失敗が5回連続したらレート制限とみなして中断

### note / はてな のフォロー自動化（2026-11-30 追加）

Ameba の `ameba-auto-engage.py` と同じ方式を note / はてなにも追加した。**キーワード検索で見つけた投稿にリアクションし、投稿者・ブログをフォローする**。LLM は呼ばず、検索結果に出たこと自体を関連度判定とする。両スクリプトとも X / Ameba と同じ `Local\kingsworksub-blog-x-jobs` ミューテックスを1サイクルごとに取得する。

| 項目 | note | はてなブログ |
|---|---|---|
| スクリプト | `scripts/note-auto-engage.py` | `scripts/hatena-auto-engage.py` |
| プロファイル | 既存の `data/note_user_data/`（`post-to-note.py` と共有） | 新規 `data/hatena_user_data/`（gitignore済み）。初回は `--login` で手動ログイン必須 |
| 検索 | `https://note.com/search?q=<キーワード>` の記事リンク | はてなブックマークのテキスト検索(`/search/text?q=...&sort=recent`)から Hatena Blog 記事 |
| リアクション | 「スキ」 | 「スター」（ログインしていないとボタンが出ず `not_found` になる） |
| フォロー | 投稿者のプロフィールで「フォロー」 | `https://blog.hatena.ne.jp/<id>/<blog>/subscribe` で「読者になる」 |
| 上限 | スキ30件/日・フォロー30件/日 | スター30件/日・読者30件/日 |
| 状態 | `data/note-engage-state.json`（git管理外） | `data/hatena-engage-state.json`（git管理外） |
| 自分の除外 | `OWN_USERNAME = "shining_finger01"` | `OWN_BLOG_HOST = "kinbro.hatenablog.com"` |

- 使い方（共通）:
  ```powershell
  python scripts/note-auto-engage.py --once                    # ドライラン(何も押さない)
  python scripts/note-auto-engage.py --once --publish           # 1サイクルだけ実行
  python scripts/hatena-auto-engage.py --login                  # はてなは初回だけ手動ログイン
  python scripts/hatena-auto-engage.py --once --publish
  ```
  `--loop --publish` で無人継続（60〜120秒間隔、1時間ごとに18〜22分休憩）。`--publish` を付けなければフォローもリアクションも押さない。
- ランナーは `scripts/scheduled/run-note-auto-engage.ps1` / `scripts/scheduled/run-hatena-auto-engage.ps1`、ログは `scripts/scheduled/logs/note-auto-engage.log` / `hatena-auto-engage.log`。
- **タスク登録スクリプト `scripts/schedule-blog-engage.ps1` を作成済みだが、2026-11-30時点では未実行**（ユーザー指示で「スクリプト作成まで」）。実行すると `blog-note-engage-task` / `blog-hatena-engage-task` がログオン時常駐で登録される。登録前に必ずドライランと1サイクル本番をログ確認すること。
- 検証状況: 両スクリプトとも `--once` ドライランで検索→候補抽出→判定まで動作確認済み。**本番のスキ/スター/フォロー押下は未検証**（特に hatena はログイン後のボタン文言 `読者です` / `スターを取り消す` を確認してから有効化する）。
- ⚠️ 自動スキ・自動フォロー・自動読者登録は各サービスのスパム検知/規約と相性が悪い可能性がある。Xで2026-11-19に仮ラベルが付いた経緯もあるため、上限は控えめに維持し、上げる場合も段階的に行う。

### X (Twitter) フォロー中タイムラインへの自動返信（2026-11-16 新規実装）

**機能**: 自分がフォローしているアカウントの新着投稿を巡回し、内容を理解した上でシンプル・丁寧・爽やかな返信を自動投稿する。
さらに、**自分の返信に相手から返信が来た場合はそれを最優先**で拾い、会話の続きとして返信する。

- **スクリプト**: `scripts/x-following-reply.py`（収集・投稿・状態管理）/ `scripts/x_llm.py`（返信文の生成）。
- **タスク**: `blog-x-following-reply-task`、登録スクリプト `scripts/schedule-following-reply.ps1`、ログ `scripts/scheduled/logs/x-following-reply.log`。
  タスク自体は**1日1回（06:10）＋ログオン時に常駐プロセスを起動するだけ**で、実際の実行間隔はPython側が決める。
  固定45分間隔は機械的でbot検知されやすいため、2026-11-16にユーザー指示でランダム化した。
  - 日中（07:00-22:59）: 18〜45分のランダム
  - 深夜（23:00-06:59）: 80〜150分のランダム
  - 8%の確率でさらに1.4〜1.9倍に間隔を伸ばす（連続実行に見せない）
  - 合計で **1日約33サイクル（深夜4）**。他のXジョブ（ブログ投稿・返信・いいね）がロックを持つ時間帯は
    サイクルをスキップし、3〜8分後に再試行するため、実効では1日30サイクル前後になる。
    返信は1サイクル最大1件・1日最大10件（11/19に30→5、11/23にレポートを見て5→10）
  実行は `scripts/scheduled/run-following-reply.ps1` → `x-following-reply.py --loop --publish`。
  他Xタスクと違い**登録時から有効**（2026-11-16 に実投稿まで検証済みのため）。
  ```powershell
  & 'scripts/schedule-following-reply.ps1'                      # 登録/更新
  Stop-ScheduledTask    -TaskName blog-x-following-reply-task   # ループを今すぐ止める
  Disable-ScheduledTask -TaskName blog-x-following-reply-task   # 恒久的に止める（ログオン時の再開も止まる）
  ```
  `--loop` はプロセスが生きている間ずっと回る。PC再起動やクラッシュで死んでも、ログオン時と毎日06:10の
  トリガーで復帰する（`MultipleInstances=IgnoreNew` なので二重起動しない）。
- **モデルのフォールバックチェーン**（`scripts/x_llm.py`、B方式=LLMが返信全文を書く。すべて opencode の無料枠、Claude Code は使わない）:
  1. opencode `google/gemini-3.5-flash-lite`（メイン）
  2. opencode `opencode/longcat-2.5-free`
  3. opencode `opencode/iceman-free`
  4. opencode `opencode/flint-40b-free`
- **バッチ生成**: 候補を最大3件まとめて1回のLLM呼び出しに渡す。opencode CLI は1回あたり約8,000トークンの固定オーバーヘッドがあるため、1件ずつ呼ぶより安い。
  モデルは各候補について「返信する/しない」も判断し、`null` を返した投稿は返信しない（宣伝・告知・文脈不明は返信しない）。
- **引用禁止（絶対ルール）**: 投稿本文の言い回しをなぞる返信は機械的に破棄する。空白・記号を除いた上で6文字以上の共通部分文字列があれば `quotes_source()` が弾く。
- **会話の続き（返信への返信）**: プロフィールの「返信」タブを開き、直近の自分の返信5件のスレッドを読む。
  検出した相手の返信は、`元の投稿 → 自分の返信 → 相手の返信` を文脈としてLLMに渡し、バッチの先頭（＝先に投稿）に積む。
  このタブ巡回は重いので `X_FOLLOWUP_INTERVAL_MIN`（既定30分）に1回だけ実行する。
- **会話の着地＝熱量が下がったら「いいね」だけ（2026-11-17 追加）**: 会話の続きは `conversation_heat()` で
  相手の返信の熱量を採点する（長文・質問・感嘆符・絵文字・熱意のある語で上がり、相槌・御礼だけの短文で下がる）。
  - 一度でもこちらが返信した会話（`our_replies >= X_FOLLOWUP_SETTLE_MIN_TURNS`、既定1）で、熱量が
    `X_FOLLOWUP_SETTLE_HEAT`（既定0）以下になったら、その会話を `settled` にして以降は返信しない。
  - 「ありがとうございます」「なるほど」「参考になりました」等、相槌・御礼だけの返信は初回でも畳む
    （返信を重ねても会話が広がらないため）。
  - settled な会話に新しい返信が来たら、そのツイートの `[data-testid="like"]` を押して **いいねだけ** を送る。
    上限は `X_FOLLOWUP_MAX_LIKES_PER_DAY`（既定3件/日、2026-11-19に12→3）。いいねしたIDは `data/x-replies-state.json` の
    `handled_ids` にも入れるため、通知ベースの `blog-x-reply-task` も同じ返信に反応しない。
  - 会話状態は `data/x-following-reply-state.json` の `conversations`（ルート投稿ID＋相手handle単位）に保持し、
    `settled` / `our_replies` / `thread_ids` / `liked_ids` を追跡する。300件を超えると更新の古い順に間引く。
  - **注意**: 一度 settled になった会話は、その後相手が長文の質問を返してきても返信しない（「それ以降は
    返信を控えて良いねだけ」という仕様）。仕様を戻すときは `conversations` の該当エントリを消すか、
    `settled` を `false` にすれば再評価される。
- **二重返信の防止**: `data/x-following-reply-state.json`（git管理外）の `replied_ids` / `seen_ids` / `liked_ids` に加え、
  通知ベースの既存ジョブ `blog-x-reply-task` と **`data/x-replies-state.json` の `handled_ids` を双方向で共有**する。
  どちらのジョブが返信しても、もう片方は同じ投稿・返信に反応しない。`seen_ids` は800件を超えると古い順に間引く。
- **投稿経路**: ツイートURL（`https://x.com/i/status/<id>`）を開く → `[data-testid="reply"]` → `[role="dialog"]` 内の
  `[data-testid="tweetTextarea_0"]` → `[data-testid="tweetButton"]` → モーダルが閉じたら成功。
  **背景のインライン入力欄と取り違えないよう、必ずダイアログ内を探すこと**（2026-11-16 にこれで詰まった）。
- **排他制御**: `data/x_user_data` を他のXジョブと共有するため、`Local\kingsworksub-blog-x-jobs` ミューテックスを
  スクリプト自身が1サイクルごとに取得（`X_MUTEX_WAIT_SEC`、既定120秒待ち）し、取れなければそのサイクルを
  スキップして数分後に再試行する（x-auto-like の1サイクルは数十秒なので、待てばほぼ通る）。
  異常終了で残った自前プロファイルのChromiumは起動前後に `kill_stale_browser()` で掃除する（プロファイルロック対策）。
- **ペース制御**: 1サイクルで返信するのは最大1件（`X_POST_PER_CYCLE`）、1日最大10件（`X_MAX_REPLIES_PER_DAY`、11/19に30→5、11/23に5→10）。候補収集は最大12件（`X_SCAN_LIMIT`）。
  環境変数で上書き可（`X_MAX_REPLIES_PER_DAY` / `X_BATCH_SIZE` / `X_SCAN_LIMIT` / `X_POST_PER_CYCLE` / `X_MAX_SCROLLS` /
  `X_FOLLOWUP_INTERVAL_MIN` / `X_FOLLOWUP_SCAN_REPLIES` / `X_FOLLOWUP_MAX` / `X_FOLLOWUP_MIN_LEN` /
  `X_FOLLOWUP_SETTLE_MIN_TURNS` / `X_FOLLOWUP_SETTLE_HEAT` / `X_FOLLOWUP_MAX_LIKES_PER_DAY`）。
  1サイクル1件に抑えているのは、1日の返信を時間帯に分散させるため（まとめて3件返すと前半に偏る）。
- **使い方**:
  ```bash
  python scripts/x-following-reply.py                    # 1サイクルだけドライラン（生成だけ・投稿しない）
  python scripts/x-following-reply.py --publish          # 1サイクルだけ実際に返信する
  python scripts/x-following-reply.py --loop --publish   # ランダム間隔で回り続ける（無人実行用）
  python scripts/x-following-reply.py --log-file <path>  # 標準出力をUTF-8でファイルにも追記（無人実行用）
  python scripts/x-following-reply.py --ignore-lock      # 他ジョブ実行中でも強制（ドライラン専用、--publishと併用不可）
  ```
- **実機検証（2026-11-16）**: 本番投稿を4件実行し、X上に正しい相手への返信として存在することを確認済み。
  会話の続き検出・文脈付き生成・引用禁止チェック（実際に1件破棄）も実データで動作確認済み。
  メディア付きツイートはタイムスタンプがリンクにならず `_status_id` が空になるため、パーマリンクからの
  フォールバックを実装済み（これが無いと「対象ツイートの要素が見つからない」で投稿に失敗する）。

### X 高インプレッション・高返信率ポストへの一言コメント（2026-11-30 新規実装）

**機能**: ブログ拡散用の新規投稿（`x_auto_improve.py`）とは**別タスク**で、検索キーワードで見つけた
他人のポストのうち表示数と返信率が高いものに、一言コメントだけを付ける。会話を延ばさず、1投稿1コメントで終える。

- **スクリプト**: `scripts/x-high-reach-comment.py`（検索・ランキング・投稿・状態管理）/ `scripts/x_llm.py`（`generate_high_reach_comments()`）。
- **タスク**: `blog-x-high-reach-comment-task`、登録スクリプト `scripts/schedule-high-reach-comment.ps1`、
  ランナー `scripts/scheduled/run-high-reach-comment.ps1`、ログ `scripts/scheduled/logs/x-high-reach-comment.log`。
  タスクは**1日1回（06:25）＋ログオン時に常駐プロセスを起動するだけ**で、実間隔はPython側が決める。
  - 日中（07:00-22:59）: 35〜65分のランダム／深夜（23:00-06:59）: 100〜170分のランダム
    （上限20件/日を消化できるよう、実質 1日約21〜22サイクルになるペースに調整）
  - 8%の確率で1.4〜1.9倍に延長。`MultipleInstances=IgnoreNew` で二重起動しない。
- **候補の探し方**: `x-auto-like.py` と同じ `SEARCH_QUERIES`（ウイスキー／DTM／映画／自宅サーバー等）から
  1サイクルにつきランダム2語を選び、X検索（`f=top`＝人気順）を最大3回スクロールして収集。
  表示数は `/analytics` リンク、返信数は `[data-testid="reply"]` の `aria-label` からパースする。
- **上位N件ランキング**: スキャンした候補の中で表示数と返信率をそれぞれ正規化し、
  `score = sqrt(view_score * rate_score)` の上位3件（`X_HRC_TOP_N`）だけをLLMに渡す。
  片方だけ極端に高い投稿を避けるためgeometric meanを使う。最低ラインは
  views≧150・返信≧2・返信率≧0.01%（`X_HRC_MIN_VIEWS` / `X_HRC_MIN_REPLIES` / `X_HRC_MIN_REPLY_RATE_PCT`）。
  返信率のフロアは極端に反応のない投稿を除くための緩い値で、実測の人気投稿は 0.01〜0.3% 程度。
  表示数が読めない投稿は順位付けできないので候補外。広告・宣伝・スパム・URL/メンションのみも除外。
- **上限は専用枠**: `X_MAX_HIGH_REACH_COMMENTS_PER_DAY`（既定10、cap20、step1。2026-12-07にユーザー判断で
  20→10へ引き下げ）を `data/x-consulting/managed-limits.json` に追加。既存の返信枠（`X_MAX_REPLIES_PER_DAY` /
  `X_MAX_AUTO_REPLIES_PER_DAY`）は消費しない。キーは `x_automation_config.py` / `x_deploy.py` /
  `x_consultant.py` のallowlistにも登録済みで、自動調整対象。1サイクル最大1件。
  **バグ修正（2026-12-07）**: この記述は以前から「allowlistに登録済み」としていたが、実際には
  `x_automation_config.py` の `LIMIT_SPECS` にキー自体が存在しておらず、`get_limit()` が
  `spec is None` の分岐で即座に呼び出し元のデフォルト値(20)を返すだけで、managed-limits.json の値を
  一切見ていなかった（自動調整も効いていなかった）。今回の引き下げ作業と合わせて `LIMIT_SPECS` /
  `x_deploy.py` / `x_consultant.py` のフォールバック辞書にこのキーを追加し、実際に managed 値で
  governance されるように修正した。
- **LLMへの入力制限**: 表示数・返信率・ランキング情報はプロンプトに渡さない（`build_high_reach_comment_prompt()`）。
  内部の指標や運用施策がコメント文に漏れるのを防ぐため。モデルは `x_llm.py` の無料opencodeチェーンのみ
  （gemini-3.5-flash-lite → longcat → iceman → flint、Claude不使用）。宣伝・荒らし等はLLMが `null` を返してスキップ。
- **コメント文の質（2026-11-30 改善）**: 最初の運用で「ウイスキーの投稿へスモーキー一般論だけの返信」が
  生成された反省から、プロンプトを強化した。
  - 質問・相談には自分なりの答え方を短く示し、具体名を知らないなら「何を重視するか」という判断軸を書く。
  - 「〜がありますね」「〜ですね」だけの一般論・中身のない相槌は禁止。具体性が思いつかなければ `null` でスキップ。
  - 相手が書いていない好み・経験を断定しない（例: スモーキー好きではないのにスモーキーと決めつける）。
  - **語尾の分布（2026-12-01）**: 丁寧語ばかりの単調さを避けるため、生成全体の約8割を「つぶやき調」
    （体言止め／「〜だね」「〜かも」「〜よね」「〜すぎる」「〜気がする」「〜そう」「〜だと思う」等、
    丁寧語を使わない軽い終わり方）、約2割だけ「ですよね」「ますよね」で締める丁寧調にする。
    「〜ですね」「〜ますね」は多用せず、同じ語尾の連発を避ける。つぶやき調でも相手に失礼のない一言にする。
  - 2026-11-30 の読書ポストで「読み終えた瞬間に生涯これを超える作品に出会えないと思った本は？」
    という具体名を募る質問に一般論だけの返信を送ってしまった反省から、以下を追加した。
- **Web検索による具体情報（2026-11-30 追加）**: `scripts/x_web_context.py` が、
  投稿が「教えて／おすすめ／一冊／銘柄」等の具体名を求める質問かを判定し（`needs_concrete_context()`）、
  該当すれば DuckDuckGo Lite（失敗時は Wikipedia API）で外部Webを検索して見出し・スニペットを取得する。
  APIキー不要で、失敗しても空リストで生成を続ける。元投稿の文をなぞった結果（Xの転載など）は除外。
  取得した参考情報は `build_high_reach_comment_prompt()` に `context` として渡し、
  「具体名を1つ選び短い理由を添える／知らないものをでっち上げない／文を写さない」よう指示する。
  内部の表示数・返信率などの指標は一切渡さない。
- **ガード**: `x_content_guard.find_unsafe_reasons(strict=False)`、`x_weighted_len()` 140字以下、
  `quotes_source()` による元投稿の表現なぞりチェック（6文字以上の共通部分で破棄）、
  `topic_matches()` による話題逸れチェック（検索語の語彙が元投稿にあるのにコメントに無い場合は破棄）を通過した文だけ投稿。
  語彙は「名作／読後／余韻」など小説側、「レビュー／買い物／価格」など機材側も追加済み（2026-11-30）。
  最初は語彙不足で正しいコメントまで3件連続で破棄されたため、映画と小説で共用される「作品／名作／ホラー」は両方に含めるようにした。
- **二重投稿防止**: 専用状態 `data/x-high-reach-comment-state.json` の `commented_ids` / `seen_ids` に加え、
  `data/x-replies-state.json` の `handled_ids` を共有（日次カウンタは共有しない）。投稿は
  `post-to-x.py::reply_to_tweet()` を利用し、1サイクルごとに `Local\kingsworksub-blog-x-jobs`
  ミューテックスを取得して他Xジョブと `data/x_user_data` の使用を排他する。
  state の `url` / `status_id` は**返信自身**のもの、`target_url` が返信先のポスト（`reply_to_tweet()` が
  トーストから `reply_status_id` を拾えるようにした。取れなければ従来どおり返信先IDをフォールバック）。
- **使い方**:
  ```bash
  python scripts/x-high-reach-comment.py --once --ignore-lock   # 1サイクルだけドライラン（投稿せず状態も書かない）
  python scripts/x-high-reach-comment.py --once --publish        # 1サイクルだけ実際にコメント
  python scripts/x-high-reach-comment.py --loop --publish        # 常駐実行
  ```
  ```powershell
  & 'scripts/schedule-high-reach-comment.ps1'                       # 登録/更新
  & 'scripts/scheduled/run-high-reach-comment.ps1' -DryRun          # 手動ドライラン（--publish なし）
  Stop-ScheduledTask    -TaskName blog-x-high-reach-comment-task    # ループを今すぐ止める
  Disable-ScheduledTask -TaskName blog-x-high-reach-comment-task    # 恒久的に止める
  ```

### X 通常のつぶやきポスト（2026-12-01 新規実装）

**機能**: ブログ紹介ポスト（blog-post パイプライン）と自動改善ポスト（`x_auto_improve.py`）とは**別枠**で、アカウントの趣味の範囲の短いつぶやきを自動投稿する。記事紹介・URL・ハッシュタグは付けない。

- **スクリプト**: `scripts/x-normal-post.py`（話題ローテーション・生成・ガード・状態管理・投稿）。本文生成は `x_llm.py::generate_normal_posts()`（無料opencodeチェーンのみ、Claude不使用）。外部Webの手がかりは `x_web_context.py`（失敗しても生成続行、`X_NORMAL_POST_WEB_CONTEXT=0` で停止可）。
- **話題**: ウイスキー／ハイボール／カクテル／酒器／DTM／DAW／ジャズ／レコード／映画／読書／自宅サーバー／自作PC／ヘッドホン／オーディオ／プログラミング。直近12投稿で使った話題は避け、3候補を1回のLLM呼び出しで作って1本だけ投稿する。
- **安全策**: `x_content_guard.find_unsafe_reasons(strict=True)`（内部設計・SNS運用実験の漏洩を止める）、直近投稿との類似度チェック（`difflib` 0.72以上／部分文字列一致で破棄）、50〜110字・加重270字以内・絵文字1個までの正規化を通過した文だけ送信。3回ガードに落ちたら投稿せず `data/x-consulting/normal-post-guard.jsonl` に理由だけ記録する（監査用・git管理外）。
- **バグ修正（2026-12-07）**: 新規実装時、本体が呼ぶ `x_llm.generate_normal_posts()` が実際には定義されておらず、
  このスクリプトは一度も実行できていなかった（`--once`等を叩けば即`AttributeError`）。今回の画像添付機能の
  実装と合わせて `x_llm.py` に `build_normal_post_prompt()` / `parse_normal_posts()` / `generate_normal_posts()`
  を追加し、実機ドライランで3件生成→選定→投稿文確定まで動くことを確認済み。
- **画像添付（2026-12-07、ユーザー指示で追加）**: 既定で**80%の確率**(`X_NORMAL_POST_IMAGE_PCT`、managed-limits.json
  で調整可。allowlist登録済み・cap100・step10)で投稿に画像を1枚添付しようとする。画像の出所は
  **Wikimedia Commonsの CC0 / パブリックドメインのみ**(`scripts/x_image_search.py::search_commons_image()`)。
  一般の画像検索エンジン(DuckDuckGo/Bing)はAPIキー無しでは実用にならないため不採用にした経緯あり
  (DuckDuckGoはJSチャレンジで弾かれる、BingはJS未実行だと無関係な画像しか返らない。2026-12-07実機確認)。
  Amazon商品ページの画像を使う案も検討したが、既存方針「Amazon商品ページの画像は使わない(規約上グレー)」
  (下記「アフィリエイト画像リンクの配置場所とデザイン」参照)と矛盾するため不採用。
  CC BY/CC BY-SAも使えば画像の母数は増えるが、投稿本文に出典・クレジットを書かない運用のため
  帰属表示の条件を満たせず、当初はCC0限定のまま進めることをユーザーが選択した(2026-12-07)。
  - **CC0限定を撤回(2026-12-07、同日中にユーザー指示「CCは度外視するようにして」)**: CCの種類
    (BY/BY-SA等の帰属表示義務)を区別するのをやめ、`fetch_image.py`(ブログ画像)と同じ基準
    (NC=非営利限定・ND=改変禁止のライセンスだけ除外し、それ以外は許容)に統一した。
    `x_image_search.py::_is_safe_license()` が `BANNED_LICENSE` 正規表現(fetch_image.pyと共有)で
    判定する。投稿本文にクレジットを付けない状態でCC BY/CC BY-SA画像を使うことになる(帰属表示義務を
    実質満たさない)点は承知の上でのユーザー判断。変更後、「Sennheiser HD800S」「open-back headphones」
    等の以前はCC0が無く不発だった検索語でCC BY-SA画像が取得できることを確認済み(ただし「PCCOOLERの
    ファン型番」「小説の具体タイトル」のようにCommons自体に該当画像が無いケースは引き続き画像なしになる
    ——これはライセインスではなく画像コンテンツの網羅性の問題)。
  - **実在人物の誤マッチ事故と顔検出フィルタ(2026-12-07、同日中に発見・対策)**: CC制限緩和直後の
    ドライランで、「Sennheiser HD 600」が実在のトランペット奏者(Alison Balsom氏)のポートレート写真
    (たまたま首にヘッドホンが写っていただけ)に誤マッチした。ライセンス上は合法でも、無関係な文脈で
    実在人物の写真を使うのは肖像権・誤解を招くリスクがあるため、`x_image_search.py` にOpenCVの
    顔検出(Haar Cascade、`haarcascade_frontalface_default.xml`)を追加し、顔が写っている候補を
    機械的に除外するようにした(ユーザー承認)。
    - **依存関係の罠**: `opencv-python-headless` の最新版(5.1.0系)は `cv2.CascadeClassifier` も
      `cv2.data.haarcascades` のXMLバンドルも含まれておらず(`objdetect`相当のAPIが無い)、
      インストール直後は動かなかった。**`opencv-python-headless==4.10.0.84` に固定してインストール
      し直すことで解決**(4.x系はwheelにhaarcascadeのXMLが同梱されている)。将来 `pip install -U` 等で
      5.x系に上がると壊れるので、要件ファイルを作る場合はバージョンを固定すること。
    - 修正後、「Sennheiser HD 600」が正しく製品写真(`Hd600 klein.jpg`)に落ち着くことを確認済み
      (誤マッチだった人物写真はスキップされ、次点の候補が採用された)。
    - 検出に失敗した場合は安全側(顔ありとみなして除外)に倒す。完全な精度ではない(横顔・小さい顔・
      イラスト調の顔等は見逃す可能性がある)が、明らかな人物写真の大半は弾ける。
  - 仕組み: `x_llm.generate_normal_posts()` が各候補に `image_query`(写真が見つかりそうな具体的対象物名。
    無ければnull)も合わせて生成する → 採用した候補にimage_queryがあれば、`X_NORMAL_POST_IMAGE_PCT`の
    確率ゲートを通過した場合だけCommonsを検索 → 実写判定(`fetch_image.py::photo_problem()`を再利用)と
    ライセンス確認(NC/ND以外は許容)を通った最初の1枚をJPEGで一時ディレクトリに保存して添付、
    見つからなければ(ゲート落選・候補なし・該当画像なし)自動でテキストのみの投稿にフォールバックする。
  - 投稿は `post-to-x.py::post_text_with_image()`(新規)。`input[data-testid="fileInput"]`への
    `set_input_files()`で画像をアップロードし、`data-testid="attachments"`にプレビューが出るのを待ってから
    送信する。**実機検証済み(2026-12-07)**: `X_NORMAL_POST_IMAGE_PCT`を一時的に100%にして
    `--once --force --publish`で実投稿(酒器の話題、画像検索語「木村硝子 ピッコリーノ」→不発→
    話題汎用語「sake cup」でCC0画像(Sake set.jpg、Public domain)を発見・添付)。
    投稿後にスクリーンショットで実際に本文+画像が正しく表示されることを確認済み
    (https://x.com/i/status/2129935921630093583 )。検証後はprobabilityを80%に戻し済み。
  - **検索語の段階的フォールバック(2026-12-07追加)**: 最初のドライランでは「PCCOOLERのファン型番」
    「村上春樹の小説名」のような具体的な固有名詞だと、該当するCC0実写がCommonsに無く3回とも画像なしに
    なった。一般のブラウザ画像検索(Google/Bing)を使う案も検討したが、**CC0かどうかを機械的に正確に
    判定する手段が無い**(Googleの「使用権」フィルタはCC0とCC BY-SA等を区別しない大雑把な括りのため、
    判定を誤るとCC0限定の意味が崩れる)という理由で不採用にし、代わりに**検索語を段階的に変えて
    Commons検索自体をやり直す**方式にした(ユーザー指示)。
    各話題(TOPICS)に `image_fallback`(CC0が見つかりやすい汎用語、英語。例: ウイスキー→"whisky bottle"、
    読書→"bookshelf"、自作PC→"PC case fan")を事前に用意し、`resolve_image()` が
    ①LLMの`image_query`(具体的)→②話題の`image_fallback`(汎用的)の順で `x_image_search.search_commons_image()`
    を試し、最初に見つかった時点で確定する(両方外れた場合のみテキストのみにフォールバック)。
    15話題すべての`image_fallback`は事前に実機でCC0画像が見つかることを確認済み。
    実際のドライランで「容疑者Xの献身」(具体語)→不発→「bookshelf」(汎用語)→CC0画像発見、という
    2段目フォールバックの動作を確認済み。
  - 試行ログ(どの検索語で見つかった/全滅したか)は `data/x-consulting/normal-post-image.jsonl` に
    `queries_tried` / `query_used` 付きで記録する(git管理外、監査用)。
  - **画像ソースをAmazon商品画像へ変更(2026-12-07、同日中にユーザー指示「やっぱAmazonの商品画像を
    ポスト+画像の形式で投稿したい」)**: 上記のWikimedia Commons経由(CC0→CC不問)の流れから、
    **Amazon.co.jpの検索結果から直接商品画像を取得する方式に切り替えた**。これは
    「アフィリエイト画像リンクの配置場所とデザイン」節にある既存方針
    **「Amazon商品ページの画像は使わない(規約上グレーなため)」を明確に上書きする判断**で、
    ユーザーに(1)Amazon利用規約上グレーであること(2)PA-API(正規手段)はアソシエイト本承認が
    済んでいない可能性があり使えないかもしれないこと(3)商品写真の著作権は通常メーカー/Amazon側に
    あり無断転載になり得ること、を説明した上で「スクレイピング(リスクを承知)」を選択された。
    - 実装は `scripts/x_image_search.py::search_amazon_image()`。`https://www.amazon.co.jp/s?k=<検索語>`
      をBeautifulSoupで解析し、`div[data-component-type="s-search-result"]` から最初に見つかった
      商品の`data-asin`と`img.s-image`のサムネイルURLを取得する。サムネイルURLの画像サイズ指定
      (例 `._AC_UL320_.`)を`._AC_SL1500_.`に文字列置換する既知のAmazon画像URLの仕組みで、
      検索結果のサムネイルではなく高解像度の商品画像をダウンロードする。
    - 実写判定(`photo_problem()`)・顔検出(`_has_face()`、モデル着用写真等を除外)は
      Commons時代と同じものをそのまま適用する(取得元によらず同じ安全策)。
    - ライセンス概念は無し(Amazon画像はCC表記を持たないため)。`resolve_image()`の2段階検索語
      フォールバック(具体語→話題の汎用語)はそのまま維持。
    - **実機確認済み(2026-12-07)**: Commonsでは見つからなかった「容疑者Xの献身 文庫」
      「PCCOOLER F3-P130-WH」「木村硝子 ピッコリーノ」のいずれも、Amazon検索では一発で
      該当する実商品画像を取得できた(書籍の表紙、PCケースファンの実物、ワイングラスの実物)。
      ドライラン2回でも1回目の検索語(具体語)だけで2/2とも画像発見(フォールバック不要)。
      Commons(CC0限定時・CC不問時とも)より大幅にヒット率が高い。
    - `search_commons_image()`(Wikimedia Commons経由)は現在呼ばれていないが、コードとしては
      残してある(将来Amazon方式を見直す場合の参考用)。
    - ⚠️ Amazonのスクレイピングはサイト構造変更やボット対策強化で突然動かなくなるリスクがある
      (Commons APIのような安定した公開APIではない)。失敗時は例外を飲んでNoneを返し
      テキストのみの投稿にフォールバックする設計のため、ブログ公開同様「失敗してもジョブは止まらない」
      が、ヒット率が急に0に落ちた場合はAmazon側のブロックを疑うこと。
- **頻度（2026-12-01 変更）**: 1日 **15〜30件**。起動時に当日の目標件数を `X_NORMAL_POSTS_PER_DAY_MIN`〜`X_MAX_NORMAL_POSTS_PER_DAY`（既定15〜30）からランダムに1つ決め、`data/x-normal-post-state.json` の `daily_targets` に日付ごとに保存する。投稿間隔は「残り時間 ÷ 残り件数」を基準に 0.65〜1.35 倍で揺らし、`X_NORMAL_POST_INTERVAL_MIN`／`MAX`（既定25〜90分）にクランプする。投稿時間帯は既定 07:00〜23:59。連続実行で同じ分に重ならないよう最低間隔 `X_NORMAL_POST_MIN_GAP_MIN`（既定10分、環境変数のみ）を設ける。キーは `x_automation_config.py` に追加し、`x_deploy.py` / `x_consultant.py` のallowlistにも登録済み。
- **排他**: `Local\kingsworksub-blog-x-jobs` ミューテックスを他Xジョブと共有。**常駐ループは1サイクルごとに自分でミューテックスを取得・解放する**ため、ランナー側で `Invoke-WithJobLock` に包んではいけない（1日中ロックを保持して他Xジョブを止めてしまう）。状態は `data/x-normal-post-state.json`（git管理外、日次カウンタ・日次目標・直近120件の履歴）。
- **タスク**: `blog-x-normal-post-task`、登録スクリプト `scripts/schedule-normal-post.ps1`、ランナー `scripts/scheduled/run-normal-post.ps1`。`--loop --publish` の常駐プロセスを**ログオン時**と毎日**06:55**の保険トリガーで起動する。`MultipleInstances=IgnoreNew` で二重起動を防ぎ、`ExecutionTimeLimit` は無制限（1日中動かすため）。夜間や当日目標達成後はスクリプト自身が翌朝 07:00 まで待機する。
- **使い方**:
  ```bash
  python scripts/x-normal-post.py --once --ignore-lock    # ドライラン（投稿せず状態も書かない）
  python scripts/x-normal-post.py --once --publish         # 1本だけ実際に投稿
  python scripts/x-normal-post.py --loop --publish         # 常駐してランダム周期で投稿
  python scripts/x-normal-post.py --once --publish --force # 目標件数・時間帯を無視（テスト用）
  ```
  ```powershell
  & 'scripts/schedule-normal-post.ps1'                            # 登録/更新
  & 'scripts/scheduled/run-normal-post.ps1' -DryRun              # 手動ドライラン（--publish なし）
  Stop-ScheduledTask    -TaskName blog-x-normal-post-task         # ループを今すぐ止める
  Disable-ScheduledTask -TaskName blog-x-normal-post-task         # 恒久的に止める
  ```

### X会計レポートのLAN＋Tailscale公開（2026-11-23構築）

- `xaccounting-reports.html` は **X + 4ブログ（GitHub Pages / はてな / Ameba / note）の5タブ式ダッシュボード**。
  X単体のレポートは `tabs/x.html`、他ブログは `tabs/{github,hatena,ameba,note}.html` に生成される。
  これを**LAN内の端末とTailscaleに接続した自分のスマホだけから見られる**ローカルWebサーバーで公開する
  （GitHub Pages等には出さない）。
- タスク名 `blog-x-report-server-task`、登録スクリプト `scripts/schedule-x-report-server.ps1`、
  起動スクリプト `scripts/scheduled/serve-x-report.ps1`、ログ `scripts/scheduled/logs/x-report-server.log`。
  ログオン時に起動し、`MultipleInstances=IgnoreNew`・実行時間無制限。
- **バインドは「物理LANのIPv4」と「TailscaleのIPv4」の2つだけ**（現状
  `http://100.64.1.26:8765/` と `http://100.87.195.37:8765/`）。スマホからはTailscale側のURLを使う。
  `0.0.0.0` / `::` へのバインドはスクリプト側で拒否し、ルーターのポート開放もしていない。
  Tailscaleは登録済み端末しか入れない閉じたネットワーク（tailnet）なので**外部公開には当たらない**。
  Bluetooth・APIPA(169.254.*) は除外（Windowsファイアウォールは現在OFFなので、
  **バインド先の限定が唯一の防御**）。公共Wi-Fi等、意図しないインターフェースからは見えない。
- 配信するのは `data/x-report-web/` にコピーした生成物だけ（リポジトリ全体は晒さない）。
  ダッシュボードと `tabs/*.html` が更新されると自動で取り直す（再起動不要、最大30秒遅れ）。
  `tabs/*.html` の Chart.js 参照は公開時に `../vendor/chart.umd.min.js` へ書き換わる。
  Chart.js は `data/x-report-web/vendor/chart.umd.min.js` にローカル保存しており、オフラインでもグラフが出る。
- **レスポンシブ対応（2026-11-23）**: 生成元 `render_html_report()` のCSSを修正済み。
  グリッドは `minmax(min(100%,Npx),1fr)` でスマホでは1列に崩れ、長い文章は `overflow-wrap:anywhere` で折り返す。
  上位投稿などの表は640px以下で`thead`を隠して1行1カードの縦積みに切り替わる（`data-label`で項目名を表示）。
  グラフは `.chart-box` で高さを固定し `maintainAspectRatio:false` で幅に追従させる。
  Playwrightで320/375/390/768/1280pxの各幅で `scrollWidth == innerWidth`（横スクロール無し）を検証済み。
- 停止/再開:
  ```powershell
  Stop-ScheduledTask    -TaskName blog-x-report-server-task   # 公開停止
  Start-ScheduledTask   -TaskName blog-x-report-server-task   # 再開
  Disable-ScheduledTask -TaskName blog-x-report-server-task   # 恒久停止（ログオン時も起動しない）
  ```

### 4ブログ日次解析タブ（2026-11-25構築・Xと同じ仕組み）

- `scripts/blog_consultant.py` が、X以外の運営ブログ4つについて **日付付きスナップショット → 指標 → 前期/中央値比 → LLM診断 → 提案 → Markdown/HTML** を生成する。
  Xの `x_consultant.py` と同じ `run_opencode()` / 相対判定（±5%） / `state.json` の流れを使い、成果物は
  `data/blog-consulting/{github,hatena,ameba,note}/` と `data/blog-consulting/history/`（日次時系列）に蓄積する。
- タブHTMLは `tabs/*.html`、全体のタブ式ダッシュボードは `xaccounting-reports.html`。Xタブは
  `x_consultant.py` が `tabs/x.html` に単体レポートを書き出す（ルートHTMLは上書きしない）。
- ブログごとの指標（ユーザー指示で「適切に設定」）:
  - **GitHub Pages**: GA4 PV/ユーザー/セッション（**プロパティ全体。Ameba等を含む**）＋`hostName` 抽出のGitHub PV、`/posts/` 抽出のGitHub記事PV、Search Console 表示/クリック/CTR/順位（**p0-sc.csv のサンプルページのみ**）、countapi累計ビュー、週次増分、アフィリエイト付与率。公開記事数は `draft:true` を除いた frontmatter 基準（`countapi追跡記事数` とは別）。`generated_at` / `p0-sc.meta.json` による鮮度警告をレポートに表示する。
  - **はてな**: 公開エントリ数、7/30日投稿数、最終投稿からの日数、ハブ/深掘り率、アフィリエイト付与率、平均文字数、GitHub記事との転載カバレッジ（公式PV APIが無いため公開・コンテンツ指標。公開エントリ数は `post-platforms.json` の転載記録）。
  - **Ameba**: 公開エントリ数、投稿cadence、新鮮度に加え、`ameba-engage-state.json` から他ブログへのいいね/フォロー（7/30日・実施日率）を指標化（公式PV APIなし。公開エントリ数は転載記録）。
  - **note**: ログイン済みプロファイルの `api/v1/stats/pv` から **実read/スキ/コメント** を取得するが、`filter=all` には `status=deleted` が混ざるため **published のみを集計**（削除済みは除外件数として表示）。1 noteあたり読者、スキ率、コメント率、有料率、ロングフォーム率、新鮮度を追う（失敗時は `note-index.json` にフォールバック＝参考値）。
- 全タブ共通で **投稿日時（JST）の時間帯ヒストグラム** と「最多投稿時」を KPI/グラフに出している（公開時刻の偏りを "日時解析" として追う）。直近N日はローリング168時間ではなく「今日とその前N-1日」のカレンダー日で判定する。
- 数値の出所・母集団は各タブの「データ出典と注意」に明記する（GA4全体 vs `/posts/`、GSCサンプル、note削除除外、はてな/Amebaは公式PV未接続）。
- 提案は `proposal-only`（自動投稿・自動削除はしない）。`data/blog-consulting/{platform}/proposals/*.json` に残す。
- 更新はタスク `blog-content-consulting-task`（毎日07:25、Xコンサル07:10の後）。登録は
  `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/schedule-blog-consulting.ps1`、
  実行本体は `scripts/scheduled/run-blog-consulting.ps1`（`Invoke-WithJobLock` で直列化）。
  手動は `python scripts/blog_consultant.py`（`--skip-llm` / `--no-live` / `--only note` あり）。
- 公開サーバーは既存の `blog-x-report-server-task` をそのまま使い、`x_report_server.py` が
  ダッシュボードと `tabs/*.html` を `data/x-report-web/` へコピーする。バインド先・公開範囲は変更なし。
- **公開が古い时的切り分け(2026-11-28)**: 生成物(`tabs/*.html` / `state.json`)が最新なら生成側は正常で、
  `data/x-report-web/` のコピーが古いだけ。Pythonサーバーは起動時のコードをメモリに保持するため、
  `x_report_server.py` を変更した後は `Stop-ScheduledTask -TaskName blog-x-report-server-task` →
  `Start-ScheduledTask -TaskName blog-x-report-server-task` で再起動する。
  再起動後も古いプロセスが残る場合は `Get-NetTCPConnection -LocalPort 8765 -State Listen` で
  PIDを確認し、`Stop-Process -Id <PID> -Force` してから再有効化する(両IPを1プロセスが待受する状態に戻す)。
  `run-blog-consulting.ps1` は生成後に `x_report_server.sync_publish_dir()` も明示的に呼ぶので、
  サーバープロセスが古くても公開コピー自体は毎日更新される。

### X自己改善エコシステム（2026-11-23構築・完全自動）

レポートを見て**次アクションを待たずに自動実行**する。ユーザー指示で、
「すべてのX関連自動化ルールをレポート内容に基づき自動改善（投稿数上限含む）」、
「リンクは文脈関連＋インプレッション改善とLLMが判断した時だけ」を実装した。

1. **日次フロー（タスク）**
   - `blog-x-consulting-task`（07:10）: `scripts/scheduled/run-x-consulting.ps1`
     が `x_consultant.py` でレポート/提案JSONを生成 → 最新 proposal を
     `x_deploy.py --proposal ... --auto-safe` で自動適用 →
     `x_verify.py --apply-rollbacks` でKPI悪化deploymentを自動ロールバック。
   - `blog-x-auto-improve-task`（07:45）: `scripts/scheduled/run-x-auto-improve.ps1`
     が `x_auto_improve.py --publish` を実行。proposalの次アクションから1件選び、
     LLMが投稿文を生成して投稿（1日1件・最低8時間間隔を既定とし、上限も自動調整対象）。
2. **自動調整の範囲と安全策**（`scripts/x_automation_config.py` の `LIMIT_SPECS` /
   `POLICY_SPECS` が一元管理）
   - 返信上限（2ジョブ合算10、cap20）・いいね上限（既定30、cap100。2026-12-07にユーザー判断で60→100へ引き上げ、実効値も100に設定済み）・フォローアップいいね（3、cap8）
   - **新規投稿数上限**（1、cap3）・投稿最低間隔（8h、2〜24h）・日中/深夜の巡回間隔
   - リンク確率（35%、0〜70%）・リンク方針 `X_LINK_POLICY`
   - キーごとに hard cap / min / 1回の最大変化幅(step) を設定。1日5件・24時間cooldownも維持。
   - `post-to-x.py` / `x-following-reply.py` / `x-auto-like.py` は毎サイクル再読込するため
     managed-limits.json 変更後に再起動は不要。
3. **投稿とリンク**
   - `x_auto_improve.py` は LLM（opencode無料モデルのみ、Claude不使用）で
     JSON投稿プランを生成し、`x_link_resolver.py` が自分のブログ記事とYouTube検索から
     関連リンクを1件だけ解決（YouTubeはoEmbedで実在確認、NG語/LIVE/短尺除外）。
   - 基本方針は「本文はネイティブ完結・リンクは最初の返信」。
     レポートが `link_vs_non_link_avg_views` から「本文直置きが有利」と判断すると
     `X_LINK_POLICY=inline` へ自動切替（逆なら `native_then_first_reply` に戻る）。
   - リンクを貼るかどうかはLLMが判断し、さらに `X_LINK_PROBABILITY_PCT` の確率ゲートを通す。
     キュー/RSSは使わない。
   - **内部設計の漏洩防止（2026-11-23の事故対応）**: かつて「次アクション（リンクをリプライ欄へ
     誘導する内部実験）」をLLMへ渡したところ、アカウント運用方針を投稿してしまった。
     以降は内部アクション文をプロンプトに渡さず、ブログ記事の話題だけを材料にする。
     さらに `scripts/x_content_guard.py` が投稿本文・返信文を検査し、
     「プロジェクト設計／自動化／レポート／ルール調整／SNS運用実験／インプレッション対策」
     に該当したら最大3回生成し直し、それでも駄目なら**送信せず**ブロック理由を
     `data/x-consulting/auto-improve-guard.jsonl` に記録する。自動返信・お礼DMにも適用済み。
   - 誤投稿の削除は `python scripts/x_delete_post.py --status-id <id> --confirm`
     （未指定はドライラン）。自動改善の履歴本文と一致した投稿しか消せず、共有ミューテックスを取得してから操作する。
     2026-11-23の誤投稿 `2124795538336100765` はこの手順で削除済み。
4. **相対的・客観的な分析（2026-11-23追加）**
   - 平均いいねだけを見ると表示数（数百〜数千）に埋もれて判断を誤るため、
     レポートは `scripts/x_consultant.py` の `derive_relative()` で
     **いいね率 / 返信率 / RP率 / エンゲージ率（すべて表示あたり%）**、
     **フォロワー1人あたり表示 / フォロワー100人あたりいいね**、フォロー比率を算出する。
   - 古い解析JSONに `relative` が無くても描画時に事後計算するため、過去データも同じ基準で比較できる。
   - 「全パラメータの相対比較」表では、各指標を**前期比**と**直近7観測の中央値比**で比較し、
     変化率±5%以上を改善/悪化、未満を横ばいと判定（倍率は参考値で判定しない）。
   - LLM診断にも `relative` と `relative_trend` を渡し、絶対値ではなく率で判断させる。
     フォロワー増は `followers_growth_pct` と `views_per_follower` の両方で確認する。
   - HTMLグラフは全7枚。特に **c4「いいね分析：件数といいね率」** は
     件数（左軸・棒）と率（右軸・線）を別軸にして、いいねが表示数の桁に潰れないようにしている。
     c5=相対エンゲージ率、c6=フォロワー増加率、c7=非リンク/リンク倍率。
   - `x_verify.py` のスナップショットにも相対指標を保存するが、
     **ロールバック判定スコアには入れない**（自動判定の挙動を変えないため）。
5. **共有ミューテックスの二重取得対策（2026-11-24修正）**
   - 11/23・11/24の `blog-x-consulting-task` は「成功(LastTaskResult=0)」なのに成果物が無かった。
     原因は `Invoke-WithJobLock`（PowerShell）が `Local\kingsworksub-blog-x-jobs` を保持したまま、
     `x_consultant.py` が**同じミューテックスを15秒で再取得しようとして自滅**していたこと。
     07:45の `blog-x-auto-improve-task` も `skipped: lock` で同じ影響を受けていた。
   - 対策: ランナーが Python を起動する直前だけ `X_SKIP_JOB_MUTEX=1` を設定し（終了後に復元）、
     `x_consultant.py` / `x_auto_improve.py` はこのとき自前のミューテックスを取得しない。
     手動/単体実行時は逆に `X_MUTEX_WAIT_SEC` 既定を900秒に延長し、他ジョブの完了を待つ。
     `x_consultant.py --skip-mutex` でも同じ動作を指定できる。
   - 失敗の可視化: `job-common.ps1` の `Invoke-WithJobLock` が結果を返すようになり、
     両ランナーは `state == "failed"` のとき **exit 1** する。
     Task Scheduler の `LastTaskResult` を信じず、必ず
     `scripts/scheduled/logs/x-consulting-*.log` の `status pushed:` を確認すること。
   - ロックが空いているかの確認は
     `python -c "import sys;sys.path.insert(0,'scripts');import x_consultant as c;h=c.acquire_mutex(timeout_ms=1);print('lock_free' if h not in (False,None) else 'lock_busy');c.release_mutex(h)"`。
6. **手動確認/緊急停止**
   ```bash
   python scripts/x_auto_improve.py --ignore-lock     # ドライラン（投稿しない）
   python scripts/x_deploy.py --proposal data/x-consulting/proposals/<date>.json --dry-run --auto-safe
   ```
   ```powershell
   Disable-ScheduledTask -TaskName blog-x-auto-improve-task   # 自動投稿だけ停止
   Disable-ScheduledTask -TaskName blog-x-consulting-task     # 自動ルール調整も停止
   ```

### はてなブログ連携(構築済み)

- 認証情報: `.secrets/hatena.env`(gitに含まれない。`HATENA_ID` `HATENA_BLOG_DOMAIN` `HATENA_API_KEY` を定義)。新しいセッションでは `source .secrets/hatena.env` してから使う。ファイルが無い場合はユーザーにはてなブログの詳細設定→AtomPubのAPIキーを再度聞くこと。
- `scripts/extract-post-html.sh <slug> [出力ファイル]` — `content/posts/<slug>.md` を非minifyビルドしてレンダリング済みHTML本文を取り出し、画像等の相対パス(`/images/...`)を `https://kingsworksub-jpg.github.io/...` の絶対URLに変換して出力する。**「※この記事はStudio Notesからの転載です」のような転載元注釈は付けない(2026-09-17、ユーザー指示で削除・今後も禁止)**。
- **はてなでの画像の回り込み(2026-10-01、ユーザー指示で永続化)**: `extract-post-html.sh` は抽出した本文を `hatena_banner.py`(商品バナーのインライン化)→ `scripts/hatena_figures.py` の順に通す。`hatena_figures.py` は `<figure class="photo photo--left|right">` に `float:left|right;width:220px;max-width:42%` などのインラインstyleを付け、img を幅100%、figcaption・credit を小さい文字にし、図版がある記事だけ h2/h3 に `clear:both` を付けて本文末尾に clear 用の div を足す(図版の無い記事は無変更)。はてなはインラインstyleを保持することを確認済み。冪等(style付きの figure は触らない)なので、新規投稿(`post-to-hatena.sh`)でも更新(`update-hatena-post.sh`)でも `extract-post-html.sh` の出力をそのまま渡せばよい。 **2026-10-01 に既存のはてな記事も全件対応済み**: 写真はあるが回り込みの無かった11件はインラインstyleだけを追加、はてな側に写真が1枚も無かった古い本文の83件(ウイスキー・飲料・酒器・機材・比較記事など)は `extract-post-html.sh` で現行の記事から本文を作り直してPUT更新(タイトル・公開状態は維持)。以後、はてなの本文はGitHub Pagesの記事と同じ内容・同じ回り込みになっている。
- **重大バグ修正(2026-09-17)**: この抽出スクリプトのawkロジックが「`post-content md-content`直後の最初の`</div>`で抽出終了」という単純設計だったため、各製品セクション内に`<div class="product-links">...</div>`(入れ子div)を差し込むようになった時点で、**最初の製品セクション(=最初のproduct-linksのdivが閉じた時点)で記事が丸ごと打ち切られる**という致命的なバグを踏んだ(はてなブログの全7記事が症状: 2番目以降のセクション・まとめ表・結論が消えていた)。さらに、開始マーカー行に本文の第一段落が同居している(`<div class="post-content md-content"><p>...`のように同一行)ため、旧ロジックでは**冒頭の第一段落も欠落**していた。修正版はdivのネスト深度を追跡し(`<div`出現で+1、`</div>`出現で-1)、深度が0に戻った時点(=post-content自身の閉じタグ)でのみ抽出を止める。開始マーカー行の残り部分も正しく本文として取り込む。修正後、`scripts/extract-post-html.sh daw-5choice-2026`で全7つの`<h2>`・divバランス(開閉数一致)を確認済み。**今後 `.product-links` のような入れ子divを本文に追加する変更をするときは、必ずこのスクリプトで抽出テストしてから投稿すること**。
- 2026-09-17: マニュファクチャラー視点の序文への書き換え・`.product-links`写真ギャラリーの追加・所持アピール表現の削除を全7記事に適用し、はてなブログ側も`update-hatena-post.sh`で再同期済み。**注意**: `.product-links`のCSS(`assets/css/extended/product-links.css`)はメインブログにしか効かない。はてな側では画像・リンクはそのまま表示されるがレイアウト(横並びグリッド)は当たらず、縦積みの通常の画像+リンクとして表示される(機能的には問題ないが見た目は簡素)。
- `scripts/post-to-hatena.sh "タイトル" 本文HTMLファイル [draft|publish]` — AtomPub APIへWSSE認証でPOST。`draft` を渡すと下書き、省略(または`publish`)で即時公開。**投稿後にHatenaのレスポンスXMLから実際の`app:draft`値を読み直して、意図通りかを検証してから成功と表示する**(初回テストで`true`/`false`ではなく`yes`/`no`でないと無視される仕様に気づかず誤って即時公開してしまった教訓を反映)。
- 典型的な使い方: `source .secrets/hatena.env && scripts/extract-post-html.sh <slug> /tmp/<slug>.html && scripts/post-to-hatena.sh "記事タイトル" /tmp/<slug>.html publish`
- **シリーズ名の自動選定(2026-11-25、ユーザー指示で10案すべて採用)**: はてな記事には10種類のシリーズ名(`python scripts/hatena_series.py --list` で一覧)から記事内容に最も合うものを自動で付ける。`scripts/hatena_series.py <slug>` で選定結果と全10案のスコアを確認でき、投稿時は `scripts/extract-post-html.sh` の後に `python scripts/hatena_series.py --prepend <slug> /tmp/<slug>.html` を挟むと本文先頭に「シリーズ名 第N回」のバナーが入り、`series` / `series_no` がJSONで返る(冪等)。`platform_sync.py add_hatena()` と `scripts/scheduled/prompts/blog-post.md` の `platforms` に `hatena` が含まれる場合の手順はこの流れに統一済み。**タイトルは変更しない**(`verify()` が exact title で照合するため)。選定した `hatena_series` / `hatena_series_no` は `scripts/post-platforms.json` に記録する。既存記事のタイトル・本文を遡って書き換える必要はない(今後の新規投稿から適用)。
- 2026-09-16に疎通テスト済み(DAW記事を下書き投稿→内容確認→**ユーザー承認後に本公開するか判断**、という運用。デフォルトでは`draft`でテストしてから`publish`に切り替えるのが安全)。
- **GA4導入済み(2026-09-24)**: はてなブログは設定→詳細設定→「解析ツール」→「Google アナリティクス 4 埋め込み」に測定ID `G-EBY0HM3HRM` を保存済み(初回 `G-24HLBTRFJ7` → `G-ZL0DCF6JXB` → `G-EBY0HM3HRM` と同日中に変更)。静的なページHTMLには出ないが(はてなのGTMが動的読み込み)、実ブラウザで `googletagmanager.com/gtag/js?id=G-EBY0HM3HRM` の読み込みを確認済み。**変更はAPI不可なのでダッシュボードから。再設定不要のサイト全体設定・投稿ルーティンへの追加は不要**。
- **2026-09-16、既存6記事を一括で本公開済み**(ユーザー指示「一気に公開しちゃって」)。以後、新しい記事を公開する際は都度この2スクリプトで はてなブログにも転載すること(ロードマップの「拡散投稿」欄も更新する)。
- **重要な教訓**: `post-to-hatena.sh` は常に**新規エントリを作成する**(POST)。すでに投稿済みの記事の内容やタイトルを直しただけのつもりで再度 `post-to-hatena.sh` を叩くと、**同じ記事がもう1本増えて重複投稿になる**(実際に2026-09-16、DAW記事をこれで重複させてしまい、後から気づいてエントリ一覧をAtomPubで取得し直し、古い方を`DELETE`で削除した)。既存記事の内容・タイトルを直したときは、必ず `scripts/update-hatena-post.sh <entry_id> "新タイトル" 新本文.html` で**その記事のentry IDを指定してPUT更新**すること。entry IDが分からない場合は、コレクションのAtomPubフィード(`GET .../atom/entry`)を取得し、`<link rel="edit">` と `<title>` をペアで見て該当記事のIDを特定する。

| 記事 | はてなブログURL | Entry ID(更新に必要) |
| 開発チームの立ち上がりを速める環境構築の設計ガイド2026 | https://kinbro.hatenablog.com/entry/2026/12/27/173634 | 14729835035361501395 |
| ノートPC充電は140Wで必ず速くなるわけではない 100Wとの違いを受け入れ仕様から考える | https://kinbro.hatenablog.com/entry/2026/12/26/010902 | 14729835035360596356 |
|---|---|---|
| 氷の形で変わる溶けにくさ、角氷・球氷・クラッシュアイスの選び分け | https://kinbro.hatenablog.com/entry/2026/12/23/202959 | 14729835035359422066 |
| 赤ワイン750mlに香辛料は何粒、ホットワインの配合を数字で組み立てる | https://kinbro.hatenablog.com/entry/2026/12/05/120900 | 14729835035348879106 |
| 金属板の響きから4本マレットへ、ヴィブラフォンがジャズの主役になるまで | https://kinbro.hatenablog.com/entry/2026/12/05/115938 | 14729835035348875209 |
| Sunoの集団訴訟にThe Chicksら16人、AI音楽の争点は著作権の外へ広がった | https://kinbro.hatenablog.com/entry/2026/12/05/114924 | 14729835035348861556 |
| ヘッドホンスタンドで机に定位置をつくる、埃とケーブルの絡まりを減らす置き方 | https://kinbro.hatenablog.com/entry/2026/12/03/125512 | 14729835035347868839 |
| GEEKOM A9 Maxでソフトシンセ200基は鳴るか、実測値から宅録の可否を読む | https://kinbro.hatenablog.com/entry/2026/12/03/124857 | 14729835035347867080 |
| M5 MacBook AirとUSB-Cハブ・Thunderbolt 4/5の互換性整理：既存機器の流用ポイント | https://kinbro.hatenablog.com/entry/2026/12/02/212239 | 14729835035347606061 |
| 家庭用ルーターのセキュリティを見直す3つの必須設定と古い機器の判断基準 | https://kinbro.hatenablog.com/entry/2026/11/26/120000 | 6802418398322645607 |
| MIDIキーボードのデスク寸法整理 | https://kinbro.hatenablog.com/entry/2026/11/23/202550 | 14729835035342969784 |
| Pi-hole導入ガイド | https://kinbro.hatenablog.com/entry/2026/11/22/074209 | 14729835035342026442 |
| DAW | https://kinbro.hatenablog.com/entry/2026/09/16/200310 | 14945776032078440540 |
| サンプラー | https://kinbro.hatenablog.com/entry/2026/09/16/175527 | 14945776032078470402 |
| MIDIキーボード | https://kinbro.hatenablog.com/entry/2026/09/16/175531 | 14945776032078470419 |
| オーディオI/O | https://kinbro.hatenablog.com/entry/2026/09/16/175534 | 14945776032078470431 |
| アナログターンテーブル | https://kinbro.hatenablog.com/entry/2026/09/16/175537 | 14945776032078470439 |
| スコッチウイスキー | https://kinbro.hatenablog.com/entry/2026/09/16/175540 | 14945776032078470450 |
| Focusrite Scarlett 2i2 深掘り(単発テーマ記事の初回) | https://kinbro.hatenablog.com/entry/2026/09/16/201704 | 14945776032078510345 |
| Technics SL-1200MK7 深掘り | https://kinbro.hatenablog.com/entry/2026/09/17/094413 | 14945776032078691372 |
| Audio-Technica AT-LP120XUSB 深掘り | https://kinbro.hatenablog.com/entry/2026/09/17/094433 | 14945776032078691454 |
| Rega Planar 3 深掘り | https://kinbro.hatenablog.com/entry/2026/09/17/094443 | 14945776032078691554 |
| Pro-Ject Debut Carbon EVO 深掘り | https://kinbro.hatenablog.com/entry/2026/09/17/094453 | 14945776032078691593 |
| Sony PS-LX3BT 深掘り | https://kinbro.hatenablog.com/entry/2026/09/17/094503 | 14945776032078691636 |
| コスパ重視の安ウイスキー10選 | https://kinbro.hatenablog.com/entry/2026/09/17/223231 | 14945776032078925432 |
| サントリー角瓶 深掘り | https://kinbro.hatenablog.com/entry/2026/09/17/223226 | 14945776032078925412 |
| ブラックニッカ クリア 深掘り | https://kinbro.hatenablog.com/entry/2026/09/17/223235 | 14945776032078925462 |
| トリスウイスキー 深掘り | https://kinbro.hatenablog.com/entry/2026/09/17/223244 | 14945776032078925505 |
| ジムビーム ホワイト 深掘り | https://kinbro.hatenablog.com/entry/2026/09/17/223241 | 14945776032078925498 |
| フォアローゼズ イエロー 深掘り | https://kinbro.hatenablog.com/entry/2026/09/17/223224 | 14945776032078925392 |
| バランタイン ファイネス 深掘り | https://kinbro.hatenablog.com/entry/2026/09/17/223238 | 14945776032078925486 |
| カティサーク 深掘り | https://kinbro.hatenablog.com/entry/2026/09/17/223228 | 14945776032078925420 |
| ホワイトホース ファインオールド 深掘り | https://kinbro.hatenablog.com/entry/2026/09/17/223219 | 14945776032078925366 |
| デュワーズ ホワイトラベル 深掘り | https://kinbro.hatenablog.com/entry/2026/09/17/223233 | 14945776032078925440 |
| ジョニーウォーカー レッドラベル 深掘り | https://kinbro.hatenablog.com/entry/2026/09/17/223222 | 14945776032078925374 |
| ウィルキンソン タンサン 深掘り(炭酸飲料シリーズ1本目) | https://kinbro.hatenablog.com/entry/2026/09/18/075054 | 14945776032079085104 |
| ヨサソーダ 深掘り(炭酸飲料シリーズ2本目) | https://kinbro.hatenablog.com/entry/2026/09/18/084248 | 14945776032079097508 |
| OZA SODA 深掘り(炭酸飲料シリーズ3本目) | https://kinbro.hatenablog.com/entry/2026/09/18/104300 | 14945776032079242804 |
| CRYSTAL SPARK グレープソーダ 深掘り(炭酸飲料シリーズ4本目) | https://kinbro.hatenablog.com/entry/2026/09/18/124252 | 14945776032079352661 |
| カナダドライ ジンジャーエール 深掘り(炭酸飲料シリーズ5本目) | https://kinbro.hatenablog.com/entry/2026/09/18/144205 | 14945776032079413222 |
| 伊藤園 ミネラルストロング 深掘り(炭酸飲料シリーズ6本目) | https://kinbro.hatenablog.com/entry/2026/09/18/164514 | 14945776032079524762 |
| 富士山の強炭酸水 深掘り(炭酸飲料シリーズ7本目) | https://kinbro.hatenablog.com/entry/2026/09/18/184231 | 14945776032079558940 |
| 三ツ矢サイダーZERO 深掘り(炭酸飲料シリーズ8本目) | https://kinbro.hatenablog.com/entry/2026/09/18/221832 | 14945776032079620987 |
| キリンレモン 炭酸水 深掘り(炭酸飲料シリーズ9本目) | https://kinbro.hatenablog.com/entry/2026/09/18/224858 | 14945776032079629572 |
| 能作 本錫100%酒器セット 深掘り(酒器シリーズ1本目) | https://kinbro.hatenablog.com/entry/2026/09/19/132413 | 14945776032079837776 |
| サンペレグリノ 深掘り(炭酸飲料シリーズ10本目) | https://kinbro.hatenablog.com/entry/2026/09/19/142329 | 14945776032079851655 |
| 柳宗理デザイン 清酒グラス 深掘り(酒器シリーズ2本目) | https://kinbro.hatenablog.com/entry/2026/09/19/152635 | 14945776032079869167 |
| CRYSTAL SPARK ラムネ 深掘り(炭酸飲料シリーズ11本目) | https://kinbro.hatenablog.com/entry/2026/09/19/172227 | 14945776032079902024 |
| BODUM DOURO 徳利/カラフェ 深掘り(酒器シリーズ3本目) | https://kinbro.hatenablog.com/entry/2026/09/19/182858 | 14945776032079920491 |
| コカ・コーラ ゼロ 深掘り(炭酸飲料シリーズ12本目) | https://kinbro.hatenablog.com/entry/2026/09/19/192204 | 14945776032079935473 |
| KEITH 純チタン おちょこ 酒器 深掘り(酒器シリーズ4本目) | https://kinbro.hatenablog.com/entry/2026/09/19/213034 | 14945776032079974862 |
| ドデカミン 深掘り(炭酸飲料シリーズ13本目) | https://kinbro.hatenablog.com/entry/2026/09/19/223514 | 14945776032079996485 |
| アデリア 津軽びいどろ NEBUTA 酒器セット 深掘り(酒器シリーズ5本目) | https://kinbro.hatenablog.com/entry/2026/09/20/024441 | 14945776032080063857 |
| green cola(グリーンコーラ) 深掘り(炭酸飲料シリーズ14本目) | https://kinbro.hatenablog.com/entry/2026/09/20/032817 | 14945776032080069533 |
| 東洋佐々木ガラス カラフェ・バリエーション 深掘り(酒器シリーズ6本目) | https://kinbro.hatenablog.com/entry/2026/09/20/043212 | 14945776032080073637 |
| リアルゴールド 深掘り(炭酸飲料シリーズ15本目) | https://kinbro.hatenablog.com/entry/2026/09/20/102323 | 14945776032080138929 |
| 田島硝子 金箔富士 冷酒杯(桜) 深掘り(酒器シリーズ7本目) | https://kinbro.hatenablog.com/entry/2026/09/20/133555 | 14945776032080203720 |
| ポッカサッポロ 北海道富良野ホップ炭酸水 深掘り(炭酸飲料シリーズ16本目) | https://kinbro.hatenablog.com/entry/2026/09/20/142138 | 14945776032080215135 |
| 和座の蔵 九谷焼 ぐい呑み 白粒鉄仙 深掘り(酒器シリーズ8本目) | https://kinbro.hatenablog.com/entry/2026/09/20/154055 | 14945776032080237666 |
| モンスターエナジー パイプラインパンチ 深掘り(炭酸飲料シリーズ17本目) | https://kinbro.hatenablog.com/entry/2026/09/20/162418 | 14945776032080259968 |
| ピーコック 真空二重構造 酒器セット 深掘り(酒器シリーズ9本目) | https://kinbro.hatenablog.com/entry/2026/09/20/174248 | 14945776032080283668 |
| サンガリア きれいな炭酸水 深掘り(炭酸飲料シリーズ18本目) | https://kinbro.hatenablog.com/entry/2026/09/20/182254 | 14945776032080296748 |
| 廣田硝子 ちろり(青・中子付き) 深掘り(酒器シリーズ10本目) | https://kinbro.hatenablog.com/entry/2026/09/20/202113 | 14945776032080333833 |
| キレートレモン Wレモン 深掘り(炭酸飲料シリーズ19本目) | https://kinbro.hatenablog.com/entry/2026/09/20/212123 | 14945776032080351881 |
| 高岡漆器 螺鈿ガラス 金杯(万華鏡)桜 深掘り(酒器シリーズ11本目) | https://kinbro.hatenablog.com/entry/2026/09/20/222215 | 14945776032080370631 |
| 神戸居留地 スパークリングウォーター 深掘り(炭酸飲料シリーズ20本目) | https://kinbro.hatenablog.com/entry/2026/09/20/232111 | 14945776032080388905 |
| 大館工芸社 秋田杉 酒器3点セット 深掘り(酒器シリーズ12本目) | https://kinbro.hatenablog.com/entry/2026/09/21/002105 | 14945776032080405656 |
| 三ツ矢サイダー(通常版)深掘り(炭酸飲料シリーズ21本目) | https://kinbro.hatenablog.com/entry/2026/09/21/012339 | 14945776032080416495 |
| 東洋佐々木ガラス 片口 冷酒カラフェ 深掘り(酒器シリーズ13本目) | https://kinbro.hatenablog.com/entry/2026/09/21/022656 | 14945776032080423161 |
| コカ・コーラ アイシー・スパーク from カナダドライ レモン 深掘り(炭酸飲料シリーズ22本目) | https://kinbro.hatenablog.com/entry/2026/09/21/032810 | 14945776032080428751 |
| 国産美濃焼 黒千代香 深掘り(酒器シリーズ14本目) | https://kinbro.hatenablog.com/entry/2026/09/21/042359 | 14945776032080433323 |
| 大塚食品 MATCH(マッチ) 深掘り(炭酸飲料シリーズ23本目) | https://kinbro.hatenablog.com/entry/2026/09/21/052233 | 14945776032080452514 |
| アデリア 津軽びいどろ 片口あじさい 深掘り(酒器シリーズ15本目) | https://kinbro.hatenablog.com/entry/2026/09/21/062443 | 14945776032080467143 |
| カナダドライ ザ・タンサン ストロング 深掘り(炭酸飲料シリーズ24本目) | https://kinbro.hatenablog.com/entry/2026/09/21/072220 | 14945776032080477449 |
| 有田焼 炎華 酒器セット 深掘り(酒器シリーズ16本目) | https://kinbro.hatenablog.com/entry/2026/09/21/082202 | 14945776032080490287 |
| ドデカミンのゼロが好きだと叫びたい 深掘り(炭酸飲料シリーズ25本目) | https://kinbro.hatenablog.com/entry/2026/09/21/092244 | 14945776032080505882 |
| 津軽びいどろ みずばしょう 酒器セット 深掘り(酒器シリーズ17本目) | https://kinbro.hatenablog.com/entry/2026/09/21/112806 | 14945776032080547620 |
| アート・ブレイキーとブルー・ノート黄金時代、ハードバップの熱を名盤でたどる(ジャズ特集3本目) | https://kinbro.hatenablog.com/entry/2026/09/24/124117 | 14945776032081757676 |
| モーダルジャズという挑戦、『Kind of Blue』から『A Love Supreme』へ(ジャズ特集4本目) | https://kinbro.hatenablog.com/entry/2026/09/24/124123 | 14945776032081757708 |
| リズム隊とホーンから知る、ジャズの楽器入門(ジャズ特集5本目) | https://kinbro.hatenablog.com/entry/2026/09/24/232320 | 14945776032081943034 |
| ジャズ名盤入門、最初に聴きたい10枚を時代順に(ジャズ特集6本目) | https://kinbro.hatenablog.com/entry/2026/09/24/233736 | 14945776032081946518 |
| VOX 強炭酸水 コーラフレーバー 深掘り(炭酸飲料シリーズ26本目) | https://kinbro.hatenablog.com/entry/2026/09/26/200122 | 14945776032082692111 |
| Miles Davis『Birth of the Cool』からChet Bakerの西海岸へ、クール・ジャズの時代(ジャズ特集7本目) | https://kinbro.hatenablog.com/entry/2026/09/27/192115 | 14945776032083085599 |
| Charlie ParkerとDizzy Gillespie、ビバップが生まれた1940年代ニューヨークの5年間(ジャズ特集8本目) | https://kinbro.hatenablog.com/entry/2026/09/28/184241 | 14945776032083484010 |
| 「Tank!」から佐世保の喫茶店まで、アニメーションとジャズが出会う場所(テーマ記事「アニメーションとjazz」) | https://kinbro.hatenablog.com/entry/2026/09/29/133345 | 14945776032083816100 |
| Jon Batiste『Black Mozart』と山中千尋25周年、2026年のジャズ新作を聴く | https://kinbro.hatenablog.com/entry/2026/09/30/005218 | 14945776032084075516 |
| Kamasi WashingtonとDinner Partyが拓く、スピリチュアルジャズの新潮流（テーマ記事「モダンジャズの新潮流」） | https://kinbro.hatenablog.com/entry/2026/09/30/092501 | 14945776032084177549 |
| スカーフ一枚で装いが変わる、2026年のスカーフスタイリング | https://kinbro.hatenablog.com/entry/2026/09/30/112243 | 14945776032084327276 |
| B&W 685レビュー、黄色いケブラーコーンが鳴らす英国流の開放感 | https://kinbro.hatenablog.com/entry/2026/10/01/083002 | 14945776032084538870 |
| Cubase Pro 15のスコアエディターを読み解く、Doricoの譜面エンジンと15の新機能 | https://kinbro.hatenablog.com/entry/2026/10/01/092148 | 14945776032084553828 |
| 『CUBASE 15 & 15 PRO ユーザーガイド』を手元に、4週間で1曲を仕上げる | https://kinbro.hatenablog.com/entry/2026/10/01/092155 | 14945776032084553845 |
| 5つのアイテムで組むクラシックスタイル：ライトブルーのシャツとブラウンのサスペンダー | https://kinbro.hatenablog.com/entry/2026/10/01/144357 | 14945776032084657450 |
| ブラックフライデーの買い物計画は10月から始めたほうがいい | https://kinbro.hatenablog.com/entry/2026/10/02/164206 | 14945776032085112463 |
| アイラの南北で変わる煙の色、5つのピート体験 | https://kinbro.hatenablog.com/entry/2026/10/03/132101 | 14945776032085501583 |
| コンデンサーマイク5本比較 — 指向性と電源から選ぶ、宅録の最初の一本 | https://kinbro.hatenablog.com/entry/2026/10/03/152106 | 14945776032085534809 |
| Audacity 4、25年ぶりの全面刷新。Qtエンジンが開く編集の新しい流れ | https://kinbro.hatenablog.com/entry/2026/10/03/172301 | 14945776032085574083 |
| ジャズの名盤リストはなぜ続かないのか、聴く順番と入門書の組み立て方 | https://kinbro.hatenablog.com/entry/2026/10/03/192950 | 14945776032085623091 |
| 6畳10万円の宅録、買う順番を決めるとマイクは3番目になる | https://kinbro.hatenablog.com/entry/2026/10/03/213122 | 14945776032085666324 |
| シェリー樽のスコッチを5本選ぶなら、オロロソとペドロヒメネスの違いから | https://kinbro.hatenablog.com/entry/2026/10/05/005805 | 14945776032086182149 |
| 加水分解でベタつくヘッドホンを、純正パーツ2点で現役に戻す | https://kinbro.hatenablog.com/entry/2026/10/05/073036 | 14945776032086248357 |
| Ableton Live 12のセッションビューが変える作曲の順番 | https://kinbro.hatenablog.com/entry/2026/10/05/092559 | 14945776032086278312 |
| 賃貸の防音は吸音材では解決しない。遮音との違いと、組み立て式ブースの値段 | https://kinbro.hatenablog.com/entry/2026/10/05/131847 | 14945776032086344857 |
| Randy Crawford『Raw Silk』はなぜ11曲中10曲をカヴァーで固めたのか | https://kinbro.hatenablog.com/entry/2026/10/05/152743 | 14945776032086379785 |
| ミックス独学の1か月、同じ曲でEQ・コンプ・リバーブを1週ずつ | https://kinbro.hatenablog.com/entry/2026/10/05/172709 | 14945776032086413296 |
| バーボン5本、甘さを決めるのはライ麦の比率と樽の焼き方 | https://kinbro.hatenablog.com/entry/2026/10/05/190044 | 14945776032086463961 |
| Launchkey MK4に88鍵が加わり、選ぶ基準が鍵数だけになった | https://kinbro.hatenablog.com/entry/2026/10/06/073118 | 14945776032086642903 |
| VocAlign 7のマルチトラック編集でハモリとダブルをまとめて揃える | https://kinbro.hatenablog.com/entry/2026/10/06/092649 | 14945776032086673861 |
| 冬の制作部屋で最初に買うのは暖房ではなく湿度計 | https://kinbro.hatenablog.com/entry/2026/10/06/112855 | 14945776032086708379 |
| 音楽理論を3か月で一周するなら、最初から読む本は1冊だけ | https://kinbro.hatenablog.com/entry/2026/10/06/141943 | 14945776032086751225 |
| モニターヘッドホン5台比較、録りでは耳を塞ぎ、ミックスでは耳を開く | https://kinbro.hatenablog.com/entry/2026/10/09/121119 | 14945776032087902477 |
| ワンルームの狭さを活かす、生活と共存する配信デスクの配置術 | https://kinbro.hatenablog.com/entry/2026/10/09/152111 | 14945776032087960224 |
| Chromeが自動ダウンロードする4GBのGemini Nanoとは何か、オンデバイスAIの仕組みと停止方法 | https://kinbro.hatenablog.com/entry/2026/10/11/115553 | 14945776032088759442 |
| FL Studioに移って最初に戸惑うのは、トラックではなくパターンという単位 | https://kinbro.hatenablog.com/entry/2026/10/09/174142 | 14945776032087999491 |
| モニタースピーカー5台、机の上の低音はバスレフポートの向きで変わる | https://kinbro.hatenablog.com/entry/2026/10/10/121118 | 14945776032088323658 |
| 制作PCのファン音を録音に入れない、静音ケースより先に効く距離とマイクの向き | https://kinbro.hatenablog.com/entry/2026/10/11/121110 | 14945776032088764263 |
| OllamaのVRAM目安は「パラメータ数×0.6GB」から、制作PCで7Bから70Bまでを見積もる | https://kinbro.hatenablog.com/entry/2026/10/12/121128 | 14945776032089192418 |
| Windows 11 26H2で減った起動時メモリ、DAWの制作PCで効く設定と効かない設定 | https://kinbro.hatenablog.com/entry/2026/10/13/121833 | 14945776032089597760 |
| Studio OneがFender Studio Pro 8になって9か月、残った操作と加わったFenderのアンプ | https://kinbro.hatenablog.com/entry/2026/10/14/121304 | 14945776032089993400 |
| Google Flow MusicのVST3/AU書き出し、言葉で作れるのはシンセとエフェクトまで | https://kinbro.hatenablog.com/entry/2026/10/14/201310 | 14945776032090135921 |
| DTMデスクは奥行きで選ぶ。長時間座るための天板の高さと椅子の調整範囲 | https://kinbro.hatenablog.com/entry/2026/10/15/131257 | 14945776032090430709 |
| Kontakt 8は、買った音源を鳴らす人と楽器を組む人で見える画面が違う | https://kinbro.hatenablog.com/entry/2026/10/16/121422 | 14945776032090822856 |
| モニタースピーカーの置き方、6畳なら机を短い壁に向けるところから | https://kinbro.hatenablog.com/entry/2026/10/16/201240 | 14945776032090985503 |
| LUNAは無料でどこまで使えるか。録音から書き出しまで1曲通して、お金が要る4つの地点 | https://kinbro.hatenablog.com/entry/2026/10/17/121151 | 14945776032091325548 |
| 映像編集とDTMを1つの机で兼ねるなら、画面は縦に積んでスピーカーを外へ逃がす | https://kinbro.hatenablog.com/entry/2026/10/18/120943 | 14945776032091739641 |
| ACE Studioの140を超える声に、打ち込んだメロディと歌詞を渡して歌わせる | https://kinbro.hatenablog.com/entry/2026/10/18/201852 | 14945776032091905174 |
| Obsidianのメモはただのテキストファイル。10年後も開ける知識の置き場を作る | https://kinbro.hatenablog.com/entry/2026/10/19/120803 | 14945776032092173922 |
| 無料プラグイン3本でミックスはどこまで作れるか、EQ・コンプ・リバーブを1本ずつ選ぶ | https://kinbro.hatenablog.com/entry/2026/10/20/121506 | 14945776032092677657 |
| ベッドの隣に机を置く4畳半のDTM環境、264cm四方の割り振り方と低音の癖 | https://kinbro.hatenablog.com/entry/2026/10/20/201436 | 14945776032092831462 |
| Max for Liveの使い方は、自作より先にLFOのMapボタンから覚える | https://kinbro.hatenablog.com/entry/2026/10/21/121701 | 14945776032093080191 |
| サイドチェイン・コンプでキックとベースを譲り合わせる、リリースはテンポから逆算する | https://kinbro.hatenablog.com/entry/2026/10/23/074329 | 14945776032094000930 |
| 電源タップを替えてもハムノイズが消えない理由、機材と家電のコンセントの分け方 | https://kinbro.hatenablog.com/entry/2026/10/23/121335 | 14945776032094107745 |
| ノートPC1台でDTMを続けるなら、据え置きから持ち出すのは4つだけ | https://kinbro.hatenablog.com/entry/2026/10/23/202941 | 14945776032094303945 |
| GitHub Actionsの最初の1本は、pushで動かすか時刻で動かすかを決めるところから | https://kinbro.hatenablog.com/entry/2026/10/24/074414 | 14945776032094480809 |
| パスワードマネージャーを乗り換えると、CSVに乗らずに置いていかれるもの | https://kinbro.hatenablog.com/entry/2026/10/24/121328 | 14945776032094573049 |
| Windowsの時短はどこから始めるか、標準のショートカットとランチャーを優先度順に並べる | https://kinbro.hatenablog.com/entry/2026/10/24/201417 | 14945776032094755887 |
| 静電容量無接点のHHKBとREALFORCE、同じ東プレのスイッチでも押下圧と配列で打ち心地が分かれる | https://kinbro.hatenablog.com/entry/2026/10/25/074552 | 14945776032094919275 |
| Pythonの仮想環境、venvとuvの違いは「箱」と「記録」の分担にある | https://kinbro.hatenablog.com/entry/2026/10/25/121415 | 14945776032095011623 |
| 中継機を足すと速度が半分になる理由、メッシュWi-FiとWi-Fi 7のMLOは何を変えたか | https://kinbro.hatenablog.com/entry/2026/10/25/201209 | 14945776032095178260 |
| 3-2-1バックアップをDTMに当てはめる。録った音はクラウドへ、サンプルは手元のHDDへ | https://kinbro.hatenablog.com/entry/2026/10/26/120958 | 14945776032095445388 |
| VS CodeのDev ContainersでPCを汚さない開発環境を作る、devcontainer.jsonは4行から | https://kinbro.hatenablog.com/entry/2026/10/26/201116 | 14945776032095604226 |
| Synologyの2ベイNASを自宅サーバーに、DS225+でスマホの写真とPCのバックアップを1台に集める | https://kinbro.hatenablog.com/entry/2026/10/27/074220 | 14945776032095780281 |
| ミニPCでDTMは足りるのか。Ryzen 7 7730UのGEEKOM A5 2027で、音切れが出る手前の線を引く | https://kinbro.hatenablog.com/entry/2026/10/27/121118 | 14945776032095871739 |
| GitHub CLIでプルリクエストを出す朝、CIを待つ昼、マージする夕方。ghだけで回す一日 | https://kinbro.hatenablog.com/entry/2026/10/27/200930 | 14945776032096036703 |
| Dolby Atmosを自宅で始めるなら、7.1.4chの12本より先にヘッドホンのバイノーラルから | https://kinbro.hatenablog.com/entry/2026/11/05/074835 | 14729835035334002930 |
| uBlock Origin Liteで広告はどこまで消えるか、Manifest V3のChromeに残った機能と手放した機能 | https://kinbro.hatenablog.com/entry/2026/11/05/121349 | 14729835035334077701 |
| Ozone 12のマスタリングアシスタントは提案まで。受け入れる前に聴く低域・音量・ステレオ幅の3か所 | https://kinbro.hatenablog.com/entry/2026/11/05/201603 | 14729835035334292749 |
| Digital Performer 12のチャンクは、映画1本分のキューを1つのファイルに収める | https://kinbro.hatenablog.com/entry/2026/11/06/074520 | 14729835035334470164 |
| Melodyne 5のピッチ補正、ノートの切れ目を直してから音程を揃える3つの手順 | https://kinbro.hatenablog.com/entry/2026/11/06/121643 | 14729835035334603901 |
| デスク裏の配線整理はケーブルトレーから。電源と信号の通り道を分けて、雑音と埃を減らす | https://kinbro.hatenablog.com/entry/2026/11/06/201519 | 14729835035334775155 |
| パスワード流出はHave I Been Pwnedで確かめる。変える順番はメールから | https://kinbro.hatenablog.com/entry/2026/11/07/074227 | 14729835035334961267 |
| モニターアームで画面を浮かせると、机の奥行きとスピーカーの響きはどう変わるのか | https://kinbro.hatenablog.com/entry/2026/11/07/121324 | 14729835035335047053 |
| LM StudioとOllamaは何が違うのか、モデルを画面で選ぶ手軽さと1234番ポートのAPI | https://kinbro.hatenablog.com/entry/2026/11/07/201403 | 14729835035335212934 |
| ポータブルSSDをUSB4にすると音源の読み込みは速くなるのか、10Gbpsと40Gbpsで変わるもの | https://kinbro.hatenablog.com/entry/2026/11/08/074245 | 14729835035335377633 |
| TypeScriptはJavaScriptに何を足すのか、型注釈とtsconfigの最小構成から | https://kinbro.hatenablog.com/entry/2026/11/09/202911 | 14729835035336090943 |
| Cubase 16の新機能は「重ねる」と「分ける」。8層のインストゥルメントスタックと6分割のステム分離 | https://kinbro.hatenablog.com/entry/2026/11/15/121329 | 14729835035338648309 |
| 年末のDTM機材とプラグインの棚卸し | https://kinbro.hatenablog.com/entry/2026/11/16/142653 | 14729835035339177824 |
| 物理セキュリティキーで二段階認証を強固にする：YubiKeyの仕組みと型選び・保存数・予備キーの重要性 | https://kinbro.hatenablog.com/entry/2026/11/17/121500 | 14729835035339743974 |
| Logic Pro 13登場：AIアシスタントと6分割Stem Splitterで音楽制作はどう変わるか | https://kinbro.hatenablog.com/entry/2026/11/18/121402 | 14729835035340266960 |
| 10年ぶりの刷新となったRC-20 Retro Color v2、EchoとVarispeedが広げるローファイ処理 | https://kinbro.hatenablog.com/entry/2026/11/19/201510 | 14729835035340959257 |

### Amebaブログ連携(2026-10-10構築 → 2026-10-11 Amazonリンク問題を解決)

`platforms` に `ameba` が含まれる記事（`gear` / `learning` / `drink*` 等）を `scripts/post-to-ameba.py` でAmebaブログへ全文転載する。
はてな・noteと同じく Playwright で永続プロファイル(`data/ameba_user_data/`、gitignore対象)にログイン状態を保存する方式。

- ログイン初期化: `python scripts/post-to-ameba.py --login`(Edgeが開くので手動ログイン、検知すると自動終了)。
- 下書き保存/公開: `python scripts/post-to-ameba.py --slug <slug> --save|--publish`。
- ブログID: `sfd0501`。公開URLは `https://ameblo.jp/sfd0501/entry-{entry_id}.html`。
- **重要な制約(2026-10-11実測)**: **本文に`amazon.co.jp`への生リンクがあると「投稿する」が失敗する**。
  エラーは記事編集画面に留まるだけで一見成功したように見え、実際は押下後に開く確認ポップアップ(`srventryupdateend.do`)に
  「保存ができませんでした。リンクを削除するかAmeba Pickリンクに差し替えて投稿を行ってください。」と出るだけなので気づきにくい。
- **Ameba Pick 連携(本人が2026-10-11に登録済み。同日中にAmazon画像リンクの自動変換まで実装完了)**:
  `post-to-ameba.py` の `convert_amazon_links_to_pick()` が、本文中の `amazon.co.jp/dp/{ASIN}` リンクが商品画像を
  包んでいる場合、Ameba自身の「pickCreative」アンカー形式(`class="pickCreative"` + `href=""` + `data-df-item-id={ASIN}`
  + `data-item-id="AZ000001"`)に作り替える。**Amebaのページ表示時に自前のJSがこの空hrefを実際の追跡リンクへ解決する**
  (2026-10-11実機確認: クリックで `https://d.odsyms15.com/click?aid=...` を経由し、最終的に
  `amazon.co.jp/dp/{ASIN}?ascsubtag=...&tag=amebablog_st1-22` へ着地。`tag=amebablog_st1-22` はAmeba全体で共有する
  Associatesタグで、`ascsubtag` が投稿者(プレス)に按分する仕組み)。画像の直後に
  「（※画像からAmazonの詳細・購入ページへ移動します）」という小さな注記 `<p>` も挿入する。画像を包んでいない
  Amazonリンク(検索リンクのフォールバック `/s?k=...`、キャプション内の文字リンク、まとめ表など)はASINが取れないので
  従来通りリンクだけ外す(プレーンテキストとして残す)。**figure の中の検索リンクも外すが、その figure には
  `data-pick-skip="1"` を付けて「リンク無しfigureへのASIN自動割当」の対象外にする**(2026-11-14。付けないと
  別商品のASINがその写真に貼られてしまう)。
  - **CKEditorの罠**: `a.setAttribute('href', '')` だけでは効かない。CKEditorは `data-cke-saved-href` 属性に
    元のURLを保持していて `getData()` はそちらを読むため、**`data-cke-saved-href` も明示的に `removeAttribute` する**
    必要がある(これに気づかず最初の実装は`amazon.co.jp`の文字列がシリアライズ後に残り、投稿がエラーになった)。
  - **ASINの調べ方**: Ameba Pick自身の検索API `GET https://blog.ameba.jp/api/pick/items/AZ000001/df_items?q=<キーワード>&category_id=&sort=`
    (ログイン済みブラウザコンテキストの `page.request.get()` で直接叩ける。UIの「アイテムを探す」モーダルより高速・安定)が
    `item_url: "https://www.amazon.co.jp/dp/{ASIN}"` 形式で候補を返す。新しい記事でAmeba Pick対応の商品リンクを使うときは、
    `scripts/post-to-ameba.py` の記事本文生成前に、通常のAmazonアフィリエイトリンク(`/dp/{ASIN}?tag=nakimoto1-22`、
    検索フォールバックではなく実在のASIN)を使っておけば、Ameba側は自動でPick形式に変換される。
  - **UIの「アイテムを探す」モーダルは不安定**: `blog.ameba.jp/ucs/pick/top.do` の「オススメアイテム」→ Amazon タイル
    (`img[src*="stat.amebame.com"][src*="amazon"]` で特定すること。単に `img[src*="amazon"]` だと「お気に入り」欄の
    商品サムネイルに誤爆する)→「アイテムを探す」で検索UIは開くが、アカウントの状態(お気に入り件数など)によって
    タイルの位置や挙動が変わりクリックが不安定。**上記のAPI直叩きのほうが確実**。
  - **CVR最適化（コンバージョン率改善プランA、2026-11-14）**: `scripts/post-to-ameba.py` は投稿本文を組み立てる際に
    `scripts/cvr_optimize.py` の `optimize()` を通す（`--no-cvr` で無効化）。記事の figure・画像URL・既存リンク・
    文体には触れず、次の要素だけをHTMLに挿入する（冪等・`data-cvr` 属性で重複挿入を防ぐ）。
    1. 導入文の直後と `## まとめ` の末尾に、記事内の商品画像＋ASINを使った CTA ブロック（`.cvr-cta-block`）
    2. Amazon商品画像リンクの直後にテキストリンク（`.cvr-text-link`、最大6本）
    3. 価格（`◯円`＋「価格/定価/実売」等）に触れた段落の直後に実売価格の確認を促す注記（1回だけ）
    4. まとめCTAの直前に、サイズ・設置・保証・ランニングコスト等の不安を先回りする短い段落
    - 書き手（`scripts/scheduled/prompts/blog-post.md` の 5c）は実リンクを書くのが原則。`[CTA_BLOCK: 商品名]` /
      `[TEXT_LINK: 表示文 | キーワード]` / `[SUB_LINK: 関連商品名]` を残した場合は `cvr_optimize.py` が解決するが、
      公開Markdownに残すと GitHub Pages にそのまま出るため `validate_post.py` が NG にする。
    - **Ameba では ASIN付きのテキストリンクも Ameba Pick のテキストリンク形式に変換する**（`convert_amazon_links_to_pick()`）。
      検索リンク（`/s?k=`）は ASIN が取れないため従来どおりリンクだけ外れるので、CTA・消耗品リンクにも実在ASINを使う。
      Pick テキストリンクのクリック解決は、次回投稿時に実機で1件確認すること（画像カードと同じ `pickCreative` 機構）。
    - 単体で試す: `python scripts/cvr_optimize.py --platform ameba --json < in.html`（プランAのJSON形式で出力）。
- **モーダルに注意**: ログイン直後やPick登録直後は、エディタを開くたびに「編集途中の記事があります」「AmebaPickからのお知らせ」
  等の `<dialog open>` 要素が毎回出てクリックを妨げる。`dismiss_dialogs()` が開いているダイアログのボタンを順番に押し、
  無ければ Escape で閉じる。
- 「投稿する」のクリックは `button.click()` だけでは反応しないことがあった(force click・座標クリック・JS `.click()` いずれも
  不安定で、何もトーストやエラーも出ないまま編集画面に留まった)。確実だったのは、ボタンを `scroll_into_view_if_needed()` →
  500ms待機 → 通常の `.click()`、かつ `page.context.expect_page()` でポップアップを捕まえて中身を読む方法
  (`click_submit_and_check()` に実装済み)。
- **「投稿する」クリックが別のモーダルに奪われることがある(2026-10-12確認)**: 「カバーを設定してみましょう」(カバー画像の
  案内。初回公開時などに出る)や「編集途中の記事があります。復元しますか？」(直前の失敗試行の自動保存が残っている場合に出る)
  という、`dialog[open]` ではない独自モーダルが「投稿する」クリックの直後に割り込み、確認ポップアップが開かないことがある。
  `click_submit_and_check()` は「投稿する」クリック→ポップアップ待ち(最大4回試行)のループの中で、`カバーなしで投稿する`・
  `復元しない`・`閉じる` のいずれかのボタンが見えたらクリックして再試行する。**まれに、これらのモーダルを閉じた操作自体が
  投稿を完了させ、確認ポップアップが開かないまま編集画面でもブログ管理画面でもない状態になり、スクリプトが失敗と誤判定する
  ことがある**(2026-10-12に実際に発生。`data/ameba_fail.png` のスクリーンショットでブログ管理の記事一覧に投稿済みとして
  表示されていた)。スクリプトが失敗を報告したら、**再投稿する前に `data/ameba_fail.png` と記事一覧(`srventrylist.do`)を
  確認し、実際に投稿済みでないか確かめること**(重複投稿を避けるため)。
- **「投稿する」「カバーなしで投稿する」が synthetic click に反応しなくなった不具合(2026-11-05実測 → 同日修正)**:
  ある時点からAmeba側の挙動が変わり、`locator.click()`(force click含む)では「投稿する」を押しても
  「カバーを設定してみましょう」モーダルが開くだけで、そのモーダルの「カバーなしで投稿する」を押しても
  何も起きず(ポップアップも開かず、記事も作成されない)同じモーダルが延々再提示される状態になった
  (最大8回クリックしても進まないことを確認)。**実際の投稿送信を起こしていたのは「カバーなしで投稿する」
  のクリックそのものだったが、合成クリックイベントではその送信が発火しなかった**。noteの「投稿する」ボタン
  (下記「noteエディタの仕様」参照)と同じ問題で、修正も同じ: `page.mouse.move()`→`down()`→`up()` による
  実座標クリック(`_mouse_click()`)に変更。さらに、どちらのクリック(「投稿する」本体か、モーダルを閉じる
  クリックか)が実際の送信になるか事前にはわからないため、`click_submit_and_check()` は**毎回のクリックを
  `ctx.expect_page()` で包んで**ポップアップの有無を確認するループに変更した(以前は「投稿する」の最初の
  クリックだけを`expect_page`で包んでいたため、本当の送信クリックがモーダル側だった場合にポップアップを
  取りこぼしていた)。
 - **重複投稿事故(2026-11-24)と恒久対策**: 上の「最大4回試行」ロジックが原因で、`カバーなしで投稿する` の
   クリック(実際は送信そのもの)をモーダルを閉じただけと誤判定し、同一記事が複数回投稿された(アードベッグ15年・
   びんのサイダー・ノンアルビールの3組)。さらに確認ポップアップが出ない場合を失敗扱いにしていたため、
   実際には投稿済みなのに再投稿していた。**現在の `click_submit_and_check()` は投稿ボタンを1回だけ押し、
   モーダルは閉じても再クリックしない。成否はポップアップではなく管理画面(`srventrylist.do`)の
   タイトル一致で検証し、見つからなければ失敗とする**。新規投稿前も同名タイトルを管理画面で確認し、
   既存する場合は `--update-entry` か明示的な `--allow-duplicate` を要求する。
   `entry_id` もフォームの隠し値(投稿後に `0` が残ることがある)ではなく一覧で確認したIDを出力する。
- **Amazon検索フォールバックリンクが`<figure>`内の画像を包んでいると変換漏れする不具合(2026-11-05実測 → 同日修正)**:
  `convert_amazon_links_to_pick()`は、ASINが取れない(検索フォールバック`/s?k=...`等の)Amazonリンクを
  プレーンテキスト化して取り除く設計だが、旧実装は`parent.nodeName !== 'FIGURE'`の条件により**`<figure>`
  (商品写真)内の画像を包んでいるリンクだけは除去対象から除外**していた。該当商品の写真に検索フォールバック
  リンクが付いている記事(ASINが特定できなかった複数商品を含む記事)では、生の`amazon.co.jp`リンクが本文に
  残ったまま投稿され、Amebaの「リンクを削除するかAmeba Pickリンクに差し替えて投稿を行ってください」エラーで
  投稿が毎回拒否されていた。`FIGURE`判定の条件を削除し、親要素の種類に関わらず常にリンクを除去(アンラップ)
  するよう修正。
- **画像回り込みがモバイルで崩れる不具合(2026-10-11、ユーザーがスマホのスクショで報告 → 同日中に修正)**: Ameba は保存時に
  `<img>` を自前の遅延読み込みコンポーネントへ自動的に置き換える(`src` をプレースホルダーSVGにし、実URLを`data-src`へ)。
  このときの表示モード(`data-amb-layout`)は、**こちらが付けたインラインCSS(`float:left;width:220px`)ではなく、
  `<img>` の `width`/`height` 属性の値**で決まる。サイト本体の記事は `fetch_image.py` が付ける実寸(例: 750×1000)を
  そのまま `width`/`height` に入れており、GitHub Pages・はてなではCSSが効くので問題ないが、Amebaだけはこれを見て
  `data-amb-layout="fill-width"` を付け、画像を列幅いっぱいに引き伸ばしてしまい、横に回り込むはずの本文と重なって見えた。
  `shrink_figure_img_attrs()` が `.photo` figure内の `<img>` の `width`/`height` 属性を220px相当(アスペクト比維持)に
  縮小してから `setData()` する(サイト本体・はてな向けのmarkdown/HTMLは変更不要、Ameba用のレンダリングだけに適用)。
  **新しいAmeba記事を書くたびに意識する必要はない**(`render_body_html()` 内で自動適用される)。
- **画像の回り込み(float)をAmeba公式広告が覆い隠す不具合(2026-12-06、ユーザー報告のスクリーンショットで発覚 → 同日修正)**:
  上記の220px floatはモバイルの表示崩れは直したが、別の問題が残っていた。Amebaは`in-article-injected-ad-*`
  (SP_InreadPanel/PC_InreadPanel)という広告枠を、本文の文字数オフセットに基づいて記事のDOMへ直接挿入する
  ——このときこちらのfloatがまだ有効かどうかは一切考慮しない。非配置のfloatは「同じ積み重ね文脈内のブロック要素より後、
  インラインレベル要素より前」に描画される(CSS2.1 Appendix E)。AmebaのSP版インリード広告はinline-level(iframe)
  なので、広告の挿入位置がfloat中の画像のY座標と重なると、**広告がfloatの上に描画されて写真の一部を覆い隠す**
  (2026-12-06にモバイルで実機確認: `photo photo--right` の矩形と`in-article-injected-ad-*`の矩形が完全に重なっていた)。
  広告がどの文字数で挿入されるかはこちらで制御できないため、float自体をやめるのが唯一の確実な対策。
  **noteがfloat非対応で縦積みにしている前例(「note は float 非対応のため縦積み(既知の挙動でOK)」)と同じ発想で、
  Amebaもfloatをやめた**。`scripts/ameba_figures.py`(`stack_figures()`)が`.photo photo--left/right`を
  `display:block;max-width:320px;margin:0 auto;text-align:center`の非float・中央寄せブロックに変換し、
  `render_body_html()`は従来の`hatena_figures.py`(float化)ではなくこちらを呼ぶように変更した。
  `shrink_figure_img_attrs()`は廃止ではなく温存(`data/update_amazon_link_articles.py`等の過去の一回限りスクリプトが
  直接importしているため)だが、メインの投稿パイプラインからは呼ばれなくなった。
  **2026-12-06に、当時Ameba配信対象だった全41記事を`--update-entry`で再公開して適用済み**
  (対象は`scripts/post-platforms.json`の`ameba_entry`が設定されている記事。詳細はgit履歴参照)。
  **新しいAmeba記事を書くたびに意識する必要はない**(`render_body_html()` 内で自動適用される)。
- **Amazon誘導リンクが「見た目はテキストだがリンクになっていない」不具合と、バッジ化(2026-12-06、ユーザー報告 → 同日修正)**:
  `convert_amazon_links_to_pick()`は、ASINが取れないAmazonリンク(検索フォールバック`/s?k=...`)を本文から
  **アンラップして剥がす**(Amebaが生リンクを拒否するため)。このため、元記事で特定の実在商品(例: 個別のウイスキー銘柄)を
  指していたのに`/dp/{ASIN}`へ解決されず検索リンクのまま書かれていた箇所は、Ameba上で**ただの地の文**になっていた
  (13記事・49箇所、`islay-malt-5choice-2026`や`sherry-cask-5choice-2026`など5製品比較記事で多かった)。
  Amazon Pickの商品検索API(`GET https://blog.ameba.jp/api/pick/items/AZ000001/df_items?q=<キーワード>`、
  ログイン済みブラウザコンテキストの`page.request.get()`で叩ける)で実在ASINを1件ずつ特定し、
  `content/posts/*.md`の該当リンクを`/dp/{ASIN}?tag=nakimoto1-22`に差し替えた(GitHub/はてなの表示も副次的に改善)。
  2件(カナダ産ライウイスキー「Lot No.40」、「ありまサイダー てっぽう水」)はAmazonに実在商品が見つからず、
  `公式サイトへの通常リンクにする`の既存ルールに従って代替先(`pernod-ricard.com`の公式ブランドページ、
  Rakutenの実店舗ページ)に差し替えた(どちらも生HTMLリンクとして投稿可能なことを実機確認済み。
  `rel`は他の公式サイトリンクと同じ`noopener`のみ、`sponsored`は付けない)。
  併せて、**Amazon誘導リンク全体を「バッジ」化**した(`post-to-ameba.py`の`BADGE_IMAGE_STYLE`/`BADGE_TEXT_STYLE`)。
  商品写真の直後には全幅のオレンジ系グラデーションボタン(🛒 Amazonで見る)、独立した段落のCTAテキストリンクには
  丸ピル型のボタンを付ける(`cvr_optimize.py`の`STYLE["cta"]`も同様にピル化)。まとめ表のセルや文中リンクは
  (崩れるため)対象外——「段落の中身がそのリンクだけ」という条件で判定する。同じASINの誘導が1記事内に複数回出る場合
  (画像直後の自動テキストリンク＋手書きのCTA文など)は、目立つバッジを1個だけに抑え、残りは注記程度に留める
  (`badgedAsins`による簡易な重複排除。Ameba側の表示タイミングにより完全には一致しないことがある)。
  Amazon以外の商品写真(公式サイトリンクなど)にも同じ見た目のバッジ(🔗 公式サイトで見る)を付けて一貫性を持たせた。
  **2026-12-06に全41記事へ適用・再公開済み**。新しい記事を書くたびに意識する必要はない。

| 記事 | Ameba公開URL | entry_id |
|---|---|---|
| ぐい呑みとおちょこの違いを容量・素材で整理、数値に基づく日本酒の器選び | https://ameblo.jp/sfd0501/entry-12986400604.html | 12986400604 |
| ブラッドオレンジはなぜ酸っぱくないのか、冬のカクテルを3通りに割る | https://ameblo.jp/sfd0501/entry-12986346763.html | 12986346763 |
| 国産糖から生まれるPEFボトル、PETリサイクルに10%まで混ぜられる理由 | https://ameblo.jp/sfd0501/entry-12986347026.html | 12986347026 |
| ソニーECM-AX10は、スマホを空間オーディオの録音機にできるか | https://ameblo.jp/sfd0501/entry-12981292027.html | 12981292027 |
| ノンアルコールビール5本、ゼロカロリーをうたうのは2本だけだった | https://ameblo.jp/sfd0501/entry-12981311163.html | 12981311163 |
| ウィルキンソン ジンジャエール辛口が1904年から守る、生姜の辛さの出し方 | https://ameblo.jp/sfd0501/entry-12981373235.html | 12981373235 |
| トレンチからピーコートまで、秋冬のコート5型を肩のラインで選ぶ | https://ameblo.jp/sfd0501/entry-12981373364.html | 12981373364 |
| flowkeyだけにある「待ってくれるモード」、ピアノ練習アプリ3つの続け方 | https://ameblo.jp/sfd0501/entry-12981373491.html | 12981373491 |
| Akai MPK Mini MK4の25鍵でできること、上位機に任せること | https://ameblo.jp/sfd0501/entry-12981382030.html | 12981382030 |
| レコード針は消耗品。寿命1,000時間の目安と、針圧・交換のしかた | https://ameblo.jp/sfd0501/entry-12981475998.html | 12981475998 |
| 炭酸水メーカーは元が取れるのか、ソーダストリームTERRAとE-TERRAのガス代と強さの決め方 | https://ameblo.jp/sfd0501/entry-12981488746.html | 12981488746 |
| WaoNの自動耳コピは答え合わせに使う、ベースからメロディまで耳で取る1か月 | https://ameblo.jp/sfd0501/entry-12981568774.html | 12981568774 |
| ジャズブルースのコード進行は、パーカーの3曲を順に聴けば1週間で耳に入る | https://ameblo.jp/sfd0501/entry-12981659693.html | 12981659693 |
| ローファーかダービーか。紐一本で変わる秋の装いの幅と、靴下の合わせ方 | https://ameblo.jp/sfd0501/entry-12981672863.html | 12981672863 |
| タートルネックとジャケットの重ね着は、ニットのゲージと下襟の開きで決まる | https://ameblo.jp/sfd0501/entry-12981753531.html | 12981753531 |
| ドクターペッパーの23種類のフレーバー、薬局生まれの味がコーラと呼ばれない理由 | https://ameblo.jp/sfd0501/entry-12981847669.html | 12981847669 |
| グレンチェックと千鳥格子を重ねてよいのはどんなときか、柄の大きさと色数で見分ける | https://ameblo.jp/sfd0501/entry-12981859857.html | 12981859857 |
| 家で作るモクテルは、ライム果汁とシロップを同じ量にするところから始まる | https://ameblo.jp/sfd0501/entry-12981943133.html | 12981943133 |
| 缶コーヒー5本を甘さ順に並べる。無糖と微糖を分けるのは100mlあたり糖類2.5gの線 | https://ameblo.jp/sfd0501/entry-12982044521.html | 12982044521 |
| ラムネはびんと缶で何が変わるのか。ビー玉の栓とねじ蓋で5本を比べる | https://ameblo.jp/sfd0501/entry-12982141822.html | 12982141822 |
| アイリッシュウイスキー入門。3回蒸溜は決まりではなく、ポットスチルの個性は生の大麦が作る | https://ameblo.jp/sfd0501/entry-12982371997.html | 12982371997 |
| エナジードリンクのカフェイン量を5本で比べる。1日400mgの上限はモンスター3本目で越える | https://ameblo.jp/sfd0501/entry-12982451423.html | 12982451423 |
| 枡で日本酒を冷やで飲む理由、江戸の量り売りの道具が祝いの器になるまで | https://ameblo.jp/sfd0501/entry-12982479092.html | 12982479092 |
| ジャパニーズウイスキーの蒸溜所を7つ巡る、山崎の霧から余市の石炭の火まで | https://ameblo.jp/sfd0501/entry-12982577944.html | 12982577944 |
| 缶ビールを急いで冷やすなら冷凍庫より塩入りの氷水、数分で済む理由と塩の量 | https://ameblo.jp/sfd0501/entry-12982653114.html | 12982653114 |
| 透明な氷は水ではなく凍る向きで決まる。保冷ボックスで上から凍らせる方向性凍結の手順 | https://ameblo.jp/sfd0501/entry-12982684053.html | 12982684053 |
| ホットワインの鍋は何℃で火から下ろすか。70℃の理由とシナモン・クローブ・オレンジの配合 | https://ameblo.jp/sfd0501/entry-12982760061.html | 12982760061 |
| ボジョレー・ヌーヴォーが軽い理由、ぶどうの粒の中で始まるマセラシオン・カルボニック | https://ameblo.jp/sfd0501/entry-12982860591.html | 12982860591 |
| びんのサイダーはなぜ懐かしい味がするのか。三ツ矢・有馬・養老など5本の甘さと香りを比べる | https://ameblo.jp/sfd0501/entry-12983634709.html | 12983634709 |
| 薩摩切子のぐい呑みは色ガラスが約3mm。削って生まれる「ぼかし」が冷酒の色を変える | https://ameblo.jp/sfd0501/entry-12983635394.html | 12983635394 |
| Compass Boxの「10年物」はなぜ全部10年か、スコッチの年数は最も若い原酒で決まる | https://ameblo.jp/sfd0501/entry-12983708433.html | 12983708433 |
| 魚子・矢来・菊繋ぎ、江戸切子のぐい呑みはカットの名前で光り方が変わる | https://ameblo.jp/sfd0501/entry-12983734526.html | 12983734526 |
| 備前焼のぐい呑みに釉薬がない理由と、酒がまろやかになると言われる仕組み | https://ameblo.jp/sfd0501/entry-12983768235.html | 12983768235 |
| ダイナミックマイク5本比較、話し声も歌も1本で録るなら必要なゲインから選ぶ | https://ameblo.jp/sfd0501/entry-12983859634.html | 12983859634 |
| しぼりたての日本酒は11月から春までしか並ばない。寒造りと火入れ0回の生酒を数字で読む | https://ameblo.jp/sfd0501/entry-12984489443.html | 12984489443 |
| オレンジのキャップだけがホットケースに並ぶ。ホット用ペットボトルが温められる理由 | https://ameblo.jp/sfd0501/entry-12984502731.html | 12984502731 |
| メトロノームに合わせて弾けるのに、録音するとずれて聞こえるのはなぜか | https://ameblo.jp/sfd0501/entry-12984583346.html | 12984583346 |
| コード進行は4つから覚える、度数と機能で耳を分ける学習の順番 | https://ameblo.jp/sfd0501/entry-12984689653.html | 12984689653 |
| 70℃と90℃を使い分ける。温度調節ケトルでお茶・コーヒー・焼酎お湯割りの湯温を設計する | https://ameblo.jp/sfd0501/entry-12984700035.html | 12984700035 |
| マイクプリアンプのゲインを上げると音はどう変わるのか、4機種の設計とスペックから検証する | https://ameblo.jp/sfd0501/entry-12984777895.html | 12984777895 |

### note.com への投稿（2026-09-28 実装、2026-11-28 配信先を個別化）

> **重要(2026-11-28、配信モデル変更)**: note は全記事の必須投稿先ではなくなった。
> 記事の frontmatter `platforms` に `note` が含まれるときだけ `post-to-note.py` を実行する。
> GitHub Actions のデプロイ確認は `platforms` に `github` が含まれる記事だけが対象で、note 投稿の前提条件ではない。
> 有料記事は **note 側を先に確定→（GitHub も選ぶ場合だけ）GitHub に無料部分＋CTA** の順を守る。
> canonical_platform が note の記事では、note 自身が正本なので `convert-to-note.py` は自己リンクを出さない。

note.com には投稿用の公開 API がなく（はてなブログは AtomPub がある）、コマンド1行では投稿できない。
そのため **Chromium の永続プロファイルにログイン状態を保存し、エディタへのキー入力だけを自動化する** 方式で運用する。
**公開まで自動化してするのが既定運用(2026-09-29、ユーザー指示)**。`--publish` で公開まで行い、公開URLが返ったことを確認して完了とする。

- 変換: `python scripts/convert-to-note.py <slug>` → `scripts/note-drafts/<slug>.note.txt`
- 投稿・公開: `python scripts/post-to-note.py --slug <slug> --publish`（`publish_note()` が2段実行し、APIで公開を検証して公開URLを返す）
- **重複・下書き乱立の防止(2026-11-24)**: `post_one()` は新規エディタを開く前に
  `note.com/api/v2/note_list/contents` と `api/v3/notes/<key>` で同名タイトルを確認する。
  公開済みが見つかれば中止し（`--edit-key <key>` で既存記事を更新、明示的に重複を作る場合のみ `--allow-duplicate`）、
  下書きが見つかればその `key` の編集画面を再利用して **新規下書きを作らない**。
  画像取得失敗などの再試行で空下書きが増える問題もこれで防ぐ。
   既存記事チェックは `sync_playwright()` 内で **同じ `page` を渡して** 行うこと。
   別の `sync_playwright()` をネストすると `Sync API inside asyncio loop` で失敗し、
   チェックをすり抜けて新規下書きが作られる（2026-11-24 に実際に発生）。
   画像URLが404でも `paste_image()` が警告を出して続行するので、1枚の失敗で記事全体が止まらない。
   既存下書きを明示して更新する場合は `--edit-key <key> --slug <slug> --publish` を使う。
- **有料記事の扱い（2026-11-17〜）**:
  - note 側で有料ラインを設定したら、必ず `python scripts/note_sync.py sync` で `scripts/note-index.json` を更新する。
    この index が「どの記事が有料か」「有料部分がどこからか」の正本になる。
  - 続いて `python scripts/note_sync.py apply --slug <slug>` を実行する。記事の全文は `scripts/note-full/<slug>.md` に退避され、
    `content/posts/<slug>.md` は **frontmatter＋無料部分＋CTA** に書き換わる。note の区切りと記事の見出しが一致しない場合は、
    書き換えずにエラーで止まる（有料部分を推測で切らない）。
  - `python scripts/note_sync.py check` が 0 件になることを確認する。`validate_post.py` も同じ index を見て、
    有料記事の CTA 欠落・有料見出しの残存・無料記事の本文不足を NG にする。
  - **公開順序（有料記事）**: 記事を `content/posts/` に書く（必要なら `draft: true`）→ note へ全文投稿 → note で有料ラインと価格を設定
    → `note_sync.py sync` →（GitHub も選ぶ場合のみ）`note_sync.py apply` → `draft: false` → GitHub を選ぶなら commit/push して
    `python scripts/hugo_build.py` で確認。**note 側を先に確定させ、GitHub は最後**（先に公開すると有料部分が一瞬露出する）。
    `platforms: ["note"]` なら GitHub の公開手順は不要。
  - 既存の有料記事は 2026-11-17 に `nea-jazz-masters-2026`（200円）へ適用済み。以降の有料記事も同じ手順を必ず通す。
- ログインの初期化（1回のみ）: `python scripts/post-to-note.py --login`
  - ブラウザが開くので手動でログインする。ログイン状態が `data/note_user_data/` に保存される。**cookie が含まれるので `.gitignore` に追記済み**。
- **本文冒頭の「オリジナル記事」は canonical_platform のURL（2026-10-05 追加、2026-11-28 変更）**。`convert-to-note.py` が
  `python scripts/distribution.py url <slug>` と同じ正規URLを出力し、`post-to-note.py` が URL を `<a>` リンクとして貼り付ける
  （note は入力した URL を自動リンクしないため `ORIGINAL_LINE_RE` → `paste_link()`）。末尾の `元記事（ブログ）:` 行も同様。
  **`canonical_platform: note` の記事では、note 自身が正本なので両行とも出さない**（手動で作る場合も同様）。
- 主なオプション:
  - `--all` — `note-drafts/` にある全ファイルを順番に処理
  - `--slug <slug>` — 対象スラッグを1つ指定
  - `--save` — 「下書き保存」まで自動で押す
  - `--publish` — 公開まで自動で押す（既定は押さない）
  - `--img-scale 1` — 画像を「縮小」ボタンで620px→372pxにする（**既定で1**。0指定は全幅）
  - `--no-images` — 画像を挿入せずテキストのみ
  - `--fast` — `insertText` で一括入力（高速だが **Markdown変換が効かない**ので緊急時のみ）
  - `--hold` / `--no-wait` — ブラウザを開いて確認する時間の制御

#### noteエディタの仕様（2026-09-28 実測。修正時に必ず参照すること）

以下はすべて実測値であり、**すべて `post-to-note.py` にコードとして実装済み**。推測でDOMや操作を変えると壊れるので、まずこの節を読むこと。

- **本文は `.ProseMirror[contenteditable="true"]`、幅620px固定**。初期値は `text-align: start`（＝左寄せ）。中央/右揃えは**明示的に選んだときだけ**付く。
- **タイトル欄は `textarea[placeholder="記事タイトル"]`**（`input` ではない）。`fill()` が効く。
- **Enter 1回**は **同じ `<p>` の中に `<br>` が入る**（＝段落が分かれない）。**Enter 2回**で**兄弟の新しい `<p>`** ができる。ブロック境界は必ず **Enter 2回**。
- **`## `（h2）/ `### `（h3）/ リスト / `**x**`（太字）は実キー入力でしか変換されない**。`insertText`（`--fast`）では効かない。
- **`#tag` は実キー入力**（`page.keyboard.type`、delay付き）でチップ化する。
- **`*斜体*` / `_斜体_` は非対応**（「*」が残る）。`convert_italics` で `**ボールド**` に変換して回避している。`# `（h1）と `> `（引用）も非対応。
- **画像は必ず新しい段落の中に貼り付ける**。既存 `<p>` の末尾に貼ると、**後続のテキストがすべて `<figcaption>` の中に入り**、その部分だけ中央寄せになる（`figcaption` の既定が `text-align: center` のため）。
- **画像直後の脱出シーケンス（これ一択）**: `Escape` → `Enter`×2 → `Backspace`。`ArrowDown` は効かない。`Backspace` を落とすと図版直下に空 `<p>` が1個残る。
- **画像前は Enter 1回でよい**。2回にすると図版の前に空 `<p>` が残る。
- **見出し直後の空 `<p>`** は `Enter`×2 → `Backspace` で潰す。
- **画像ツールバーは画像をクリックしないと出ない**。クリック → `button[aria-label="縮小"]` で **620px → 372px**。
- **画像の float（回り込み）は非対応**。`figure` に style を JavaScript で当てても破棄され、「画像の配置」メニューは選択肢が空。**GitHub Pages 側の `photo photo--left/right` による回り込みレイアウトは note では再現できない**ので、note では縦積みのままにする（`assets/css/extended/figures.css` の `max-width` は効かない）。
- **間隔は note の標準余白に任せる**（画像と段落の間36px、見出しの直後18px）。CSS で詰める手段はないので、**空 `<p>`（`<br>`だけ/空白だけ）を残さないこと**だけが間隔対策になる。`remove_empty_paragraphs()`（空段落をクリック → `Backspace`）で入力後に掃除する。

#### 保存前の自動検証（`validate_body()` / `print_validation()`）

投稿処理の最後に自動で走り、NGが出たら `[検証][NG]` を表示する。**公開前に必ず確認すること。**

- **`figcaption` が60文字を超える** → 画像後の本文が `figcaption` に流れ込んでいる
- **`text-align` が `start`/`left` 以外の要素が残存** → 中央/右寄せが混ざっている
- **空 `<p>` が3個以上** → 画像と文字の間隔が異常に広い

`set_text_align()` は「中央/右になっている要素だけ」を1ブロックずつ三クリックして「指定なし（左）」を適用する修復関数。
**全ブロックに一括で適用するとメニューを誤クリックして逆に `center`/`right` を作ってしまう**（実測）ので、**NG として検出されたときだけ修復する**こと。問題がなければ0回で終わる。

#### 下書きの管理（重複防止）

- **`post-to-note.py` は新規下書きを作るコマンド**。既存下書きを修正したいときにそのまま使うと**下書きが複製される**ので、既存下書きは `https://editor.note.com/notes/<key>/edit/` に直接アクセスして編集する。
- **生成した下書きの key は必ず下の表に記録する**。
- **下書きの確認**: `https://note.com/notes?type=draft` に一覧が出る（`button[aria-label$="を編集"]` を持つ行が下書き1件）。**「自分の記事」の件数が想定より多いならテスト書きの残骸が残っているので削除する。**
- **下書きの削除は UI 経由でしかできない**。行の「⋮」メニュー → `削除` → 確認ダイアログの `削除`、または編集画面の「その他」→「削除」→ 確認ダイアログ。**記事 key は `…を編集` を押したときの遷移先 URL**（`https://editor.note.com/notes/<key>/edit/`）から取得する（一覧の行は `a[href]` を持たないため、セレクタでは取れない）。**直接削除 API（`/api/v1/text_notes/<key>`、`/api/v3/text_notes/<key>`、`/api/v1/drafts/<key>`、`/api/v1/text_notes/<key>/destroy`）はすべて CloudFront 403 で拒否される**。行のメニューは `aria-label` 空・`svg` ありの2つ目のボタンなので**行の `button[aria-label]` を数えて「編集」以外のものを押す**（「公開ステータス」や「下書きを保存」は別要素で誤クリックしやすい）。
- **削除の進め方**: 保持したい下書きの key を固定してから、それ以外を下書き一覧から1件ずつ消して、最後に件数とタイトルを再確認する。**タイトルが空の下書きは一覧に現れない**ので、編集画面の「その他」→「削除」で消す（上記「公開の手順に注意点」7番）。
- **2026-09-29 時点の整理結果**: 下書きは **0件**。`アニメーションとジャズ`(n0893de9eb19f) を公開し、残っていた重複下書き3件（ビバップ ×2・クールジャズ ×1）と空下書き `n2b8ea38ece88` を削除済み。公開済4本はすべて `is_published: true` を確認。

| 記事 | note 公開URL | 下書きkey | 状態 |
|---|---|---|---|
| Gerry MulliganとChet Bakerが描いた、西海岸クールジャズの輪郭 | https://note.com/shining_finger01/n/na7db5953140c | `na7db5953140c` | **公開済(2026-12-24・note専用)** |
| 自宅で音の立体感を育てるリスニング環境の整え方 | https://note.com/shining_finger01/n/n94941dcb18a8 | `n94941dcb18a8` | **公開済(2026-12-27・note専用)** |
| 新雪が音を飲み込む朝、雪面と気温が静けさを作る仕組み | https://note.com/shining_finger01/n/n7c8b0f5b0a47 | `n7c8b0f5b0a47` | **公開済(2026-12-05)** |
| 冬の朝、かじかむ手で木製のトグルを紐に通す。海軍の防寒着が街の日常着になるまで | https://note.com/shining_finger01/n/n6e9215c401a0 | `n6e9215c401a0` | **公開済(2026-12-02)** |
| ハードバップとブルー・ノート黄金時代 | https://note.com/shining_finger01/n/n4551a5b4bb6d | `n4551a5b4bb6d` | **公開済(2026-09-29)** |
| ビバップの夜明け — Charlie Parker | https://note.com/shining_finger01/n/n3c57c2555f9a | `n3c57c2555f9a` | **公開済(2026-09-29)** |
| クール・ジャズの時代とChet Bakerの西海岸 | https://note.com/shining_finger01/n/n5cb685647f38 | `n5cb685647f38` | **公開済(2026-09-29)** |
| 2026年ジャズ新作アルバムの現在地 — Jon Batiste『Black Mozart』と山中千尋25周年 | https://note.com/shining_finger01/n/n289ad3de1b0b | `n289ad3de1b0b` | **公開済(2026-09-30)** |
| 「Tank!」から佐世保の喫茶店まで、アニメーションとジャズが出会う場所 | https://note.com/shining_finger01/n/n0893de9eb19f | `n0893de9eb19f` | **公開済(2026-09-29)** |
| Jon Batiste『Black Mozart』と山中千尋25周年、2026年のジャズ新作を聴く | https://note.com/shining_finger01/n/n8e7adda7fe72 | `n8e7adda7fe72` | **公開済(2026-09-29)** |
| Kamasi WashingtonとDinner Partyが拓く、スピリチュアルジャズの新潮流 | https://note.com/shining_finger01/n/n4e882973804f | `n4e882973804f` | **公開済(2026-09-30)** |
| スカーフ一枚で装いが変わる、2026年のスカーフスタイリング | https://note.com/shining_finger01/n/ndee7acba7533 | `ndee7acba7533` | **公開済(2026-09-30)** |
| B&W 685レビュー、黄色いケブラーコーンが鳴らす英国流の開放感 | https://note.com/shining_finger01/n/n4b561c4f324a | `n4b561c4f324a` | **公開済(2026-10-01)** |
| Cubase Pro 15のスコアエディターを読み解く、Doricoの譜面エンジンと15の新機能 | https://note.com/shining_finger01/n/ndf382a00e613 | `ndf382a00e613` | **公開済(2026-10-01)** |
| 『CUBASE 15 & 15 PRO ユーザーガイド』を手元に、4週間で1曲を仕上げる | https://note.com/shining_finger01/n/n09c4734ae7b5 | `n09c4734ae7b5` | **公開済(2026-10-01)** |
| 5つのアイテムで組むクラシックスタイル：ライトブルーのシャツとブラウンのサスペンダー | https://note.com/shining_finger01/n/nb2ef40ad13c4 | `nb2ef40ad13c4` | **公開済(2026-10-01)** |
| ブラックフライデーの買い物計画は10月から始めたほうがいい | https://note.com/shining_finger01/n/n7083ae60e8fb | `n7083ae60e8fb` | **公開済(2026-10-02)** |
| アイラの南北で変わる煙の色、5つのピート体験 | https://note.com/shining_finger01/n/nc416005d7ac6 | `nc416005d7ac6` | **公開済(2026-10-03)** |
| コンデンサーマイク5本比較 — 指向性と電源から選ぶ、宅録の最初の一本 | https://note.com/shining_finger01/n/nc6d45a823803 | `nc6d45a823803` | **公開済(2026-10-03)** |
| Audacity 4、25年ぶりの全面刷新。Qtエンジンが開く編集の新しい流れ | https://note.com/shining_finger01/n/n9511f3aef6fa | `n9511f3aef6fa` | **公開済(2026-10-03)** |
| ジャズの名盤リストはなぜ続かないのか、聴く順番と入門書の組み立て方 | https://note.com/shining_finger01/n/n506db017a9b9 | `n506db017a9b9` | **公開済(2026-10-03)** |
| 6畳10万円の宅録、買う順番を決めるとマイクは3番目になる | https://note.com/shining_finger01/n/n39143518033a | `n39143518033a` | **公開済(2026-10-03)** |
| シェリー樽のスコッチを5本選ぶなら、オロロソとペドロヒメネスの違いから | https://note.com/shining_finger01/n/n5c8b9915d1c1 | `n5c8b9915d1c1` | **公開済(2026-10-05)** |
| 加水分解でベタつくヘッドホンを、純正パーツ2点で現役に戻す | https://note.com/shining_finger01/n/nd679877b72af | `nd679877b72af` | **公開済(2026-10-05)** |
| Ableton Live 12のセッションビューが変える作曲の順番 | https://note.com/shining_finger01/n/n60fe00c14a5d | `n60fe00c14a5d` | **公開済(2026-10-05)** |
| 賃貸の防音は吸音材では解決しない。遮音との違いと、組み立て式ブースの値段 | https://note.com/shining_finger01/n/n188d678db063 | `n188d678db063` | **公開済(2026-10-05)** |
| Randy Crawford『Raw Silk』はなぜ11曲中10曲をカヴァーで固めたのか | https://note.com/shining_finger01/n/n5d91e2846a00 | `n5d91e2846a00` | **公開済(2026-10-05)** |
| ミックス独学の1か月、同じ曲でEQ・コンプ・リバーブを1週ずつ | https://note.com/shining_finger01/n/n185417280087 | `n185417280087` | **公開済(2026-10-05)** |
| バーボン5本、甘さを決めるのはライ麦の比率と樽の焼き方 | https://note.com/shining_finger01/n/n798ebde966de | `n798ebde966de` | **公開済(2026-10-05)** |
| Launchkey MK4に88鍵が加わり、選ぶ基準が鍵数だけになった | https://note.com/shining_finger01/n/n83051f5f5188 | `n83051f5f5188` | **公開済(2026-10-06)** |
| VocAlign 7のマルチトラック編集でハモリとダブルをまとめて揃える | https://note.com/shining_finger01/n/n467e0d2c62a8 | `n467e0d2c62a8` | **公開済(2026-10-06)** |
| 冬の制作部屋で最初に買うのは暖房ではなく湿度計 | https://note.com/shining_finger01/n/n82928b7a1914 | `n82928b7a1914` | **公開済(2026-10-06)** |
| 音楽理論を3か月で一周するなら、最初から読む本は1冊だけ | https://note.com/shining_finger01/n/nda76ef11b9e4 | `nda76ef11b9e4` | **公開済(2026-10-06)** |
| 台湾とインドのウイスキー、熱い土地で樽は速く働く | https://note.com/shining_finger01/n/n497b40b8ae89 | `n497b40b8ae89` | **公開済(2026-10-09)** |
| クラフトコーラの原液は、割る人が最後の調合を担う | https://note.com/shining_finger01/n/nab5ccca204af | `nab5ccca204af` | **公開済(2026-10-09)** |
| 南部鉄器の鉄瓶を燗の湯煎に使うと、なぜ温度が落ちにくいのか | https://note.com/shining_finger01/n/nb82062a6c3ce | `nb82062a6c3ce` | **公開済(2026-10-10)** |
| ウイスキーを年末に贈るなら、化粧箱の1本とアドベントカレンダーは別の買い物 | https://note.com/shining_finger01/n/nd9ffa91f6394 | `nd9ffa91f6394` | **公開済(2026-10-10)** |
| 漆の盃で燗を飲む夜、輪島塗の朱と黒が口当たりを変える | https://note.com/shining_finger01/n/n0a6293f2fc7d | `n0a6293f2fc7d` | **公開済(2026-10-10)** |
| カセットテープはなぜ、すり減る媒体のまま店に戻ってきたのか | https://note.com/shining_finger01/n/n9c0a04c2e3fd | `n9c0a04c2e3fd` | **公開済(2026-10-11)** |
| ハモンドB-3の左手はベースを弾く。ジミー・スミスが変えたジャズオルガン | https://note.com/shining_finger01/n/ne13c53a6690f | `ne13c53a6690f` | **公開済(2026-10-13)** |
| ハロウィンの定番曲、1962年の「Monster Mash」から「Thriller」までの21年 | https://note.com/shining_finger01/n/n180285a0dc9e | `n180285a0dc9e` | **公開済(2026-10-13)** |
| 信楽焼のぐい呑みは、なぜ土のざらつきを残したまま焼かれるのか | https://note.com/shining_finger01/n/n693fb248a69a | `n693fb248a69a` | **公開済(2026-10-14)** |
| Teenage Engineeringがシンセ製造をやめる。OP-1が映していた、曲にならない時間の値打ち | https://note.com/shining_finger01/n/n7e1efb971a38 | `n7e1efb971a38` | **公開済(2026-10-15)** |
| カナディアンウイスキー4本、ライ麦が少なくても「ライ」と呼ばれる造りを飲み分ける | https://note.com/shining_finger01/n/na2cafc0c076f | `na2cafc0c076f` | **公開済(2026-10-16)** |
| 『Oxygène』50周年盤が11月に出る。ジャールが自宅で重ねたシンセの音を、宅録の原点として聴き直す | https://note.com/shining_finger01/n/n11adb9dc9ef1 | `n11adb9dc9ef1` | **公開済(2026-10-17)** |
| 燗酒の温度は5℃刻みで名前が変わる。湯煎・電子レンジ・酒燗器でどこまで狙えるか | https://note.com/shining_finger01/n/nc19d1427034a | `nc19d1427034a` | **公開済(2026-10-17)** |
| エンジェルズシェアで毎年2%ずつ減る樽、熟成は失う時間でもある | https://note.com/shining_finger01/n/nba1ef8ce9ae5 | `nba1ef8ce9ae5` | **公開済(2026-10-17)** |
| 新しいスコッチ蒸溜所は12年を待たずに何を売るのか、ハリス島とウルフバーンの答え | https://note.com/shining_finger01/n/n9eb0336ae6c3 | `n9eb0336ae6c3` | **公開済(2026-10-18)** |
| 1970年代のフュージョンでは、ベースが旋律を歌いシンセが低音を弾いた | https://note.com/shining_finger01/n/n12b64385b528 | `n12b64385b528` | **公開済(2026-10-18)** |
| 修理して使うか、買い替えるか。直す道を選んだとき諦めるものと手元に残るもの | https://note.com/shining_finger01/n/n424e7acc981d | `n424e7acc981d` | **公開済(2026-10-19)** |
| 錫のちろりで燗をつける。陶器の徳利より熱を速く渡す、大阪浪華錫器の酒器 | https://note.com/shining_finger01/n/n09e7f3f9cf03 | `n09e7f3f9cf03` | **公開済(2026-10-20)** |
| コーデュロイの秋冬コーデ、太畝と細畝で印象をどう変えるか | https://note.com/shining_finger01/n/nb8e1c036a264 | `nb8e1c036a264` | **公開済(2026-10-22)** |
| ジャズヴォーカル入門、歌詞より先に「間」を聴く。ビリー・ホリデイからベティ・カーターまで | https://note.com/shining_finger01/n/na9f9ae795627 | `na9f9ae795627` | **公開済(2026-10-22)** |
| ネクタイの結び方4種は、結び目の幅をシャツの襟の開きに合わせて選ぶ | https://note.com/shining_finger01/n/nf4bf43604f12 | `nf4bf43604f12` | **公開済(2026-10-24)** |
| 『A Charlie Brown Christmas』はなぜ毎年12月に戻ってくるのか。ヴィンス・ガラルディのピアノトリオと子どもの合唱 | https://note.com/shining_finger01/n/ncc219902fe94 | `ncc219902fe94` | **公開済(2026-10-25)** |
| 積読は悪くない、読まない本が本棚で果たしている役割 | https://note.com/shining_finger01/n/n49455d90c9ca | `n49455d90c9ca` | **公開済(2026-10-28)** |
| ビル・エヴァンス・トリオの1961年6月25日、ベースが伴奏をやめて会話に加わった日 | https://note.com/shining_finger01/n/nf415df0d93c2 | `nf415df0d93c2` | **公開済(2026-11-05)** |
| ヒッチコック『めまい』のドリーズーム、引きながら寄るカメラが鐘楼の吹き抜けを伸ばした | https://note.com/shining_finger01/n/n7842c49e3a33 | `n7842c49e3a33` | **公開済(2026-11-05)** |
| ジャズ喫茶で黙って聴いた大きな音、スピーカーの前の1時間が残していったもの | https://note.com/shining_finger01/n/nfb01bce8ca20 | `nfb01bce8ca20` | **公開済(2026-11-06・note専用)** |
| 作業中のBGMで、耳は何を聞き流しているのか。歌詞が邪魔をする理由とサティの家具の音楽 | https://note.com/shining_finger01/n/n2d03c336a9af | `n2d03c336a9af` | **公開済(2026-11-06・note専用)** |
| ECMレーベルが録った「沈黙の次に美しい音」、オスロのスタジオと残響の美学 | https://note.com/shining_finger01/n/nf03086ef5afb | `nf03086ef5afb` | **公開済(2026-11-07・note専用)** |
| 日本のジャズは輸入盤のコピーからどう抜け出したか、秋吉敏子・渡辺貞夫から上原ひろみまで | https://note.com/shining_finger01/n/n5cd1fd7d0bce | `n5cd1fd7d0bce` | **公開済(2026-11-07・note専用)** |
| フリージャズの聴き方、オーネット・コールマンが手放した和音と拍のあとに残るもの | https://note.com/shining_finger01/n/nb598edf8f0df | `nb598edf8f0df` | **公開済(2026-11-14・note専用)** |
| 銀幕に息づく即興の輪郭――『Round Midnight』『Bird』『Whiplash』に見る実録と創作の境界 | https://note.com/shining_finger01/n/n129c69a8a1ad | `n129c69a8a1ad` | **公開済(2026-11-18・note専用)** |
| 12月に第九が鳴るまで、1918年の徳島から1万人の合唱へ | https://note.com/shining_finger01/n/na48ef4b73c19 | `na48ef4b73c19` | **公開済(2026-11-16・note専用)** |
| 冬の朝、かじかむ手で木製のトグルを紐に通す。海軍の防寒着が街の日常着になるまで | https://note.com/shining_finger01/n/n6e9215c401a0 | `n6e9215c401a0` | **公開済(2026-12-02・note専用)** |
| 『千と千尋の神隠し』を読み解く、湯屋の建築的着想と名前をめぐる掟 | https://note.com/shining_finger01/n/n458210d703f9 | `n458210d703f9` | **公開済(2026-12-23・note専用)** |

**変換・投稿の追加仕様(2026-10-01)**:
- `convert-to-note.py` は figure のクレジットが `<figcaption>` の内側・直後どちらでも画像を拾う(以前は直後にある形式の図版を丸ごと削除していた)。画像を `<a href="https://www.amazon...">` で包んだ図版は、画像の後に `Amazonで見る: URL` の行を足す(note は画像にリンクを付けられないため)。
- `post-to-note.py` は `Amazonで見る: URL` の行を HTML リンクとしてクリップボード貼付する(`paste_link()`)。note はキー入力した URL を自動リンクしない。
- Markdown の表は note で表示できないので、`convert-to-note.py` が「- 1列目：2列目」(3列以上は「見出し 値 / …」)の箇条書きに変換する。
- ハッシュタグの `&` は除去する(`#B&W` が `#B` になっていた)。一度付いたタグは本文を書き直しても公開設定に残るので、公開設定画面の `[data-has-error] > button`(各タグ)内の `[aria-label="削除"]` で外す。

**noteアカウント**: urlname = `shining_finger01`、nickname = `SF0112`。**公開URLは `https://note.com/shining_finger01/n/<key>`**（nickname ではなく urlname を使う。nickname でアクセスすると404になる）。

**公開状態の確認方法(2026-09-29 実測)**:
- `GET https://note.com/api/v3/notes/<key>` が**ブラウザ内 fetch（`credentials:'include'`）なら取れる**（CORS制約に引っかかるため curl や requests からは不可。Playwright のページ内 evaluate で叩く）。返りの `status` が `published` / `is_published: true` なら公開済み、`note_url` フィールドで公開URLも得られる。
- 自分の記事は `https://note.com/notes` で「公開中」バッジ付き一覧になる。**`?type=draft` は下書き限定に効かない**（公開済みの記事も混ざる）。
- **公開済み記事は「公開に進む」ではなく「更新する」になる**ので、下書きか公開済みかの判定に使える。

**公開の手順に注意点(2026-09-29 実測・重要)**:
1. `公開に進む` を押すと **`/publish/` の公開設定画面に移動するだけ**で、まだ公開されていない。
2. 公開設定画面（`/publish/`）の**右上「投稿する」**を押すのが本番。押すと `note.com/like_reaction_setting?kind=recommend` などに遷移して公開が完了する。
3. **「投稿する」は `get_by_role` だと不安定**（要素が再描画されてdetachedになる）。**JSで要素の座標を取得して `page.mouse.click()` で押す**のが確実。
4. **ハッシュタグ（2026-09-29 実測・訂正）**: 公開した3記事とも、付いているタグは**記事内容を表すものだけ**だった（generic な自動提案タグ `#posts` `#github` 等は**付かなかった**）。実測値:
   - `n4551a5b4bb6d`: `#music` `#BlueNote` `#モダンジャズ` `#ハードバップ` `#artblakey` `#jazzmessengers`
   - `n3c57c2555f9a`: `#music` `#ビバップ` `#CharlieParker` `#DizzyGillespie` `#52ndStreet` `#1940年代のジャズ` `#MintonsPlayhouse`
   - `n5cb685647f38`: `#music` `#MilesDavis` `#ビバップ` `#chetbaker` `#クール・ジャズ` `#BirthOfTheCool` `#WestCoastJazz` `#1950年代のジャズ`

   ただし `#music` は全記事に入るので、記事固有のものを優先したいなら公開前に外す。**API のフィールド名は `title`/`tags` ではない**ので注意（`title` は `name`、タグは `hashtag_notes[].hashtag.name`）。
5. **`post-to-note.py` の `--publish` はこの2段自動化に修正済み(2026-09-29)**。`publish_note()` が「公開に進む」/「更新する」→ `/publish/` 待ち → 「投稿する」の座標クリックまで実行し、最後にブラウザ内 `fetch` で `GET /api/v3/notes/<key>` を叩いて `is_published` を検証してから公開URLを返す。**公開URLが返ってこなければ公開されていない**ので、その場合は手動で公開すること。
   - **下書きkeyの正規表現バグは同日修正済み**: 下書きkeyは `n` 始まり(例 `n0893de9eb19f`)だが `public_note_url()` のURL解析が `r"/notes/([0-9a-f]{12,})"` だったため `--publish` が公開URLを返せなかった。`publish_note()` の `re.search` を `r"/notes/([a-z0-9]{12,})"` に修正し、既存下書き `n0893de9eb19f` の公開 URL 取得を実測確認済み。
   - **既存下書きを公開 liberatingには `--publish` を使わない**: `post-to-note.py` は起動時に `editor.note.com/new` を開くため、下書き公開のために走らせると**新しい下書きがもう1件作られ二重投稿になる**。既存下書きを公開するときは `https://editor.note.com/notes/<key>/edit/` を直接開いて `publish_note(page)` を呼ぶ（2026-09-29、`n0893de9eb19f` の公開はこの経路で実施）。
6. **下書き削除の実測手順(2026-09-29)** — 下書き一覧(`https://note.com/notes?type=draft`)の行は、`…を編集`(`absolute inset-0` の透明オーバーレイ)Besides **`aria-label` を持つ2つ目のボタン(⋮、`aria-label` 空・`svg` あり)** を行メニューを開く。開いたメニューは `role="menuitem"` の `編集` / `複写` / `共有用リンクをコピー` / `削除`。`削除` を押すと **`[role="dialog"]` の確認ダイアログ**が出るので、そこで `削除` を押す。1件消すたびに一覧を再読込し、空になるまで繰り返す。
7. **空の下書きは一覧に出ない**: `editor.note.com/new` を開くと、タイトル・本文が空の下書き（key `n2b8ea38ece88` 等）が作られるが、**タイトルが空なので下書き一覧の行には現れない**。これは編集画面の右上 `その他`(`aria-haspopup="true"`) → `削除`（`class` に `text-text-danger` の `span`）→ 確認ダイアログの `削除` で消す。押すと `https://note.com/notes` に戻る。**`post-to-note.py` を1回動かすたびに空下書きが1件増えるので、作業後に `その他` → `削除` で掃除する**。
8. **削除済み記事キーの API 応答(2026-09-29 実測)**: 削除しても `GET /api/v3/notes/<key>` は HTTP 200 を返し、返りの `status` が **`deleted`** になる(`is_published: false`)。**404 にはならないので、削除判定は「一覧に現れるか」で行う**。


### はてなブログ→X自動投稿パイプライン(旧版、2026-09-29 完全削除。2026-11-04に別実装で再構築済み)

ジャズ記事限定のRSS監視型パイプライン(`scripts/x-autopost/`、`poster.py`/`feed_check.py`/`generate.py`/`scraper.py`等)。
X API利用やOS入力シミュレーション(`pyautogui`/`pyperclip`)を使う旧実装で、2026-09-29にディレクトリ全体を削除した。
**この旧実装は再構築していない**。2026-11-04に復活したX連携は、note/amebaと同じPlaywrightのブラウザ操作方式による
別実装(`scripts/post-to-x.py`、上記「X (Twitter) への投稿」節を参照)で、この旧パイプラインとは無関係。

## デプロイの仕組み

`main` に push すると `.github/workflows/hugo.yml` が `python3 scripts/distribution.py build` を実行し、
**`platforms` に `github` が入っている記事だけ**を Hugo ビルドして GitHub Pages に自動デプロイする。
除外する記事は生の Markdown を書き換えず、deploy 用の一時 `content/` コピーに Hugo の `build: {list/publishResources/render: never}`
を付与して対応する（`scripts/distribution.py prepare_content()`）。ローカル確認は `python scripts/hugo_build.py`
（＝同じフィルタ付きビルド）。cross-post 用のローカル HTML は全記事を対象にする `hugo --minify` をそのまま使う。

**注意**: `hugo.toml` に `timeZone = 'Asia/Tokyo'` を設定済み。これが無いと当日日付の投稿がUTC基準で「未来の記事」判定され、`buildFuture = false` によりビルドから静かに除外されるバグを踏んだことがある(修正済みだが、他サイトで再現する可能性があるので記録)。

## サイト構成・カテゴリ(2026-09-16時点、固定ではない)

`hugo.toml` の `[menu]` で管理。カテゴリを追加したら記事の front matter (`categories: [...]`) とメニューの両方を更新すること。**このリストは今後のジャンル拡張に応じて増減・再編される前提**であり、既存カテゴリに合わないジャンルが来たら新カテゴリを切ってよい。

- `gear` — 機材レビュー(ハードウェア)
- `software` — DTMソフト・Tips
- `setup` — 制作環境公開
- `pc` — PC・周辺機器(2026-10-22追加、hatena向け)
- `dev` — 開発・プログラミング(2026-10-22追加、hatena向け)
- `net` — ネット・自宅サーバー(2026-10-22追加、hatena向け)
- `learning` — スクール・学習
- `whisky` — ウイスキー(音楽と無関係のジャンルもユーザー許可のもとで追加した実績あり)
- `drink` — 飲料(【2026-09-27 廃止】個別深掘りシリーズは終了、カテゴリー自体は残存)
- `sakeware` — 酒器(【2026-09-27 廃止】同上)
- `fashion` — ファッション
- `music` — 音楽
- `essay` — カルチャーエッセイ(2026-10-08新設。note の 14:30 / 18:30 / 21:30 スロットで使う。ウイスキー等の製品カルチャーと違い、
  思考整理・読み物寄りの長文エッセイを担当)
- `film` — 映画・映像(2026-10-22追加、note向け)
- `book` — 読書・文学(2026-10-22追加、note向け)
- `interior` — 住まい・インテリア(2026-10-22追加、note向け)

## 記事の型その1:「5製品比較」フォーマット

いま実績があるのはこの形式だが、お題によっては単発テーマ記事など別の形式もありうる(その場合もリサーチ15サイト以上・文体・引用形式は共通ルールとして踏襲する)。

これまで作った記事(いずれも `content/posts/`):
- `daw-5choice-2026.md` — DAW 5本(Logic Pro / FL Studio / Ableton Live / Cubase / Fender Studio Pro)
- `sampler-5choice-2026.md` — サンプラー 5本(Kontakt 8 / Battery 4 / TAL-Sampler / UVI Falcon / Serato Sample)
- `midi-keyboard-5choice-2026.md` — MIDIキーボード 5本
- `audio-interface-5choice-2026.md` — オーディオI/O 5本
- `turntable-5choice-2026.md` — アナログターンテーブル 5本
- `scotch-whisky-5choice-2026.md` — スコッチウイスキー 5本
- `budget-whisky-10choice-2026.md` — コスパ重視の安ウイスキー10本(角瓶/ブラックニッカ クリア/トリスウイスキー/ジムビーム ホワイト/フォアローゼズ イエロー/バランタイン ファイネス/カティサーク/ホワイトホース ファインオールド/デュワーズ ホワイトラベル/ジョニーウォーカー レッドラベル、2026-09-17。5本ではなく10本の回だが型その1のフォーマットをそのまま踏襲)

**単発の製品深掘り記事(「記事の型その2」、下記参照)**:
- `scarlett-2i2-deep-dive-2026.md` — Focusrite Scarlett 2i2(4th Gen)
- `technics-sl1200mk7-deep-dive-2026.md` — Technics SL-1200MK7(ターンテーブル比較記事の特集5機種、2026-09-17追加)
- `at-lp120xusb-deep-dive-2026.md` — Audio-Technica AT-LP120XUSB(同上)
- `rega-planar3-deep-dive-2026.md` — Rega Planar 3(同上)
- `debut-carbon-evo-deep-dive-2026.md` — Pro-Ject Debut Carbon EVO(同上)
- `sony-pslx3bt-deep-dive-2026.md` — Sony PS-LX3BT(旧PS-LX310BT)(同上)
- `suntory-kakubin-deep-dive-2026.md` / `black-nikka-clear-deep-dive-2026.md` / `suntory-trys-deep-dive-2026.md` / `jim-beam-white-deep-dive-2026.md` / `four-roses-yellow-deep-dive-2026.md` / `ballantines-finest-deep-dive-2026.md` / `cutty-sark-deep-dive-2026.md` / `white-horse-fineold-deep-dive-2026.md` / `dewars-white-label-deep-dive-2026.md` / `johnnie-walker-red-deep-dive-2026.md` — `budget-whisky-10choice-2026.md` 特集10本の深掘り(2026-09-17、リスト記事と同時に執筆)。**タイトルは「全機能解剖」ではなく「{製品名}の味と仕様 — {サブタイトル}」にする**(ウイスキーに「機能」は無いため)。新ジャンルでは対象の性質に合わせてこの部分の語彙も調整してよい。**2026-09-29に「隅から隅まで味わい尽くす」形式からは一括で撤退済み(下記タイトル規則7番)**。
- **ニッカ フロム・ザ・バレルはリサーチ済みだが不採用**: 2026-09-17時点で実勢価格が値上がりし500mlで4,000〜6,000円台まで高騰していたため、「安価」を謳う本リストの趣旨と合わず、代わりにジョニーウォーカー レッドラベルを採用した。同様の「トレンドで名前が挙がったが実際に調べたら前提と合わなかった」ケースなので、対象を機械的に採用せず、リサーチ結果を見て都度取捨選択すること。

**2026-09-17、ユーザー指示「比較記事で特集している製品それぞれの詳細レビュー記事を書いて」**: 比較記事1本につき、特集製品ぶんの単発深掘り記事(「記事の型その2」フォーマット)を追加で書く、というパターンが発生した。今後も同様の指示があれば、対象の比較記事から製品名・ASIN・画像パスをそのまま流用し、各製品について `scripts/oc_research.py --min-sources 10` を実行して個別に深掘りリサーチした上で執筆する。画像・ASINは使い回すため新規ダウンロードは不要。

各記事は共通のフォーマットで作っている:

1. **リサーチ**: 5製品それぞれについて、`scripts/oc_research.py --min-sources 10` を実行して最低8〜10サイトずつ(合計50サイト以上)調査する。日本語DTM/レビューブログ、海外フォーラム(KVR/Gearspace/Reddit等)、公式サイトを横断し、各製品の `facts`（出典URL付き）・`entities`（現行/廃盤/未確認）・`unverified` を構造化して得る。
2. **評価軸(5軸)は製品カテゴリに合わせて設計し直すこと**。ソフトウェアの軸をハードウェアにそのまま流用しない(過去にこれをやって「学習コスト」「制作速度」がターンテーブル記事で不自然と指摘されたことがある)。
   - ソフトウェア(DAW/サンプラー): 学習コスト / 打ち込み・編集 / 制作速度 / 拡張性 / 安定性
   - ハードウェア全般: 学習コスト→**セットアップ**、安定性→**耐久性** に読み替える
   - MIDIキーボード: セットアップ / 演奏性 / **DAW連携** / 拡張性 / 耐久性
   - オーディオI/O: セットアップ / 操作性 / **録音開始** / 拡張性 / 耐久性
   - ターンテーブル: セットアップ / 操作性 / **音質**(←「手軽さ」はセットアップと意味が被るため廃止) / 拡張性 / 耐久性
   - ウイスキー(全く別ジャンルなので軸も総入れ替え): 飲みやすさ / 味わいの複雑さ / コストパフォーマンス / 飲み方の幅 / 入手安定性
   - 新しいジャンルをやるときは、この5パターンを機械的に流用せず、対象の性質に合った軸を都度考えること。
   - **評価軸を紹介する一文で「いつもの」「おなじみの」「今回も」「前回と同じ」のような、過去記事との使い回しを匂わせる表現は使わない(2026-09-18、ユーザー指示)**。例:「軸は今回もおなじみの5つを〜」「軸は前回と同じ考え方を踏襲しつつ〜」は禁止。実際には過去記事と似た発想で軸を組み直していても、その記事単体で完結した書き方にする(例:「軸は、〜という発想で5つに整理した」のように、他記事の存在を前提にしない言い方)。
3. **レーダーチャート**: Python/Node.jsがこの環境に入っていない前提で、`scripts/radar-chart.awk` で直接SVGを生成している(bashのawkコマンドで実行可能)。
   ```bash
   awk -v TITLE="製品名" -v COLOR="#4C6EF5" -v SCORES="4,4,4,3,4" \
       -v LAB0="セットアップ" -v LAB1="操作性" -v LAB2="音質" -v LAB3="拡張性" -v LAB4="耐久性" \
       -f scripts/radar-chart.awk > static/images/radar/product-slug.svg
   ```
   色は5製品で被らないカテゴリカルパレットを使う(例: `#4C6EF5` `#F76707` `#2F9E44` `#E03131` `#7048E8`)。出力先は `static/images/radar/`、記事からは `/images/radar/xxx.svg` で参照。
4. **文体(2026-09-16制定 → 2026-09-18マイルド化)**: 旧ルールは「**太宰治型の自嘲 × 夏目漱石型の皮肉**」だったが、**皮肉が鼻につく・きつすぎるとの指摘を受けて全面的にマイルド化した(2026-09-18)**。過去記事も含め全面的にこの新しい文体で統一している。
   - 皮肉・自嘲は**完全に禁止ではないが、量も強度も大幅に控える**。1記事(5製品分)を通して、軽い自虐や軽いユーモアは1〜2箇所程度に留め、毎段落・毎製品で入れない。「卑屈すぎて笑える」レベルの強い自己卑下、業界やトレンド・宣伝文句への皮肉たっぷりな観察・慇懃無礼な言い回しは書かない。
   - 基調は**素直で丁寧な一人称レビュー**。「〜だと思う」「〜と感じた」「〜が気に入っている」「〜は少し残念だった」のように、率直でフラットな評価を積み重ねる。良い点はふつうに褒め、弱点もふつうに指摘すればよい——わざわざ皮肉や自虐でオブラートに包む必要はない。
   - 完全に無機質・機械的な文章にする必要はなく、多少の人間味・親しみやすさは残してよい(「なるほど」「正直ありがたい」「ここは好みが分かれそう」程度の軽い所感はOK)。ただし「情けない自分語り」や「乾いた皮肉で切り込む」ようなスタイルの型として繰り返し使うのはNG。
   - 製品の性能・スペック・実際の使用感は正確に、しっかり伝えることを最優先する。
   - この文体変更は2026-09-18に全7記事へ適用済み(過去記事の皮肉・自嘲表現を薄める修正)。
   - **他サイトの記事への引用リンクは一切貼らない(2026-09-17、ユーザー指示で従来ルールを撤回)**。旧ルールだった「「」で挟んでmarkdownリンクを貼る」引用形式(`「[引用文](URL)」`)は**廃止**。かつてはこの形式で外部レビュー記事の一言を出典付きで引用していたが、これをやめる。
   - **「あるレビューでは〜」「海外フォーラムでは〜という声も」「〜と評されている」のような、他の記事・レビュー・第三者の声を引き合いに出す言い回しも禁止(2026-09-17)**。record/研究過程を連想させるだけでなく、他人の意見を借りてくる姿勢そのものが「主観的レビュー」というこの記事の建て付けと矛盾するため。
   - 代わりに、**筆者自身の一人称の主観的な感想・評価として書く**。「〜と感じた」「〜だと思う」「〜には正直がっかりした」のように、リンクや出典なしで、自分の体験・印象として言い切る文体に統一する。事実(スペック・仕様・価格等)は出典なしでそのまま地の文で書いてよいが、「良い/悪い」の評価・感想の部分は必ず筆者の主観として書く。
   - **旧ルール(廃止済み・参考): 英語ソースは訳してから引用**というルールがあったが、上記の通り引用形式自体を廃止したため意味を失った。英語の海外情報を参考にすること自体は禁止していないが、それを「引用」の形で出典付きに見せず、あくまで筆者が理解した内容を自分の言葉(日本語)で語ること。
   - 事実誤認に注意 — リサーチで「トレンドとして挙げた製品が実は存在しない/旧モデルだった」というケースが複数回あった(例: 「Battery 5」は2026年時点で未発売→実在する Battery 4 に差し替えて執筆、Studio One→Fender Studio Pro改名、Steinberg UR22C→YAMAHA URX22C改名、Sony PS-LX310BTは生産終了で後継機PS-LX3BT/LX5BTに言及)。こういう「trending」指定は鵜呑みにせず必ず現行モデルかどうか確認する。
   - **「記事を自動生成している」と分かるような表現は使わない(2026-09-16、ユーザー指示)**。「(60以上の)ページを読み込んで」のような、人間の読書行為というよりプログラムのデータ処理を連想させる言い回しが該当。「読みあさって」「目を通して」「読み漁って」のような、人間が実際に読んだと感じられる自然な表現に置き換えること。同様に「情報を収集した」「検索した結果」「エージェント」「生成した」等、AI/自動化を匂わせる語彙全般を避ける。リサーチの量や執念は書いてよいが、あくまで「筆者本人が読んだ」体で書く。
   - **製品の所持について、肯定・否定どちらの方向にも言及しない(2026-09-16制定 → 2026-09-17に改訂)**。記事で取り上げる製品は「筆者が実際に持っている」という前提で書くが、これは暗黙の前提であって、**わざわざ「持っている」「買った」「ライセンスを買い揃えた」のように所持を主張する一文を入れる必要はない**。同様に「買ってもいないのに」「まだどれも買っていない」のような未所持ネタも禁止(こちらは2026-09-16から変更なし)。要するに、所持の話題そのものに触れない。自嘲のネタにしたい場合は所持と無関係な切り口(決断力のなさ、腕前の低さ、時間の使い方等)を使う。
   - **記事の情報源・リサーチ方法に関する記述は一切しない(2026-09-17、ユーザー指示)**。「〜のレビュー・フォーラム・公式資料に目を通して」「〜のページを読みあさって」「調べ方だけは変えなかった」のような、外部サイトを調査・参照したことをほのめかす表現は書かない(導入部・結びとも)。理由は2つ: (1) 上記の「製品は所持している前提」と矛盾する(所有者が今さら60サイトも読み込む必要はない)。(2) 情報源についての言及そのものが「記事を作るプロセス」を意識させてしまう。記事末尾の「本記事の引用は、記事中にリンクした各サイトの記述を参考にしています」のような締めの一文も同様の理由で削除済み・今後も付けない。ただし本文中の個別の引用(「[引用文](URL)」形式でのリンク付き引用)自体は今まで通り使ってよい——禁止なのはあくまで「情報源全体に関するメタ的な言及」。
   - **「実際に◯◯してみた」という言い回しは使わない(2026-09-18、ユーザー指示)**。「実際に使い込んで、その謳い文句がどこまで本当か確かめてみた」「実際に飲み比べて、その謳い文句を確かめてみた」のような、導入部の定型句として毎記事使っていたパターンを禁止する。同様に「〜してみた」で締める体験談風の言い切りも避け、素直に「〜を比較する」「〜を見ていく」のような言い方にする。
5. **まとめ表**: 各記事の末尾、結論(「それで、結局どれを選べばいいのか」)の直前に `## まとめ` という見出し(2026-09-18改訂: 従来の`## まとめ一覧`から「一覧」を削除)で、製品を縦・評価軸を横に並べたMarkdownテーブルを入れる(ユーザー指定のフォーマット)。テーブルが横に長くなるので `assets/css/extended/tables.css` で横スクロール対応済み。**製品名のセルはAmazonアソシエイトリンクにする(2026-09-18、ユーザー指示)**: `| [製品名](https://www.amazon.co.jp/dp/{ASIN}?tag=nakimoto1-22) | 4 | ... |` の形式。Amazonに商品が無い場合(公式サイトのみの製品)は、その製品セクションで使っている公式サイトのURLをリンク先にする。
5b. **アフィリエイト画像リンクの配置場所とデザイン(2026-09-17制定 → 2026-09-18再改訂・必須)**: **記事冒頭にまとめて並べない**。各製品の見出し(`## 製品名 — 一言`)の直後・レーダーチャート画像の前に、その製品1個ぶんだけのリンクを差し込む(5製品比較記事なら記事内5箇所、10製品なら10箇所に分散)。**デザインは固定サイズの横長バナー型リンク`.product-banner`**(2026-09-18改訂: 画像のみのフルワイドリンク`.product-links`から変更。型その2の単発深掘り記事で先に採用した`.product-banner`を型その1の比較記事にも統一適用)。`assets/css/extended/product-links.css`で定義、幅468px×高さ120px固定、左に商品写真・右に商品名+「Amazonで見る」CTAテキスト:
   ```markdown
   ## 製品名 — 一言

   <a class="product-banner" href="https://www.amazon.co.jp/dp/{ASIN}?tag=nakimoto1-22">
   <img src="/images/products/{slug}.png" alt="{製品名}">
   <span class="product-banner-info">
   <span class="product-banner-name">{製品名}</span>
   <span class="product-banner-cta">Amazonで見る →</span>
   </span>
   </a>

   ![{製品名}の使いやすさレーダーチャート](/images/radar/{slug}.svg)

   - 学習コスト 4 / ...
   ```
   - **旧`.product-links`/`.product-link`クラス(画像のみのフルワイドリンク)は型その1・型その2どちらでも新規に使わない**。ただしCSS自体は後方互換のため`product-links.css`に残してある。
   - 画像は `static/images/products/` に保存。各社**公式サイト**のproduct/heroイメージ(og:imageタグや直接のimgタグから取得)を1商品につき1枚ダウンロードして使う。Amazon商品ページの画像は使わない(規約上グレーなため)。
   - Amazonに商品が無い場合は `href` を公式サイトのURLにする(タグなし)。この場合、直後に「(Amazonに単体販売の取り扱いなし)」等の一行注記を添える。
   - **記事末尾の`🛒 [Amazonで見る(...)](...)`という文字だけのリンクは廃止**。バナーリンクが同じ役割を果たすので二重に置かない。
   - 新しい記事を書くたびに、各製品セクションの見出し直後にこのブロックを追加すること。
   - **はてなブログ側のバナー(2026-09-19、ユーザー指示で修正)**: はてなにはこのサイトのCSSが効かず、何もしないと`<img>`が原寸の特大表示になる。対策として、はてなに出すHTMLは`scripts/extract-post-html.sh`が`scripts/hatena_banner.py`を通して、バナーの`<a>`・`<img>`・各`<span>`に**インラインstyleと`width="120" height="120"`**を付与する(サイトと同じ468×120px、画像120×120px。記事のmarkdown側は`.product-banner`のまま変更不要)。**新規投稿・更新では必ず`extract-post-html.sh`経由でHTMLを作ること(手書きのHTMLを`post-to-hatena.sh`に渡さない)**。公開済みのはてな記事を全件まとめて再同期したいときは`scripts/.venv/Scripts/python.exe scripts/fix-hatena-banners.py`(ドライラン)→`--apply`(冪等・タイトル等は変更しない)。2026-09-19に既存40記事を修正済み。
   - **2026-09-18時点で全ての既存記事(型その1の7本・型その2の16本、計40+32=72箇所)にこの`.product-banner`デザインを適用済み**。
6. タイトルに「五番勝負」のような対決煽り文句は**使わない**(ユーザーが明示的に削除を指示した)。
   - **ありきたりな定型句もタイトルに使わない(2026-09-29、ユーザー指示)**。特に**「{対象}を隅から隅まで味わい尽くす」**(および「隅から隅まで」「味わい尽くす」の変形)は全面禁止**。同じ型をそのまま数十本に貼り付けただけ&$%に見え、1本1本に中身が無い。
7. **タイトルは記事ごとに言い回しを変える(2026-10-01、ユーザー指示「タイトルの言い回しが単調」で全面改訂)**。以前は「{製品名}を全機能解剖 — 」「{対象}の味と仕様 — 」「{対象}の仕様と使い方 — 」「{テーマ}の現在地 — 」「{ジャンル}を{数}本徹底比較 — 」という固定の型+「 — 詩的サブタイトル」で統一していたが、数十本並ぶと単調だという指摘を受け、**2026-10-01に公開済み90本すべてのタイトルを刷新した**(OG画像90枚再生成、本文中の旧タイトル参照も置換、はてな・noteも同期)。
   - **上記の固定の型(全機能解剖/味と仕様/仕様と使い方/の現在地/徹底比較)は新規に使わない**。「 — 」で前後に分ける形も多用しない。
   - 1本ごとに、その記事でいちばん伝えたい切り口から書く。書き方は混ぜる: 問いかけ(「バランタイン ファイネスはなぜ世界2位のスコッチになれたのか」)、製品名+一言の主張(「Rega Planar 3が半世紀守る「軽さと剛性」の設計思想」)、情景から入る(「禁酒法時代を生き延びた甘口、カナダドライ ジンジャーエール」)、数字を入れる(「Newportは72年目、Montreuxは60年目。2026年のジャズフェスティバルを巡る」)、使い方を示す(「廣田硝子のちろりで燗をつける、大正の灯りを写した耐熱ガラス」)。
   - **直近の記事のタイトルと同じ構文を続けない**。書く前に `content/posts/` の最近のタイトルを数本見て、構文が重ならないようにする。
   - 何を扱う記事か(製品名・テーマ)は必ず入れ、検索キーワードは先頭30〜35文字に収める。比較記事は件数(「5台比較」など)を入れる。
   - **2026-09-29 に過去記事54本のタイトルから「隅から隅まで味わい尽くす」を撤去済み**。以后この表現を新規に使わないこと。

## 記事の型その2:「単発製品深掘り」フォーマット

1製品だけを掘り下げる形式。既存の比較記事(型その1)で特集した製品について、後から個別に深掘り記事を追加するケース(2026-09-17、ユーザー指示)と、最初から単発で書くケース(Scarlett 2i2の初回テスト投稿)の両方がある。

これまで作った記事は「ロードマップ」セクション内の「単発の製品深掘り記事」一覧を参照。

1. **リサーチ**: 対象1製品につき `scripts/oc_research.py --min-sources 10` を実行し、最低10サイト以上を調査する。比較記事のときと同様、海外(英語)ソースを優先的に含める。比較記事からの追加執筆であれば、製品名・ASIN・商品画像パス(`static/images/products/`)は使い回してよく、新規ダウンロードは不要。
2. **見出し構成**: 5軸評価やレーダーチャートは使わない(1製品のみのため比較の意味がない)。代わりに、製品の側面ごとに見出しを切る(例: 筐体・外観、駆動方式、操作系、接続性、価格・現行性など、対象に応じて自由に設計する)。
3. **アフィリエイト画像リンク(2026-09-18再改訂)**: 記事全体に**2箇所**分散して配置する(3箇所→2箇所に変更。目安は「序文直後」と「価格・現行性など購入判断に近いセクションの前後」の2箇所)。**デザインも変更**: 型その1で使っている`.product-links`(画像のみのフルワイドリンク)ではなく、**固定サイズの横長バナー型リンク**`.product-banner`(`assets/css/extended/product-links.css`で定義、幅468px×高さ120px固定、左に商品写真・右に商品名+「Amazonで見る」CTAテキスト)を使う。型その1(5/10製品比較記事)の`.product-links`は従来通り画像のみのフルワイドリンクのまま変更しない——**この変更は型その2(単発深掘り記事)限定**。マークアップ:
   ```html
   <a class="product-banner" href="https://www.amazon.co.jp/dp/{ASIN}?tag=nakimoto1-22">
   <img src="/images/products/{slug}" alt="{製品名}">
   <span class="product-banner-info">
   <span class="product-banner-name">{製品名}</span>
   <span class="product-banner-cta">Amazonで見る →</span>
   </span>
   </a>
   ```
   ASINと画像パスは冒頭のものを使い回してよい。**2026-09-18時点で全16本の型その2記事(音響機材6本+ウイスキー10本)にこの新デザイン・2箇所配置を適用済み**。
4. **文体・引用ルールは型その1と完全に共通**: 皮肉・自嘲はマイルドに(1記事1〜2箇所まで)、他サイトへの引用リンク・第三者への意見の帰属(「あるレビューでは」等)・特定の媒体名(What Hi-Fi誌、Stereophile誌等)を主観の裏付けとして名指しすることも禁止——リサーチで得た情報は必ず筆者自身の一人称の感想として書き直す。「実際に◯◯してみた」も禁止。所持については触れない。情報源・リサーチ方法への言及もしない。
5. **タイトル**: 型その1の7番を参照(記事ごとに言い回しを変える。「全機能解剖」の型は2026-10-01に廃止)。
6. **後継機・生産終了への注意**: 特集製品がすでに生産終了・後継機に切り替わっている場合(例: Pro-Ject Debut Carbon EVO→Debut EVO 2、Sony PS-LX310BT→PS-LX3BT)は、タイトルや本文で現行モデルとの関係を明記し、比較記事側の表記と矛盾しないようにする。

## トップページ(検索・フィルタ機能)

`layouts/index.html` でテーマの標準ホームページを完全に上書きしている。実装済み機能:
- キーワード全文検索(タイトル+本文、ヒット箇所ハイライト)
- カテゴリ絞り込み(チップボタン、`hugo.toml` の `[menu]` に合わせて `CATEGORY_LABELS` オブジェクトで日本語ラベルに変換)
- 並び替え(新着順/古い順/**閲覧数順**)

データソースは `layouts/index.json`(テーマ標準の `index.json` を上書きし、`date` `categories` `key` フィールドを追加)。`key` は `kingsworksub-jpg-studionotes-{ファイル名スラッグ}` の形式。

**閲覧数カウンター**: 無料の公開カウンターAPI [countapi.mileshilliard.com](https://countapi.mileshilliard.com/)(旧 countapi.xyz の後継、認証・登録不要、名前空間なしでキー文字列のみ)を使用。
- 記事ページ側: `layouts/partials/extend_head.html` で `.../api/v1/hit/{key}` を叩いてカウントを増やし、`.post-meta` に閲覧数を追記。
- トップページ側: `.../api/v1/get/{key}` で現在値を読み取り(インクリメントしない)、一覧の表示・ソートに使用。
- このサービスが将来落ちても、閲覧数が0表示になるだけでサイト自体は壊れない設計。

## マネタイズ状況(進行中)

- **Amazon アソシエイト**: 登録・承認済み。トラッキングID(アソシエイトID)は **`nakimoto1-22`**。リンク形式: `https://www.amazon.co.jp/dp/{ASIN}?tag=nakimoto1-22`。
  - 2026-09-16時点で、全6記事・30商品に商品リンクを挿入済み(各商品セクション末尾、`---` 区切りの直前に `🛒 [Amazonで見る(製品名)](...)` の形式で設置)。
  - うち25本はAmazon.co.jpの実商品ページへのアフィリエイトリンク。残り5本(Logic Pro、Fender Studio Pro、Battery 4、TAL-Sampler、UVI Falcon)はAmazon.co.jpに一致する商品ページが無い/バージョンが古いため、`🛒 [公式サイトで見る(製品名)](...)` として公式サイトへのリンクにしてある(タグなし、アフィリエイト対象外)。
  - ターンテーブルのSony PS-LX310BTは生産終了のため後継機 PS-LX3BT のAmazonリンクに差し替え済み。
  - まだ本承認(180日以内に3件の適格販売)は達成していない可能性がある。ステータスはaffiliate.amazon.co.jpの管理画面で確認。
- **Google AdSense**: 未申請。今後の予定。
- **プライバシーポリシー/運営者情報ページ**: `content/privacy-policy.md` / `content/operator.md` を作成済み、フッターからリンク。Amazonアソシエイト参加者である旨を明記済み(承認後に「予定」→「参加者です」に文言更新済み)。

## サイト運営タスク(コンテンツ以外)

- Amazon アソシエイトの本承認状況(3件の適格販売)を確認
- Google AdSense申請
- 記事数を増やす(記事数が多いほどAmazon審査・AdSense審査に有利)
- 新しい記事を書いたら、その記事にも同じ形式(`🛒 [Amazonで見る(製品名)](https://www.amazon.co.jp/dp/{ASIN}?tag=nakimoto1-22)`)でリンクを追加すること
- 「5製品比較」形式で書く場合は、このドキュメントの「評価軸」セクションの考え方(カテゴリごとに軸を作り直す)を踏襲すること
