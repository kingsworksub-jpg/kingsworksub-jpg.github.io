# P5 週次SEOレポート

- 生成: 2026-12-07 11:14 JST
- 記事数: **339本** / 合計ビュー: **3,857**（前回比 **+338**）
- 比較元: 2026-11-30

## Amazon アソシエイト（前回回収値のまま）

- period: Oct 21 2026 〜 Nov 19 2026 / 過去30日間
- clicks: 223
- orders: 0
- cvr: 0.00%
- revenue: 0
- approval_status: 直近30日で注文0件。180日以内3件の本承認には至っていない可能性が高い（管理画面に明示表示なし）
- 更新: `python scripts/amazon-associates-probe.py --collect-only`（ローカルのみ）

## GA4（Data API 実数値・直近30日）

- screenPageViews: **2246**
- activeUsers: **1349**
- eventCount: **6578**
- sessions: **1639**
- keyEvents: **8**
- GitHub Pages のみ: pageviews **697** / activeUsers **574**

| hostName | pageviews | activeUsers |
|---|---:|---:|
| `ameblo.jp` | 1332 | 726 |
| `kingsworksub-jpg.github.io` | 697 | 574 |
| `kinbro.hatenablog.com` | 217 | 49 |
- ブログ記事のみ (`/posts/`): pageviews **206** / activeUsers **151**

主要イベント件数（30日）: affiliate_click 0 / internal_link_click 7 / site_search 0 / article_progress 43 / article_read 8 / outbound_click 0
- ⚠️ `affiliate_click` が0件です。DebugViewでタグ発火を確認してください

| pagePath | pageviews | activeUsers |
|---|---:|---:|
| `/sfd0501/` | 859 | 526 |
| `/` | 227 | 59 |
| `/sfd0501/entry-12985467222.html` | 36 | 22 |
| `/sfd0501/entry-12984700035.html` | 31 | 15 |
| `/sfd0501/entrylist.html` | 31 | 26 |
| `/sfd0501/entry-12986400604.html` | 26 | 13 |
| `/sfd0501/page-2.html` | 21 | 11 |
| `/sfd0501/entry-12983785056.html` | 17 | 14 |
| `/sfd0501/entry-12986346763.html` | 17 | 15 |
| `/sfd0501/entry-12984512324.html` | 16 | 11 |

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
| `sony-ecm-ax10-spatial-mic-2026` | 9 | +9 |
| `green-cola-deep-dive-2026` | 19 | +6 |
| `winter-desk-condensation-guide-2026` | 5 | +5 |
| `chrome-mv3-ublock-origin-lite-2026` | 29 | +4 |
| `bottled-cider-5choice-2026` | 26 | +4 |
| `synology-ds225plus-photo-backup-nas-2026` | 22 | +4 |
| `monitor-placement-room-tuning-6jo-2026` | 15 | +4 |
| `cubase-16-new-features-2026` | 12 | +4 |
| `home-mocktail-soda-syrup-2026` | 10 | +4 |
| `home-router-security-guide-2026` | 8 | +4 |

## 次のP1候補（未バックフィル・ビュー順 Top20）

| slug | ビュー | Amazonリンク |
|---|---:|---:|
| `scarlett-2i2-deep-dive-2026` | 32 | 1 |
| `windows-11-26h2-memory-daw-2026` | 31 | 4 |
| `mitsuya-cider-zero-deep-dive-2026` | 29 | 1 |
| `scotch-whisky-5choice-2026` | 29 | 5 |
| `statement-hat-trend-2026` | 29 | 2 |
| `nousaku-tin-sake-set-deep-dive-2026` | 28 | 1 |
| `technics-sl1200mk7-deep-dive-2026` | 28 | 1 |
| `arita-enka-sake-set-deep-dive-2026` | 27 | 1 |
| `bottled-cider-5choice-2026` | 26 | 3 |
| `modern-spiritual-jazz-2026` | 26 | 3 |
| `cool-jazz-birth-of-the-cool` | 25 | 2 |
| `2026-jazz-new-albums-jon-batiste-chihiro-yamanaka` | 24 | 2 |
| `coca-cola-zero-deep-dive-2026` | 24 | 1 |
| `jazz-instruments-guide` | 24 | 4 |
| `jazz-listening-guide-2026` | 24 | 4 |
| `jazz-shoes-trend-2026` | 24 | 1 |
| `taiwan-india-whisky-climate-2026` | 24 | 3 |
| `ableton-live-12-session-view-2026` | 23 | 5 |
| `at-lp120xusb-deep-dive-2026` | 23 | 1 |
| `bebop-52nd-street-nights` | 23 | 4 |

## 商品リンクなしの高ビュー記事 Top10

| slug | ビュー |
|---|---:|
| `chrome-mv3-ublock-origin-lite-2026` | 29 |
| `digital-performer-12-chunks-2026` | 23 |
| `hello` | 19 |
| `logic-pro-mac-songwriting-2026` | 19 |
| `free-plugin-mix-eq-comp-reverb-2026` | 15 |
| `hibp-password-breach-check-order-2026` | 12 |
| `shiboritate-sake-winter-namazake-2026` | 12 |
| `izotope-ozone-12-master-assistant-2026` | 11 |
| `audacity-4-guide-2026` | 10 |
| `vocalign-7-multitrack` | 10 |

## 今週のアクション

1. Amazon数値を更新する（上記コマンド）
2. P1候補の上位10本へCVRパーツを適用する:

   ```bash
   python scripts/cvr_backfill_md.py --apply --slugs scarlett-2i2-deep-dive-2026,windows-11-26h2-memory-daw-2026,mitsuya-cider-zero-deep-dive-2026,scotch-whisky-5choice-2026,statement-hat-trend-2026,nousaku-tin-sake-set-deep-dive-2026,technics-sl1200mk7-deep-dive-2026,arita-enka-sake-set-deep-dive-2026,bottled-cider-5choice-2026,modern-spiritual-jazz-2026
   ```

3. Search Consoleにデータが溜まってきたら `p0-metrics.py --sc scripts/p0-sc.csv` で順位/クエリを統合
