# -*- coding: utf-8 -*-
"""GA4カスタム定義の登録と Search Console CSV の取得を自動化する。

GitHub Actions から実行する。認証情報はチャット/リポジトリに置かず、
以下の Environment/Secret から読む（未設定なら何もせず正常終了する）:

  GOOGLE_SERVICE_ACCOUNT_JSON ... サービスアカウントのJSON文字列
  GA4_PROPERTY_ID             ... GA4 の数値プロパティID
  SC_SITE_URLS                ... Search Console のサイトURL（カンマ区切り・複数可）
                                  既定: sc-domain:kingsworksub-jpg.github.io,
                                        https://kingsworksub-jpg.github.io/
  SC_SITE_URL                 ... 後方互換用（SC_SITE_URLS が無いときだけ使う）

やること:
  1. GA4 にカスタムディメンションを作成（既存はスキップ）し、キーイベントを登録
       article_slug / link_source / asin / ascsubtag / article_group /
       link_type / tracking_id / link_url / progress_percent / search_term
       ※ content_group はGA4予約語のため、カスタム側は article_group を使う
  2. Search Console API で直近30日の page 単位データを取得し、
     scripts/p0-sc.csv に保存（p0-metrics.py が読める形式・母集団の基準）。
     複数プロパティを試し、インプレッション合計が最大のものを採用する。
  3. page×query データは補助として scripts/p0-sc-queries.csv に保存。
     GA4 Data API は直近30日の pageviews / activeUsers / 主要イベントを
     scripts/p0-ga4.json に保存（APIが無効な場合は警告のみで継続）。
     このプロパティは他サイトも計測するため hostName 別の内訳も保存する。
     query ディメンションはこの property で強く間引かれるため、分母には使わない。

必要ライブラリ:
  pip install -r requirements-automation.txt
"""
from __future__ import annotations

import csv
import io
import json
import os
import sys
from datetime import datetime, timedelta, timezone

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_CSV = os.path.join(ROOT, "scripts", "p0-sc.csv")
OUT_QUERIES_CSV = os.path.join(ROOT, "scripts", "p0-sc-queries.csv")
OUT_GA4_JSON = os.path.join(ROOT, "scripts", "p0-ga4.json")
OUT_SC_META = os.path.join(ROOT, "scripts", "p0-sc.meta.json")
OUT_QUERIES_META = os.path.join(ROOT, "scripts", "p0-sc-queries.meta.json")
SCOPES = [
    "https://www.googleapis.com/auth/analytics.edit",
    "https://www.googleapis.com/auth/analytics.readonly",
    "https://www.googleapis.com/auth/webmasters.readonly",
]

CUSTOM_DIMENSIONS = [
    ("article_slug", "記事Slug"),
    ("link_source", "リンク種別"),
    ("asin", "ASIN"),
    ("ascsubtag", "Sub Tag"),
    ("article_group", "記事区分"),
    ("link_type", "リンク種別詳細"),
    ("tracking_id", "アソシエイトID"),
    ("link_url", "リンク先URL"),
    ("progress_percent", "読了率"),
    ("search_term", "サイト内検索語"),
]

# 既存イベントをキーイベントに昇格する（API非対応時は警告のみで継続）
KEY_EVENTS = ["affiliate_click", "article_read"]


def jst_now() -> str:
    return datetime.now(timezone(timedelta(hours=9))).isoformat(timespec="seconds")


def write_meta(path: str, **fields) -> None:
    payload = {"generated_at": jst_now(), **fields}
    with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)


def credentials():
    raw = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    if not raw:
        print("SKIP: GOOGLE_SERVICE_ACCOUNT_JSON が未設定です", flush=True)
        return None, None
    try:
        from google.oauth2 import service_account
    except ImportError as exc:
        print(f"SKIP: google-auth が未インストールです ({exc})", flush=True)
        return None, None
    try:
        info = json.loads(raw)
        cred = service_account.Credentials.from_service_account_info(info, scopes=SCOPES)
    except Exception as exc:
        print(f"WARN: サービスアカウントの読み込みに失敗しました ({exc})", flush=True)
        return None, None
    return cred, info.get("client_email", "")


