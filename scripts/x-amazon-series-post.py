# -*- coding: utf-8 -*-
"""Amazonアフィリエイト紹介シリーズをXへ自動投稿するキュー投稿スクリプト。

- 投稿内容は data/x-amazon-series-posts.json の固定キューから順に取得する。
- 1日あたりの投稿上限は X_AMAZON_SERIES_POSTS_PER_DAY（既定: 10）。
- 各投稿には #PR と Amazonアソシエイトリンク（tag=x-img-22）を含む。
- --publish を付けない限り投稿せず、状態も更新しない。

使い方:
  python scripts/x-amazon-series-post.py --once --ignore-lock    # ドライラン（1件）
  python scripts/x-amazon-series-post.py --once --publish        # 1件だけ実際に投稿
  python scripts/x-amazon-series-post.py --loop --publish        # 常駐して順次投稿
"""
from __future__ import annotations

import argparse
import ctypes
import datetime
import importlib.util
import json
import os
import random
import sys
import time
from pathlib import Path
from typing import Any

BASE = Path(__file__).resolve().parent.parent
SCRIPTS = Path(__file__).resolve().parent
STATE_PATH = BASE / "data" / "x-amazon-series-state.json"
QUEUE_PATH = BASE / "data" / "x-amazon-series-posts.json"

MUTEX_NAME = "Local\\kingsworksub-blog-x-jobs"
MUTEX_WAIT_MS = int(float(os.environ.get("X_MUTEX_WAIT_SEC", "900")) * 1000)
SKIP_JOB_MUTEX = os.environ.get("X_SKIP_JOB_MUTEX") == "1"

JST = datetime.timezone(datetime.timedelta(hours=9))

POSTS_PER_DAY = max(1, int(os.environ.get("X_AMAZON_SERIES_POSTS_PER_DAY", "10")))
MIN_GAP_MIN = int(os.environ.get("X_AMAZON_SERIES_MIN_GAP_MIN", "30"))
INTERVAL_MIN = int(os.environ.get("X_AMAZON_SERIES_INTERVAL_MIN", "30"))
INTERVAL_MAX = int(os.environ.get("X_AMAZON_SERIES_INTERVAL_MAX", "90"))
ACTIVE_FROM_HOUR = int(os.environ.get("X_AMAZON_SERIES_FROM_HOUR", "7"))
ACTIVE_TO_HOUR = int(os.environ.get("X_AMAZON_SERIES_TO_HOUR", "23"))


def now_jst() -> datetime.datetime:
    return datetime.datetime.now(JST)


def now_iso() -> str:
    return now_jst().isoformat(timespec="seconds")


def today_key() -> str:
    return now_jst().strftime("%Y-%m-%d")


def load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def acquire_mutex(timeout_ms: int = MUTEX_WAIT_MS):
    if os.name != "nt":
        return True
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if not handle:
        return None
    result = kernel32.WaitForSingleObject(handle, timeout_ms)
    if result in (0x0, 0x80):
        return handle
    kernel32.CloseHandle(handle)
    return None


def release_mutex(handle) -> None:
    if os.name != "nt" or not handle:
        return
    ctypes.windll.kernel32.ReleaseMutex(handle)
    ctypes.windll.kernel32.CloseHandle(handle)


def load_state() -> dict[str, Any]:
    state = load_json(STATE_PATH, {})
    if not isinstance(state, dict):
        state = {}
    state.setdefault("version", 1)
    state.setdefault("daily_counts", {})
    state.setdefault("last_post_at", "")
    return state


def posts_today(state: dict[str, Any], date: str) -> int:
    try:
        return int((state.get("daily_counts") or {}).get(date, 0))
    except (TypeError, ValueError):
        return 0


def minutes_since(iso: str) -> float | None:
    if not iso:
        return None
    try:
        dt = datetime.datetime.fromisoformat(str(iso))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=JST)
        return (now_jst() - dt).total_seconds() / 60.0
    except Exception:
        return None


def in_active_window(now: datetime.datetime | None = None) -> bool:
    now = now or now_jst()
    return ACTIVE_FROM_HOUR <= now.hour <= ACTIVE_TO_HOUR


def seconds_until_active_start(now: datetime.datetime | None = None) -> int:
    now = now or now_jst()
    start = now.replace(hour=ACTIVE_FROM_HOUR, minute=0, second=0, microsecond=0)
    if now >= start:
        start += datetime.timedelta(days=1)
    return int(max(60, (start - now).total_seconds() + random.uniform(0, 300)))


def next_interval_seconds() -> int:
    lo = min(INTERVAL_MIN, INTERVAL_MAX) * 60
    hi = max(INTERVAL_MIN, INTERVAL_MAX) * 60
    return random.randint(max(60, lo), max(60, hi))


def load_queue() -> list[dict[str, Any]]:
    items = load_json(QUEUE_PATH, [])
    if not isinstance(items, list):
        return []
    return [it for it in items if isinstance(it, dict)]


def next_unposted(items: list[dict[str, Any]]) -> dict[str, Any] | None:
    for it in items:
        if not it.get("posted"):
            return it
    return None


