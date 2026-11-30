# P5 週次SEOレポート

- 生成: 2026-11-30 11:24 JST
- 記事数: **325本** / 合計ビュー: **3,519**（前回比 **+225**）
- 比較元: 2026-11-23

## Amazon アソシエイト（前回回収値のまま）

- period: Oct 21 2026 〜 Nov 19 2026 / 過去30日間
- clicks: 223
- orders: 0
- cvr: 0.00%
- revenue: 0
- approval_status: 直近30日で注文0件。180日以内3件の本承認には至っていない可能性が高い（管理画面に明示表示なし）
- 更新: `python scripts/amazon-associates-probe.py --collect-only`（ローカルのみ）

## GA4（Data API 実数値・直近30日）

- screenPageViews: **2549**
- activeUsers: **1924**
- eventCount: **7805**
- sessions: **2162**
- keyEvents: **0**
- GitHub Pages のみ: pageviews **1349** / activeUsers **1224**

| hostName | pageviews | activeUsers |
|---|---:|---:|
| `kingsworksub-jpg.github.io` | 1349 | 1224 |
| `ameblo.jp` | 1122 | 651 |
| `kinbro.hatenablog.com` | 78 | 49 |
- ブログ記事のみ (`/posts/`): pageviews **232** / activeUsers **176**

主要イベント件数（30日）: affiliate_click 0 / internal_link_click 0 / site_search 0 / article_progress 0 / article_read 0 / outbound_click 0
- ⚠️ `affiliate_click` が0件です。DebugViewでタグ発火を確認してください

| pagePath | pageviews | activeUsers |
|---|---:|---:|
| `/sfd0501/` | 768 | 483 |
| `/` | 111 | 38 |
| `/sfd0501/entry-12984700035.html` | 28 | 12 |
| `/sfd0501/entrylist.html` | 26 | 22 |
| `/sfd0501/entry-12985467222.html` | 25 | 16 |
| `/sfd0501/entry-12983785056.html` | 19 | 16 |
| `/posts/digital-performer-12-chunks-2026/` | 16 | 14 |
| `/sfd0501/entry-12983697400.html` | 15 | 8 |
| `/sfd0501/page-2.html` | 15 | 9 |
| `/sfd0501/entry-12984512324.html` | 13 | 10 |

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
| `synology-ds225plus-photo-backup-nas-2026` | 18 | +6 |
| `piano-practice-apps-3choice-2026` | 81 | +4 |
| `sodastream-terra-carbonation-guide-2026` | 51 | +4 |
| `bottled-cider-5choice-2026` | 22 | +4 |
| `two-factor-auth-migration-guide` | 14 | +4 |
| `metronome-rhythm-practice-2026` | 12 | +4 |
| `desk-cable-tray-power-signal-2026` | 11 | +4 |
| `highball-bubbles-soda-ice-2026` | 7 | +4 |
| `beaujolais-nouveau-third-thursday` | 4 | +4 |
| `home-router-security-guide-2026` | 4 | +4 |

## 次のP1候補（未バックフィル・ビュー順 Top20）

| slug | ビュー | Amazonリンク |
|---|---:|---:|
| `scarlett-2i2-deep-dive-2026` | 30 | 1 |
| `scotch-whisky-5choice-2026` | 29 | 5 |
| `windows-11-26h2-memory-daw-2026` | 29 | 4 |
| `nousaku-tin-sake-set-deep-dive-2026` | 28 | 1 |
| `mitsuya-cider-zero-deep-dive-2026` | 27 | 1 |
| `statement-hat-trend-2026` | 27 | 2 |
| `technics-sl1200mk7-deep-dive-2026` | 27 | 1 |
| `arita-enka-sake-set-deep-dive-2026` | 26 | 1 |
| `modern-spiritual-jazz-2026` | 26 | 3 |
| `2026-jazz-new-albums-jon-batiste-chihiro-yamanaka` | 24 | 2 |
| `cool-jazz-birth-of-the-cool` | 24 | 2 |
| `jazz-shoes-trend-2026` | 24 | 1 |
| `ableton-live-12-session-view-2026` | 23 | 5 |
| `coca-cola-zero-deep-dive-2026` | 23 | 1 |
| `crystal-spark-grape-deep-dive-2026` | 23 | 1 |
| `jazz-instruments-guide` | 23 | 4 |
| `jazz-listening-guide-2026` | 23 | 4 |
| `jazz-style-menswear-2026` | 23 | 3 |
| `at-lp120xusb-deep-dive-2026` | 22 | 1 |
| `bebop-52nd-street-nights` | 22 | 4 |

## 商品リンクなしの高ビュー記事 Top10

| slug | ビュー |
|---|---:|
| `chrome-mv3-ublock-origin-lite-2026` | 25 |
| `digital-performer-12-chunks-2026` | 23 |
| `hello` | 18 |
| `logic-pro-mac-songwriting-2026` | 18 |
| `free-plugin-mix-eq-comp-reverb-2026` | 14 |
| `hibp-password-breach-check-order-2026` | 10 |
| `shiboritate-sake-winter-namazake-2026` | 10 |
| `vocalign-7-multitrack` | 10 |
| `audacity-4-guide-2026` | 9 |
| `izotope-ozone-12-master-assistant-2026` | 9 |

## 今週のアクション

1. Amazon数値を更新する（上記コマンド）
2. P1候補の上位10本へCVRパーツを適用する:

   ```bash
   python scripts/cvr_backfill_md.py --apply --slugs scarlett-2i2-deep-dive-2026,scotch-whisky-5choice-2026,windows-11-26h2-memory-daw-2026,nousaku-tin-sake-set-deep-dive-2026,mitsuya-cider-zero-deep-dive-2026,statement-hat-trend-2026,technics-sl1200mk7-deep-dive-2026,arita-enka-sake-set-deep-dive-2026,modern-spiritual-jazz-2026,2026-jazz-new-albums-jon-batiste-chihiro-yamanaka
   ```

3. Search Consoleにデータが溜まってきたら `p0-metrics.py --sc scripts/p0-sc.csv` で順位/クエリを統合