def setup_ga4(cred) -> None:
    prop = os.environ.get("GA4_PROPERTY_ID", "").strip()
    if not prop:
        print("SKIP: GA4_PROPERTY_ID が未設定です", flush=True)
        return
    try:
        from google.analytics.admin import AnalyticsAdminServiceClient
        try:
            from google.analytics.admin.types import CustomDimension, DimensionScope
            from google.analytics.admin.types import DataRetentionSettings
        except ImportError:
            from google.analytics.admin_v1alpha.types import CustomDimension
            from google.analytics.admin_v1alpha.types import DataRetentionSettings

            # このバージョンでは DimensionScope は CustomDimension のネスト enum。
            DimensionScope = CustomDimension.DimensionScope
    except ImportError as exc:
        print(f"SKIP: google-analytics-admin が未インストールです ({exc})", flush=True)
        return
    try:
        client = AnalyticsAdminServiceClient(credentials=cred)
        parent = f"properties/{prop}"
        existing = {
            d.display_name
            for d in client.list_custom_dimensions(parent=parent)
        }
        for parameter, display in CUSTOM_DIMENSIONS:
            if display in existing:
                print(f"  GA4: 既存のためスキップ {display} ({parameter})", flush=True)
                continue
            try:
                client.create_custom_dimension(
                    parent=parent,
                    custom_dimension=CustomDimension(
                        display_name=display,
                        scope=DimensionScope.EVENT,
                        parameter_name=parameter,
                    ),
                )
                print(f"  GA4: 作成 {display} ({parameter})", flush=True)
            except Exception as exc:
                # 1件が予約語などで失敗しても、残りの定義登録を止めない。
                print(f"WARN: GA4カスタム定義の作成に失敗 {parameter} ({exc})", flush=True)

        # キーイベント（＝GA4上の「目的達成」）を登録
        try:
            from google.analytics.admin_v1alpha.types import KeyEvent

            existing_events = set()
            for ke in client.list_key_events(parent=parent):
                name = getattr(ke, "name", "") or ""
                existing_events.add(name.rsplit("/", 1)[-1])
            for event in KEY_EVENTS:
                if event in existing_events:
                    print(f"  GA4: キーイベント既存のためスキップ {event}", flush=True)
                    continue
                client.create_key_event(
                    parent=parent,
                    key_event=KeyEvent(
                        name=client.key_event_path(prop, event),
                        event_name=event,
                    ),
                )
                print(f"  GA4: キーイベント作成 {event}", flush=True)
        except Exception as exc:
            print(f"WARN: キーイベント登録をスキップしました ({exc})", flush=True)

        # データ保持期間を14ヶ月にする（既定2ヶ月だと週次データが消える）
        retention_name = client.data_retention_settings_path(prop)
        settings = client.get_data_retention_settings(name=retention_name)
        fourteen = DataRetentionSettings.RetentionDuration.FOURTEEN_MONTHS
        if settings.event_data_retention != fourteen:
            settings.event_data_retention = fourteen
            client.update_data_retention_settings(
                data_retention_settings=settings,
                update_mask={"paths": ["event_data_retention"]},
            )
            print("  GA4: データ保持期間を14ヶ月に設定", flush=True)
        else:
            print("  GA4: データ保持期間は既に14ヶ月", flush=True)
    except Exception as exc:
        print(f"WARN: GA4カスタム定義の登録に失敗しました ({exc})", flush=True)


def _fetch_sc_rows(service, site, start, end, dimensions):
    """Search Console をページングして全行取得する。"""
    rows = []
    start_row = 0
    while True:
        res = service.searchanalytics().query(body={
            "startDate": start.isoformat(),
            "endDate": end.isoformat(),
            "dimensions": dimensions,
            "rowLimit": 25000,
            "startRow": start_row,
        }, siteUrl=site).execute()
        batch = res.get("rows", [])
        rows.extend(batch)
        if len(batch) < 25000:
            break
        start_row += 25000
    return rows


