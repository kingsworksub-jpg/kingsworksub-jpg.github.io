# P5 週次SEOレポート

- 生成: 2026-12-28 09:32 JST
- 記事数: **375本** / 合計ビュー: **4,986**（前回比 **+302**）
- 比較元: 2026-12-21

## Amazon アソシエイト（前回回収値のまま）

- period: Oct 21 2026 〜 Nov 19 2026 / 過去30日間
- clicks: 223
- orders: 0
- cvr: 0.00%
- revenue: 0
- approval_status: 直近30日で注文0件。180日以内3件の本承認には至っていない可能性が高い（管理画面に明示表示なし）
- 更新: `python scripts/amazon-associates-probe.py --collect-only`（ローカルのみ）

## GA4（Data API 実数値・直近30日）

- screenPageViews: **1897**
- activeUsers: **1251**
- eventCount: **5647**
- sessions: **1515**
- keyEvents: **16**
- GitHub Pages のみ: pageviews **235** / activeUsers **191**

| hostName | pageviews | activeUsers |
|---|---:|---:|
| `kinbro.hatenablog.com` | 987 | 707 |
| `ameblo.jp` | 675 | 353 |
| `kingsworksub-jpg.github.io` | 235 | 191 |
- ブログ記事のみ (`/posts/`): pageviews **92** / activeUsers **83**

主要イベント件数（30日）: affiliate_click 0 / internal_link_click 23 / site_search 0 / article_progress 97 / article_read 16 / outbound_click 0
- ⚠️ `affiliate_click` が0件です。DebugViewでタグ発火を確認してください

| pagePath | pageviews | activeUsers |
|---|---:|---:|
| `/sfd0501/` | 448 | 255 |
| `/` | 265 | 83 |
| `/entry/2026/12/05/120900` | 42 | 29 |
| `/sfd0501/entry-12986400604.html` | 36 | 21 |
| `/sfd0501/entrylist.html` | 26 | 20 |
| `/entry/2026/11/29/121254` | 21 | 15 |
| `/categories/software/` | 20 | 2 |
| `/archive/2026/12/02` | 18 | 18 |
| `/entry/2026/11/16/142653` | 18 | 18 |
| `/sfd0501/entry-12986346763.html` | 17 | 16 |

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
| `usb-c-charger-100w-vs-140w` | 14 | +14 |
| `scarlett-2i2-deep-dive-2026` | 40 | +4 |
| `bebop-52nd-street-nights` | 31 | +4 |
| `japanese-whisky-distilleries-lineup-2026` | 14 | +4 |
| `ace-studio-ai-vocal-synthesis-2026` | 13 | +4 |
| `mesh-wifi-vs-extender-wifi7-guide-2026` | 12 | +4 |
| `dr-pepper-23-flavors-deep-dive-2026` | 11 | +4 |
| `rsync-differential-backup-guide` | 6 | +4 |
| `ableton-live-12-session-view-2026` | 30 | +3 |
| `jazz-masterpieces-beginner` | 26 | +3 |

## 次のP1候補（未バックフィル・ビュー順 Top20）

| slug | ビュー | Amazonリンク |
|---|---:|---:|
| `scarlett-2i2-deep-dive-2026` | 40 | 1 |
| `windows-11-26h2-memory-daw-2026` | 36 | 4 |
| `scotch-whisky-5choice-2026` | 35 | 5 |
| `statement-hat-trend-2026` | 33 | 2 |
| `technics-sl1200mk7-deep-dive-2026` | 33 | 1 |
| `mitsuya-cider-zero-deep-dive-2026` | 32 | 1 |
| `bebop-52nd-street-nights` | 31 | 4 |
| `nousaku-tin-sake-set-deep-dive-2026` | 31 | 1 |
| `ableton-live-12-session-view-2026` | 30 | 5 |
| `jazz-instruments-guide` | 30 | 4 |
| `jazz-listening-guide-2026` | 30 | 4 |
| `modern-spiritual-jazz-2026` | 30 | 3 |
| `arita-enka-sake-set-deep-dive-2026` | 29 | 1 |
| `bottled-cider-5choice-2026` | 28 | 3 |
| `bourbon-5choice-2026` | 28 | 6 |
| `launchkey-mk4-key-range` | 28 | 8 |
| `coca-cola-zero-deep-dive-2026` | 27 | 1 |
| `cool-jazz-birth-of-the-cool` | 27 | 2 |
| `crystal-spark-grape-deep-dive-2026` | 27 | 1 |
| `jazz-style-menswear-2026` | 27 | 3 |

## 商品リンクなしの高ビュー記事 Top10

| slug | ビュー |
|---|---:|
| `chrome-mv3-ublock-origin-lite-2026` | 33 |
| `digital-performer-12-chunks-2026` | 26 |
| `logic-pro-mac-songwriting-2026` | 23 |
| `free-plugin-mix-eq-comp-reverb-2026` | 20 |
| `hello` | 20 |
| `shiboritate-sake-winter-namazake-2026` | 18 |
| `audacity-4-guide-2026` | 15 |
| `windows-asio-wasapi-latency-troubleshooting` | 14 |
| `background-music-focus-listening-2026` | 13 |
| `izotope-ozone-12-master-assistant-2026` | 13 |

## 今週のアクション

1. Amazon数値を更新する（上記コマンド）
2. P1候補の上位10本へCVRパーツを適用する:

   ```bash
   python scripts/cvr_backfill_md.py --apply --slugs scarlett-2i2-deep-dive-2026,windows-11-26h2-memory-daw-2026,scotch-whisky-5choice-2026,statement-hat-trend-2026,technics-sl1200mk7-deep-dive-2026,mitsuya-cider-zero-deep-dive-2026,bebop-52nd-street-nights,nousaku-tin-sake-set-deep-dive-2026,ableton-live-12-session-view-2026,jazz-instruments-guide
   ```

3. Search Consoleにデータが溜まってきたら `p0-metrics.py --sc scripts/p0-sc.csv` で順位/クエリを統合