def _load_post_module():
    path = SCRIPTS / "post-to-x.py"
    spec = importlib.util.spec_from_file_location("post_to_x", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def run(publish: bool, force: bool) -> dict[str, Any]:
    state = load_state()
    items = load_queue()
    date = today_key()
    used = posts_today(state, date)
    since_min = minutes_since(state.get("last_post_at") or "")

    item = next_unposted(items)
    if not item:
        return {"ok": True, "skipped": "queue_empty", "posted_today": used}

    if not force:
        if not in_active_window():
            return {"ok": True, "skipped": "inactive_hour", "hour": now_jst().hour,
                    "active": [ACTIVE_FROM_HOUR, ACTIVE_TO_HOUR], "posted_today": used}
        if used >= POSTS_PER_DAY:
            return {"ok": True, "skipped": "daily_limit", "posted_today": used, "limit": POSTS_PER_DAY}
        if since_min is not None and since_min < MIN_GAP_MIN:
            return {"ok": True, "skipped": "min_gap", "minutes_since_last_post": round(since_min, 1),
                    "min_gap_min": MIN_GAP_MIN, "posted_today": used}

    text = str(item.get("text") or "").strip()
    if not text:
        return {"ok": False, "skipped": "empty_text", "id": item.get("id")}

    result: dict[str, Any] = {
        "ok": True,
        "date": date,
        "id": item.get("id"),
        "name": item.get("name"),
        "post_text": text,
        "posted_today_before": used,
        "daily_limit": POSTS_PER_DAY,
        "dry_run": not publish,
    }

    if not publish:
        result["posted"] = False
        result["note"] = "dry-run: --publish で実際に投稿します"
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return result

    pt = _load_post_module()
    from playwright.sync_api import sync_playwright

    try:
        with sync_playwright() as p:
            ctx = pt.open_browser(p)
            try:
                post_result = pt.post_text(ctx, text, True)
            finally:
                ctx.close()
    except Exception as exc:
        result.update({"ok": False, "posted": False, "error": str(exc)})
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return result

    posted = bool(post_result.get("posted"))
    result.update({
        "posted": posted,
        "status_id": post_result.get("status_id"),
        "url": post_result.get("url"),
    })

    if posted:
        item["posted"] = True
        item["posted_at"] = now_iso()
        item["status_id"] = post_result.get("status_id")
        item["url"] = post_result.get("url")
        save_json(QUEUE_PATH, items)

        counts = state.setdefault("daily_counts", {})
        counts[date] = int(counts.get(date, 0)) + 1
        # 古い日付は14日分だけ残す
        for key in sorted(counts)[:-14]:
            counts.pop(key, None)
        state["last_post_at"] = now_iso()
        save_json(STATE_PATH, state)

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def execute_once(publish: bool, force: bool, ignore_lock: bool) -> dict[str, Any]:
    handle = None
    if not ignore_lock and not SKIP_JOB_MUTEX:
        handle = acquire_mutex()
        if not handle:
            return {
                "ok": True, "skipped": "lock",
                "detail": f"could not acquire x jobs mutex after {MUTEX_WAIT_MS / 1000:g}s",
            }
    try:
        return run(publish=publish, force=force)
    finally:
        release_mutex(handle)


def loop_wait_seconds(res: dict[str, Any], publish: bool) -> int:
    if not publish:
        return 60
    skip = str(res.get("skipped") or "")
    if skip in ("inactive_hour", "daily_limit", "queue_empty"):
        return seconds_until_active_start()
    if skip in ("lock", "min_gap"):
        return random.randint(120, 600)
    if not res.get("posted"):
        return random.randint(300, 900)
    return next_interval_seconds()


def run_loop(publish: bool, force: bool, ignore_lock: bool) -> int:
    print(f"[loop] Amazon series start publish={publish} limit={POSTS_PER_DAY}/day queue={QUEUE_PATH}", flush=True)
    try:
        while True:
            res = execute_once(publish=publish, force=force, ignore_lock=ignore_lock)
            if res.get("skipped") == "queue_empty":
                print("[loop] queue is empty. exit.", flush=True)
                return 0
            sec = loop_wait_seconds(res, publish)
            print(f"[loop] next run in {sec // 60}m{sec % 60}s", flush=True)
            time.sleep(sec)
    except KeyboardInterrupt:
        print("[loop] interrupted.", flush=True)
        return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="1回だけ実行（既定）")
    mode.add_argument("--loop", action="store_true", help="常駐して順次投稿する")
    ap.add_argument("--publish", action="store_true", help="実際に投稿する（未指定はドライラン）")
    ap.add_argument("--ignore-lock", action="store_true", help="他ジョブのロックを無視（ドライラン専用）")
    ap.add_argument("--force", action="store_true", help="時間帯・上限・間隔を無視（テスト用）")
    ap.add_argument("--log-file", default="", help="標準出力をUTF-8で追記するログファイル")
    args = ap.parse_args()

    if args.ignore_lock and args.publish:
        print("[!] --ignore-lock と --publish は同時に使えません")
        return 2

    if args.log_file:
        path = Path(args.log_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        log_f = path.open("a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = log_f
    else:
        try:
            sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
        except Exception:
            pass

    if args.loop:
        return run_loop(args.publish, args.force, args.ignore_lock)

    res = execute_once(args.publish, args.force, args.ignore_lock)
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