def _write_sc_csv(path, header, rows, key_count):
    with io.open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        for r in rows:
            keys = r.get("keys", [])
            out = [keys[i] if len(keys) > i else "" for i in range(key_count)]
            out.extend([
                r.get("impressions", 0),
                r.get("clicks", 0),
                f"{r.get('ctr', 0) * 100:.2f}%",
                f"{r.get('position', 0):.2f}",
            ])
            w.writerow(out)


def _sc_sites() -> list[str]:
    """取得対象のSearch Consoleプロパティ候補。ドメイン所有とURL-prefixの両方を試す。"""
    raw = os.environ.get("SC_SITE_URLS", "").strip()
    if raw:
        sites = [s.strip() for s in raw.split(",") if s.strip()]
        if sites:
            return sites
    single = (os.environ.get("SC_SITE_URL") or "").strip()
    if single:
        return [single]
    return ["sc-domain:kingsworksub-jpg.github.io", "https://kingsworksub-jpg.github.io/"]


def fetch_search_console(cred) -> None:
    try:
        from googleapiclient.discovery import build
    except ImportError as exc:
        print(f"SKIP: google-api-python-client が未インストールです ({exc})", flush=True)
        return
    end = (datetime.now(timezone.utc) - timedelta(days=2)).date()
    start = end - timedelta(days=29)
    try:
        service = build("searchconsole", "v1", credentials=cred, cache_discovery=False)
    except Exception as exc:
        print(f"WARN: Search Console クライアントの初期化に失敗しました ({exc})", flush=True)
        return

    # 主データ: page 単位。複数プロパティを試し、インプレッション合計が最大のものを母集団にする。
    best_site, best_rows, best_impressions = "", [], -1
    probes = []
    for site in _sc_sites():
        try:
            rows = _fetch_sc_rows(service, site, start, end, ["page"])
            impressions = sum(int(r.get("impressions", 0)) for r in rows)
            probes.append({"site": site, "rows": len(rows), "impressions": impressions})
            print(f"  SC probe: {site} -> {len(rows)}行 / IMP {impressions:,}", flush=True)
            if impressions > best_impressions:
                best_site, best_rows, best_impressions = site, rows, impressions
        except Exception as exc:
            probes.append({"site": site, "error": str(exc)[:160]})
            print(f"  WARN: SC probe失敗 {site} ({exc})", flush=True)

    if not best_rows:
        print("WARN: Search Console のデータが0行でした。既存CSVは上書きしません", flush=True)
        return

    _write_sc_csv(
        OUT_CSV,
        ["ページ", "インプレッション数", "クリック数", "CTR", "平均順位"],
        best_rows, 1,
    )
    print(f"OK: {OUT_CSV} ({len(best_rows)}行 / page単位 / {start} 〜 {end} / {best_site})", flush=True)
    write_meta(
        OUT_SC_META, site=best_site, probes=probes, rows=len(best_rows),
        impressions=best_impressions, date_range=f"{start} 〜 {end}",
    )

    # 補助データ: page×query。query は強く間引かれるため分母には使わない。
    try:
        query_rows = _fetch_sc_rows(service, best_site, start, end, ["page", "query"])
        _write_sc_csv(
            OUT_QUERIES_CSV,
            ["ページ", "クエリ", "インプレッション数", "クリック数", "CTR", "平均順位"],
            query_rows, 2,
        )
        print(f"OK: {OUT_QUERIES_CSV} ({len(query_rows)}行 / page×query / 補助)", flush=True)
        write_meta(OUT_QUERIES_META, site=best_site, rows=len(query_rows))
    except Exception as exc:
        print(f"WARN: page×query の取得に失敗しました ({exc})", flush=True)


def _ga4_report(svc, prop, body):
    """google-api-python-client のバージョン差を吸収して runReport を呼ぶ。"""
    kwargs = {"body": body}
    try:
        return svc.properties().runReport(property=f"properties/{prop}", **kwargs).execute()
    except TypeError:
        return svc.properties().runReport(parent=f"properties/{prop}", **kwargs).execute()


def _ga4_values(resp) -> dict:
    headers = [h.get("name", "") for h in resp.get("metricHeaders", [])]
    if resp.get("totals"):
        values = [v.get("value", "0") for v in resp["totals"][0].get("metricValues", [])]
        return dict(zip(headers, values))
    return {}


