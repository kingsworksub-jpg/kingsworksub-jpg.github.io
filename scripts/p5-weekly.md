# P5 週次SEOレポート

- 生成: 2026-12-21 09:07 JST
- 記事数: **356本** / 合計ビュー: **4,684**（前回比 **+586**）
- 比較元: 2026-12-14

## Amazon アソシエイト（前回回収値のまま）

- period: Oct 21 2026 〜 Nov 19 2026 / 過去30日間
- clicks: 223
- orders: 0
- cvr: 0.00%
- revenue: 0
- approval_status: 直近30日で注文0件。180日以内3件の本承認には至っていない可能性が高い（管理画面に明示表示なし）
- 更新: `python scripts/amazon-associates-probe.py --collect-only`（ローカルのみ）

## GA4（Data API 実数値・直近30日）

- screenPageViews: **2220**
- activeUsers: **1402**
- eventCount: **6412**
- sessions: **1681**
- keyEvents: **14**
- GitHub Pages のみ: pageviews **291** / activeUsers **224**

| hostName | pageviews | activeUsers |
|---|---:|---:|
| `ameblo.jp` | 995 | 506 |
| `kinbro.hatenablog.com` | 934 | 672 |
| `kingsworksub-jpg.github.io` | 291 | 224 |
- ブログ記事のみ (`/posts/`): pageviews **117** / activeUsers **94**

主要イベント件数（30日）: affiliate_click 0 / internal_link_click 20 / site_search 0 / article_progress 81 / article_read 14 / outbound_click 0
- ⚠️ `affiliate_click` が0件です。DebugViewでタグ発火を確認してください

| pagePath | pageviews | activeUsers |
|---|---:|---:|
| `/sfd0501/` | 669 | 399 |
| `/` | 272 | 85 |
| `/entry/2026/12/05/120900` | 42 | 29 |
| `/sfd0501/entry-12985467222.html` | 36 | 22 |
| `/sfd0501/entry-12986400604.html` | 34 | 20 |
| `/sfd0501/entrylist.html` | 28 | 24 |
| `/sfd0501/entry-12984700035.html` | 25 | 11 |
| `/entry/2026/11/29/121254` | 20 | 14 |
| `/archive/2026/12/02` | 18 | 18 |
| `/entry/2026/11/16/142653` | 18 | 18 |

## データ鮮度（7日基準）

- ❌ /home/runner/work/kingsworksub-jpg.github.io/kingsworksub-jpg.github.io/scripts/p0-amazon.json: 生成時刻が不明（未生成またはメタ欠落）（7日を超えていたら要再取得）

## P4 計測の確認チェック

- [ ] GA4 カスタム定義（10個）が登録済みか: `article_slug` / `link_source` / `asin` / `ascsubtag` / `article_group` / `link_type` / `tracking_id` / `link_url` / `progress_percent` / `search_term`（`content_group` は予約語のため非使用）
- [ ] キーイベント `affiliate_click` / `article_read` が登録済みか
- [ ] 「探索」で `affiliate_click` × `記事Slug` が見えているか
- [ ] Amazonリンクの `ascsubtag=kingsworksub-jpg-<slug>` を1件確認したか
- [ ] 内部リンク・サイト内検索・読了イベントがリアルタイムで見えるか

## 先週比で伸びた記事 Top10

| slug | ビュー | 増分 |
|---|---:|---:|
| `suntory-kakubin-deep-dive-2026` | 23 | +23 |
| `peacock-acf38-sake-set-deep-dive-2026` | 14 | +14 |
| `dr-pepper-23-flavors-deep-dive-2026` | 7 | +7 |
| `scotch-whisky-5choice-2026` | 35 | +5 |
| `dtm-backup-3-2-1-ssd-hdd-cloud-2026` | 5 | +5 |
| `jazz-masterpieces-beginner` | 23 | +4 |
| `satsuma-kiriko-guinomi-bokashi-2026` | 20 | +4 |
| `cafe-jazz-lounge-piano-2026` | 16 | +4 |
| `background-music-focus-listening-2026` | 12 | +4 |
| `nearfield-monitors-5choice-2026` | 12 | +4 |

## 次のP1候補（未バックフィル・ビュー順 Top20）

| slug | ビュー | Amazonリンク |
|---|---:|---:|
| `scarlett-2i2-deep-dive-2026` | 36 | 1 |
| `scotch-whisky-5choice-2026` | 35 | 5 |
| `windows-11-26h2-memory-daw-2026` | 35 | 4 |
| `statement-hat-trend-2026` | 32 | 2 |
| `technics-sl1200mk7-deep-dive-2026` | 32 | 1 |
| `mitsuya-cider-zero-deep-dive-2026` | 31 | 1 |
| `nousaku-tin-sake-set-deep-dive-2026` | 30 | 1 |
| `arita-enka-sake-set-deep-dive-2026` | 29 | 1 |
| `modern-spiritual-jazz-2026` | 29 | 3 |
| `jazz-instruments-guide` | 28 | 4 |
| `jazz-listening-guide-2026` | 28 | 4 |
| `ableton-live-12-session-view-2026` | 27 | 5 |
| `bebop-52nd-street-nights` | 27 | 4 |
| `bottled-cider-5choice-2026` | 27 | 3 |
| `coca-cola-zero-deep-dive-2026` | 27 | 1 |
| `crystal-spark-grape-deep-dive-2026` | 27 | 1 |
| `jazz-style-menswear-2026` | 27 | 3 |
| `2026-jazz-new-albums-jon-batiste-chihiro-yamanaka` | 26 | 2 |
| `bourbon-5choice-2026` | 26 | 6 |
| `cool-jazz-birth-of-the-cool` | 26 | 2 |

## 商品リンクなしの高ビュー記事 Top10

| slug | ビュー |
|---|---:|
| `chrome-mv3-ublock-origin-lite-2026` | 33 |
| `digital-performer-12-chunks-2026` | 25 |
| `logic-pro-mac-songwriting-2026` | 21 |
| `free-plugin-mix-eq-comp-reverb-2026` | 19 |
| `hello` | 19 |
| `shiboritate-sake-winter-namazake-2026` | 16 |
| `izotope-ozone-12-master-assistant-2026` | 13 |
| `vocalign-7-multitrack` | 13 |
| `windows-asio-wasapi-latency-troubleshooting` | 13 |
| `audacity-4-guide-2026` | 12 |

## 今週のアクション

1. Amazon数値を更新する（上記コマンド）
2. P1候補の上位10本へCVRパーツを適用する:

   ```bash
   python scripts/cvr_backfill_md.py --apply --slugs scarlett-2i2-deep-dive-2026,scotch-whisky-5choice-2026,windows-11-26h2-memory-daw-2026,statement-hat-trend-2026,technics-sl1200mk7-deep-dive-2026,mitsuya-cider-zero-deep-dive-2026,nousaku-tin-sake-set-deep-dive-2026,arita-enka-sake-set-deep-dive-2026,modern-spiritual-jazz-2026,jazz-instruments-guide
   ```

3. Search Consoleにデータが溜まってきたら `p0-metrics.py --sc scripts/p0-sc.csv` で順位/クエリを統合
