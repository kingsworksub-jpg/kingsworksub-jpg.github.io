# P5 週次SEOレポート

- 生成: 2026-12-14 18:19 JST
- 記事数: **356本** / 合計ビュー: **4,098**（前回比 **+241**）
- 比較元: 2026-12-07

## Amazon アソシエイト（前回回収値のまま）

- period: Oct 21 2026 〜 Nov 19 2026 / 過去30日間
- clicks: 223
- orders: 0
- cvr: 0.00%
- revenue: 0
- approval_status: 直近30日で注文0件。180日以内3件の本承認には至っていない可能性が高い（管理画面に明示表示なし）
- 更新: `python scripts/amazon-associates-probe.py --collect-only`（ローカルのみ）

## GA4（Data API 実数値・直近30日）

- screenPageViews: **2078**
- activeUsers: **1171**
- eventCount: **5917**
- sessions: **1483**
- keyEvents: **10**
- GitHub Pages のみ: pageviews **319** / activeUsers **219**

| hostName | pageviews | activeUsers |
|---|---:|---:|
| `ameblo.jp` | 1131 | 576 |
| `kinbro.hatenablog.com` | 628 | 376 |
| `kingsworksub-jpg.github.io` | 319 | 219 |
- ブログ記事のみ (`/posts/`): pageviews **137** / activeUsers **101**

主要イベント件数（30日）: affiliate_click 0 / internal_link_click 15 / site_search 0 / article_progress 59 / article_read 10 / outbound_click 0
- ⚠️ `affiliate_click` が0件です。DebugViewでタグ発火を確認してください

| pagePath | pageviews | activeUsers |
|---|---:|---:|
| `/sfd0501/` | 760 | 458 |
| `/` | 300 | 93 |
| `/sfd0501/entry-12985467222.html` | 36 | 22 |
| `/sfd0501/entry-12984700035.html` | 31 | 15 |
| `/sfd0501/entry-12986400604.html` | 29 | 16 |
| `/sfd0501/entrylist.html` | 28 | 23 |
| `/entry/2026/12/05/120900` | 23 | 14 |
| `/entry/2026/11/29/121254` | 20 | 14 |
| `/archive/2026/12/02` | 18 | 18 |
| `/sfd0501/page-2.html` | 18 | 7 |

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
| `canada-dry-ginger-ale-deep-dive-2026` | 20 | +4 |
| `cassette-tape-revival-2026` | 14 | +4 |
| `canned-coffee-5choice-2026` | 60 | +3 |
| `record-stylus-lifespan-guide-2026` | 44 | +3 |
| `windows-11-26h2-memory-daw-2026` | 34 | +3 |
| `crystal-spark-grape-deep-dive-2026` | 26 | +3 |
| `desk-cable-tray-power-signal-2026` | 15 | +3 |
| `kirin-lemon-sparkling-deep-dive-2026` | 14 | +3 |
| `windows-asio-wasapi-latency-troubleshooting` | 11 | +3 |
| `canada-dry-tansan-strong-deep-dive-2026` | 10 | +3 |

## 次のP1候補（未バックフィル・ビュー順 Top20）

| slug | ビュー | Amazonリンク |
|---|---:|---:|
| `scarlett-2i2-deep-dive-2026` | 34 | 1 |
| `windows-11-26h2-memory-daw-2026` | 34 | 4 |
| `statement-hat-trend-2026` | 31 | 2 |
| `scotch-whisky-5choice-2026` | 30 | 5 |
| `technics-sl1200mk7-deep-dive-2026` | 30 | 1 |
| `mitsuya-cider-zero-deep-dive-2026` | 29 | 1 |
| `arita-enka-sake-set-deep-dive-2026` | 28 | 1 |
| `nousaku-tin-sake-set-deep-dive-2026` | 28 | 1 |
| `modern-spiritual-jazz-2026` | 27 | 3 |
| `bottled-cider-5choice-2026` | 26 | 3 |
| `cool-jazz-birth-of-the-cool` | 26 | 2 |
| `crystal-spark-grape-deep-dive-2026` | 26 | 1 |
| `jazz-instruments-guide` | 26 | 4 |
| `jazz-listening-guide-2026` | 26 | 4 |
| `2026-jazz-new-albums-jon-batiste-chihiro-yamanaka` | 25 | 2 |
| `bebop-52nd-street-nights` | 25 | 4 |
| `coca-cola-zero-deep-dive-2026` | 25 | 1 |
| `jazz-style-menswear-2026` | 25 | 3 |
| `ableton-live-12-session-view-2026` | 24 | 5 |
| `at-lp120xusb-deep-dive-2026` | 24 | 1 |

## 商品リンクなしの高ビュー記事 Top10

| slug | ビュー |
|---|---:|
| `chrome-mv3-ublock-origin-lite-2026` | 31 |
| `digital-performer-12-chunks-2026` | 24 |
| `logic-pro-mac-songwriting-2026` | 20 |
| `hello` | 19 |
| `free-plugin-mix-eq-comp-reverb-2026` | 16 |
| `shiboritate-sake-winter-namazake-2026` | 14 |
| `hibp-password-breach-check-order-2026` | 12 |
| `izotope-ozone-12-master-assistant-2026` | 12 |
| `vocalign-7-multitrack` | 12 |
| `audacity-4-guide-2026` | 11 |

## 今週のアクション

1. Amazon数値を更新する（上記コマンド）
2. P1候補の上位10本へCVRパーツを適用する:

   ```bash
   python scripts/cvr_backfill_md.py --apply --slugs scarlett-2i2-deep-dive-2026,windows-11-26h2-memory-daw-2026,statement-hat-trend-2026,scotch-whisky-5choice-2026,technics-sl1200mk7-deep-dive-2026,mitsuya-cider-zero-deep-dive-2026,arita-enka-sake-set-deep-dive-2026,nousaku-tin-sake-set-deep-dive-2026,modern-spiritual-jazz-2026,bottled-cider-5choice-2026
   ```

3. Search Consoleにデータが溜まってきたら `p0-metrics.py --sc scripts/p0-sc.csv` で順位/クエリを統合