def fetch_ga4_metrics(cred) -> None:
    """GA4 Data API で直近30日の数値を取得し p0-ga4.json に保存する。"""
    prop = os.environ.get("GA4_PROPERTY_ID", "").strip()
    if not prop:
        print("SKIP: GA4_PROPERTY_ID が未設定です", flush=True)
        return
    try:
        from googleapiclient.discovery import build
        svc = build("analyticsdata", "v1beta", credentials=cred, cache_discovery=False)
    except Exception as exc:
        print(f"WARN: GA4 Data API の初期化に失敗しました ({exc})", flush=True)
        return

    date_range = [{"startDate": "30daysAgo", "endDate": "yesterday"}]
    payload = {
        "generated_at": jst_now(),
        "property_id": prop, "date_range": "30daysAgo 〜 yesterday",
        "totals": {}, "host_totals": [], "github_totals": {}, "posts_totals": {},
        "event_totals": [], "top_pages": [], "invalid_page_paths": [],
        "affiliate_clicks": [], "errors": [],
    }

    # 1) サイト全体の合計（指標追加に失敗した場合はコア3指標へフォールバック）
    for names in (
        ["screenPageViews", "activeUsers", "eventCount", "sessions", "keyEvents"],
        ["screenPageViews", "activeUsers", "eventCount"],
    ):
        try:
            resp = _ga4_report(svc, prop, {
                "dateRanges": date_range,
                "dimensions": [{"name": "date"}],
                "metrics": [{"name": n} for n in names],
                "metricAggregations": ["TOTAL"],
                "orderBys": [{"dimension": {"dimensionName": "date"}}],
            })
            payload["totals"] = _ga4_values(resp)
            break
        except Exception as exc:
            payload["errors"].append(f"totals({','.join(names)}): {str(exc)[:160]}")
    if not payload["totals"]:
        print("WARN: GA4 合計の取得に失敗しました", flush=True)

    # 1a) このプロパティははてな/Amebaも混ざるため、hostName 別の内訳を残す。
    try:
        resp = _ga4_report(svc, prop, {
            "dateRanges": date_range,
            "dimensions": [{"name": "hostName"}],
            "metrics": [{"name": "screenPageViews"}, {"name": "activeUsers"}, {"name": "sessions"}],
            "metricAggregations": ["TOTAL"],
            "orderBys": [{"metric": {"metricName": "screenPageViews"}, "desc": True}],
            "limit": 20,
        })
        headers = [h.get("name", "") for h in resp.get("metricHeaders", [])]
        for row in resp.get("rows", []):
            dims = [d.get("value", "") for d in row.get("dimensionValues", [])]
            vals = [v.get("value", "0") for v in row.get("metricValues", [])]
            payload["host_totals"].append({
                "host": dims[0] if dims else "", **dict(zip(headers, vals)),
            })
    except Exception as exc:
        payload["errors"].append(f"host_totals: {str(exc)[:160]}")

    # GitHub Pages host だけの数値（「全体PV」の誤読を防ぐため）。
    try:
        resp = _ga4_report(svc, prop, {
            "dateRanges": date_range,
            "dimensions": [{"name": "date"}],
            "metrics": [{"name": "screenPageViews"}, {"name": "activeUsers"}, {"name": "sessions"}],
            "metricAggregations": ["TOTAL"],
            "dimensionFilter": {"filter": {
                "fieldName": "hostName",
                "stringFilter": {"value": "kingsworksub-jpg.github.io", "matchType": "EXACT"},
            }},
        })
        payload["github_totals"] = _ga4_values(resp)
    except Exception as exc:
        payload["errors"].append(f"github_totals: {str(exc)[:160]}")

    # 1b) ブログ記事（/posts/）だけの数値。host も絞って他サイトを除外する。
    try:
        resp = _ga4_report(svc, prop, {
            "dateRanges": date_range,
            "dimensions": [{"name": "pagePath"}],
            "metrics": [{"name": n} for n in ("screenPageViews", "activeUsers", "eventCount")],
            "metricAggregations": ["TOTAL"],
            "dimensionFilter": {"andGroup": {"expressions": [
                {"filter": {"fieldName": "hostName", "stringFilter": {
                    "value": "kingsworksub-jpg.github.io", "matchType": "EXACT"}}},
                {"filter": {"fieldName": "pagePath", "stringFilter": {
                    "value": "/posts/", "matchType": "BEGINS_WITH"}}},
            ]}},
        })
        payload["posts_totals"] = _ga4_values(resp)
    except Exception as exc:
        payload["errors"].append(f"posts_totals: {str(exc)[:160]}")

    # 2) ページ別 pageviews / activeUsers
    try:
        resp = _ga4_report(svc, prop, {
            "dateRanges": date_range,
            "dimensions": [{"name": "pagePath"}],
            "metrics": [{"name": "screenPageViews"}, {"name": "activeUsers"}],
            "orderBys": [{"metric": {"metricName": "screenPageViews"}, "desc": True}],
            "limit": 100,
        })
        headers = [h.get("name", "") for h in resp.get("metricHeaders", [])]
        for row in resp.get("rows", []):
            dims = [d.get("value", "") for d in row.get("dimensionValues", [])]
            vals = [v.get("value", "0") for v in row.get("metricValues", [])]
            page = dims[0] if dims else ""
            # 転載先のリンク崩れで日本語文字列がURLに入ることがある。集計から除外して別途記録する。
            if any(ord(ch) > 127 for ch in page):
                payload["invalid_page_paths"].append({
                    "page": page[:200], "screenPageViews": dict(zip(headers, vals)).get("screenPageViews", "0"),
                })
                continue
            payload["top_pages"].append({"page": page, **dict(zip(headers, vals))})
    except Exception as exc:
        payload["errors"].append(f"top_pages: {str(exc)[:160]}")

    # 2b) イベント別件数。カスタム定義が未登録でもイベント到達を確認できる。
    try:
        resp = _ga4_report(svc, prop, {
            "dateRanges": date_range,
            "dimensions": [{"name": "eventName"}],
            "metrics": [{"name": "eventCount"}],
            "orderBys": [{"metric": {"metricName": "eventCount"}, "desc": True}],
            "limit": 50,
        })
        for row in resp.get("rows", []):
            dims = [d.get("value", "") for d in row.get("dimensionValues", [])]
            vals = [v.get("value", "0") for v in row.get("metricValues", [])]
            payload["event_totals"].append({"event": dims[0] if dims else "", "count": vals[0] if vals else "0"})
    except Exception as exc:
        payload["errors"].append(f"event_totals: {str(exc)[:160]}")

    # 3) affiliate_click（P4）の記事別件数
    try:
        resp = _ga4_report(svc, prop, {
            "dateRanges": date_range,
            "dimensions": [{"name": "eventName"}, {"name": "customEvent:article_slug"}],
            "metrics": [{"name": "eventCount"}],
            "dimensionFilter": {"filter": {
                "fieldName": "eventName",
                "stringFilter": {"value": "affiliate_click", "matchType": "EXACT"},
            }},
            "orderBys": [{"metric": {"metricName": "eventCount"}, "desc": True}],
            "limit": 100,
        })
        for row in resp.get("rows", []):
            dims = [d.get("value", "") for d in row.get("dimensionValues", [])]
            vals = [v.get("value", "0") for v in row.get("metricValues", [])]
            payload["affiliate_clicks"].append({
                "event": dims[0] if dims else "",
                "article_slug": dims[1] if len(dims) > 1 else "",
                "count": vals[0] if vals else "0",
            })
    except Exception as exc:
        payload["errors"].append(f"affiliate_clicks: {str(exc)[:160]}")

    with io.open(OUT_GA4_JSON, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    print(f"OK: {OUT_GA4_JSON} (totals={payload['totals']} / pages={len(payload['top_pages'])} / "
          f"affiliate={len(payload['affiliate_clicks'])})", flush=True)
    for err in payload["errors"]:
        print(f"  WARN: {err}", flush=True)


def main() -> int:
    cred, email = credentials()
    if cred is None:
        return 0
    print(f"Google API: {email or '(service account)'}", flush=True)
    setup_ga4(cred)
    fetch_search_console(cred)
    fetch_ga4_metrics(cred)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
