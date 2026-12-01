# -*- coding: utf-8 -*-
"""はてなブログで、ブックマーク検索で見つけた記事にスターを付け、ブログを「読者になる」する無人スクリプト。

AtomPub/WSSE にはフォロー(読者)APIが無いため、Playwright の永続プロファイル
(data/hatena_user_data)でログイン状態を保持し、UI を操作する。
Ameba / note 版と同じく LLM は呼ばない。

使い方:
  python scripts/hatena-auto-engage.py --login                初回ログイン(手動)
  python scripts/hatena-auto-engage.py --once                 1サイクルだけ(ドライラン)
  python scripts/hatena-auto-engage.py --once --publish        1サイクルだけ実際に実行
  python scripts/hatena-auto-engage.py --loop --publish        無人で継続実行(Ctrl+Cで終了)

注意: 自動スター・自動読者登録ははてなのスパム検知と相性が悪い可能性がある。
1日の上限は控えめ(スター30 / 読者30)にしてあり、まず --publish 無しで確認すること。
"""
import argparse
import ctypes
import datetime
import json
import os
import random
import re
import sys
import time
import urllib.parse

from playwright.sync_api import sync_playwright

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILE = os.path.join(BASE, "data", "hatena_user_data")
STATE_PATH = os.path.join(BASE, "data", "hatena-engage-state.json")
OWN_BLOG_HOST = "kinbro.hatenablog.com"

INIT_SCRIPT = (
    "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
)

MUTEX_NAME = "Local\\kingsworksub-blog-x-jobs"  # 他の自動化ジョブと共通
MUTEX_WAIT_MS = 10000

MAX_LIKES_PER_DAY = 30  # はてなでは「スター」相当
MAX_FOLLOWS_PER_DAY = 30
CYCLE_SLEEP_RANGE = (60, 120)
BATCH_SLEEP_RANGE = (20, 40)
HOURLY_BREAK_AFTER = 60 * 60
HOURLY_BREAK_RANGE = (18 * 60, 22 * 60)
SEARCH_CANDIDATES_PER_CYCLE = 10

THEMES = [
    "ウイスキー", "ハイボール", "カクテル", "酒器", "バー巡り", "ホームバー",
    "日本酒", "焼酎", "ジン", "クラフトコーラ", "炭酸水", "缶コーヒー",
    "家飲み", "晩酌", "ガジェット", "周辺機器", "資格取得", "オンライン学習",
    "ジャズ", "音楽", "ファッション", "DAW", "DTM",
]

SPAM_MARKERS = [
    "仮想通貨", "エアドロ", "必ず儲かる", "絶対儲かる", "副業", "出会い", "LINE@", "LINE登録",
    "相互フォロー", "フォロバ100", "PR投稿", "タイアップ",
]

ENTRY_URL_RE = re.compile(r"https?://[A-Za-z0-9_.-]+\.hatenablog\.(?:com|jp)/entry/")
STAR_ADD_RE = re.compile(r"^\s*スターをつける\s*$")
STAR_DONE_RE = re.compile(r"スターを取り消す|スター済み")
READER_ADD_RE = re.compile(r"^\s*読者になる\s*$")
READER_DONE_RE = re.compile(r"読者です|読者をやめる")


def acquire_mutex(timeout_ms=MUTEX_WAIT_MS):
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if not handle:
        return None
    WAIT_OBJECT_0 = 0
    WAIT_ABANDONED = 0x80
    result = kernel32.WaitForSingleObject(handle, timeout_ms)
    if result in (WAIT_OBJECT_0, WAIT_ABANDONED):
        return handle
    kernel32.CloseHandle(handle)
    return None


def release_mutex(handle):
    if handle:
        ctypes.windll.kernel32.ReleaseMutex(handle)
        ctypes.windll.kernel32.CloseHandle(handle)


def load_state():
    if not os.path.exists(STATE_PATH):
        return {"starred_entries": {}, "followed_blogs": {}, "daily_counts": {}}
    with open(STATE_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_state(state):
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def today_key():
    return datetime.date.today().isoformat()


def counts_today(state):
    day = state.get("daily_counts", {}).get(today_key(), {})
    return day.get("likes", 0), day.get("follows", 0)


def _record(state, bucket, key, counter):
    now = datetime.datetime.now().isoformat(timespec="seconds")
    state.setdefault(bucket, {})[key] = now
    day = state.setdefault("daily_counts", {}).setdefault(today_key(), {})
    day[counter] = day.get(counter, 0) + 1
    save_state(state)


def record_like(state, entry_url):
    _record(state, "starred_entries", entry_url, "likes")


def record_follow(state, host):
    _record(state, "followed_blogs", host, "follows")


def is_spammy(text):
    return any(marker in text for marker in SPAM_MARKERS)


def open_browser(p):
    os.makedirs(PROFILE, exist_ok=True)
    ctx = p.chromium.launch_persistent_context(
        user_data_dir=PROFILE,
        headless=False,
        locale="ja-JP",
        timezone_id="Asia/Tokyo",
        args=["--start-maximized", "--disable-blink-features=AutomationControlled"],
        ignore_https_errors=True,
    )
    ctx.add_init_script(INIT_SCRIPT)
    return ctx


def do_login(p):
    ctx = open_browser(p)
    page = ctx.new_page()
    page.goto("https://www.hatena.ne.jp/login", wait_until="domcontentloaded", timeout=60000)
    print("ブラウザではてなIDにログインしてください。完了したら Enter を押します。")
    input()
    page.wait_for_timeout(1500)
    print("ログイン状態を保存しました。")
    ctx.close()


def is_logged_in(ctx):
    """blog.hatena.ne.jp にダッシュボード導線があればログイン済み。"""
    page = ctx.new_page()
    try:
        page.goto("https://blog.hatena.ne.jp/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2500)
        return page.locator("a").filter(has_text=re.compile("ダッシュボード|記事を書く")).count() > 0
    except Exception:
        return False
    finally:
        page.close()


def search_entry_links(page, query):
    """はてなブックマークのテキスト検索(新着順)から Hatena Blog の記事URLを返す。"""
    url = f"https://b.hatena.ne.jp/search/text?q={urllib.parse.quote(query)}&sort=recent"
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(2500)
    hrefs = page.evaluate(
        """() => Array.from(document.querySelectorAll('a'))
            .map(a => a.getAttribute('href'))
            .filter(h => h && /^https?:\\/\\/[A-Za-z0-9_.-]+\\.hatenablog\\.(com|jp)\\/entry\\//.test(h))"""
    )
    seen = []
    for h in hrefs:
        if h not in seen:
            seen.append(h)
    return seen[:SEARCH_CANDIDATES_PER_CYCLE]


def visible_texts(page):
    return page.evaluate(
        """() => Array.from(document.querySelectorAll('a:not([style*="display:none"]), button:not([style*="display:none"]), span'))
            .filter(e => e.getClientRects().length > 0)
            .map(e => (e.innerText || '').trim())"""
    )


STAR_ADD_JS = """async (iframeUrl) => {
  const u = new URL(iframeUrl);
  const token = u.searchParams.get('token');
  const uri = u.searchParams.get('url');
  const title = u.searchParams.get('title');
  const er = await fetch('https://s.hatena.ne.jp/entries.json?uri=' + encodeURIComponent(uri) + '&no_comments=1', {credentials: 'include'});
  if (!er.ok) return {ok: false, stage: 'entries', status: er.status};
  const ej = await er.json();
  const params = new URLSearchParams({uri: uri, rks: ej.rks || ''});
  if (token) params.set('token', token);
  if (title) params.set('title', title);
  const r = await fetch('https://s.hatena.ne.jp/star.add.json?' + params.toString(), {method: 'POST', credentials: 'include'});
  let body = null;
  try { body = await r.json(); } catch (e) { /* non-json */ }
  return {ok: r.ok, status: r.status, body: body};
}"""


def find_star_frame(page, entry_url):
    """記事URLに対応する Hatena Star の add_star_iframe を探す。"""
    for _ in range(16):
        for f in page.frames:
            if "add_star_iframe" not in f.url:
                continue
            q = urllib.parse.parse_qs(urllib.parse.urlparse(f.url).query)
            if q.get("url", [""])[0] == entry_url:
                return f
        page.wait_for_timeout(500)
    return None


def star_entry(page, entry_url, publish):
    """記事にスターを付ける（スターウィジェットと同じ star.add.json を iframe 内から呼ぶ）。

    戻り値: liked | not_found | dry_run | login_required | verify_failed
    """
    frame = find_star_frame(page, entry_url)
    if frame is None:
        return "not_found"
    if not publish:
        return "dry_run"
    try:
        res = frame.evaluate(STAR_ADD_JS, frame.url)
    except Exception:
        return "verify_failed"

    body = res.get("body") or {}
    if body.get("is_guest") == 1 or res.get("status") in (401, 403):
        return "login_required"
    if res.get("ok") and (body.get("name") or body.get("color")):
        return "liked"
    return "verify_failed"


def subscribe_url_for_host(blog_host):
    """標準ドメイン(<id>.hatenablog.com/jp)なら購読URLを組み立てる。"""
    m = re.match(r"^([A-Za-z0-9_-]+)\.hatenablog\.(?:com|jp)$", blog_host)
    if not m:
        return None
    return f"https://blog.hatena.ne.jp/{m.group(1)}/{blog_host}/subscribe"


def follow_blog(page, blog_host, publish):
    """ブログの購読ページを開き、未読者なら「読者になる」を押す。"""
    blog_url = f"https://{blog_host}/"
    page.goto(blog_url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(2000)

    href = None
    link = page.locator("a.test-blog-header-controlls-subscribe")
    if link.count() > 0:
        href = link.first.get_attribute("href")
    if not href:
        link = page.locator('a[href*="/subscribe"]')
        if link.count() > 0:
            href = link.first.get_attribute("href")
    if not href:
        href = subscribe_url_for_host(blog_host)
    if not href:
        return "not_found"
    if href.startswith("/"):
        href = "https://blog.hatena.ne.jp" + href

    page.goto(href, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(2000)
    texts = visible_texts(page)

    if any("ログインして読者になる" in t for t in texts):
        return "login_required"

    submit = page.locator('input[type="submit"]')
    submit_values = [submit.nth(i).get_attribute("value") or "" for i in range(submit.count())]
    if any("読者をやめる" in v for v in submit_values):
        return "already_following"
    btn = page.locator('a:visible, button:visible').filter(has_text=READER_ADD_RE)
    reader_input = page.locator('input[type="submit"][value*="読者になる"]')
    if btn.count() == 0 and reader_input.count() == 0:
        if any(READER_DONE_RE.search(t) for t in texts):
            return "already_following"
        return "not_found"

    if not publish:
        return "dry_run"

    if reader_input.count() > 0:
        reader_input.first.click()
        page.wait_for_load_state("domcontentloaded")
        page.wait_for_timeout(2500)
    else:
        btn.first.click()
        page.wait_for_timeout(3000)
    after_texts = visible_texts(page)
    after_values = [submit.nth(i).get_attribute("value") or "" for i in range(submit.count())]
    body_text = ""
    try:
        body_text = page.inner_text("body")
    except Exception:
        pass
    if (
        "読者になりました" in body_text
        or any("読者をやめる" in v for v in after_values)
        or any(READER_DONE_RE.search(t) for t in after_texts)
    ):
        return "followed"
    return "verify_failed"


def run_cycle(ctx, state, publish):
    """候補を1件処理する。戻り値: 1=処理, 0=候補なし, -1=ログイン切れで中止。"""
    likes_today, follows_today = counts_today(state)
    likes_ok = likes_today < MAX_LIKES_PER_DAY
    follows_ok = follows_today < MAX_FOLLOWS_PER_DAY
    if not likes_ok and not follows_ok:
        print(f"本日の上限(スター{MAX_LIKES_PER_DAY}/読者{MAX_FOLLOWS_PER_DAY})に達したため、本日はこれ以上行いません。")
        return 0

    query = random.choice(THEMES)
    page = ctx.new_page()
    try:
        print(f"検索: {query}")
        try:
            links = search_entry_links(page, query)
        except Exception as e:
            print(f"  検索に失敗(無視して続行): {e}")
            return 0
        if not links:
            print("  検索結果が見つかりませんでした。")
            return 0

        for link in links:
            blog_host = urllib.parse.urlparse(link).netloc
            if blog_host == OWN_BLOG_HOST:
                continue
            if link in state.get("starred_entries", {}) and blog_host in state.get("followed_blogs", {}):
                continue

            print(f"  候補: {link}")
            try:
                page.goto(link, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(2500)
                title_el = page.query_selector("h1, title")
                title_text = (title_el.inner_text() if title_el else "") or ""
                if is_spammy(title_text):
                    print("    スパムらしきタイトルのためスキップ。")
                    continue
            except Exception as e:
                print(f"    記事を開けませんでした(無視して次の候補へ): {e}")
                continue

            if likes_ok and link not in state.get("starred_entries", {}):
                result = star_entry(page, link, publish)
                if result in ("liked", "already_liked"):
                    record_like(state, link)
                    if result == "liked":
                        likes_today += 1
                    print("    スターを付けました(本日 %d件目)。" % likes_today if result == "liked" else "    既にスター済みでした。")
                elif result == "dry_run":
                    print("    --publish 未指定のためドライラン: スターは付けません。")
                elif result == "login_required":
                    print("    ログインが必要です。--login でログインし直してください。")
                    return -1
                else:
                    print(f"    スターの結果: {result}")

            if follows_ok and blog_host not in state.get("followed_blogs", {}):
                try:
                    result = follow_blog(page, blog_host, publish)
                except Exception as e:
                    print(f"    読者登録処理でエラー: {e}")
                    result = "error"
                if result in ("followed", "already_following"):
                    record_follow(state, blog_host)
                    if result == "followed":
                        follows_today += 1
                    print(f"    {blog_host} を読者登録しました(本日 {follows_today}件目)。" if result == "followed" else f"    {blog_host} は既に読者でした。")
                elif result == "dry_run":
                    print(f"    --publish 未指定のためドライラン: {blog_host} は読者登録しません。")
                elif result == "login_required":
                    print("    ログインが必要です。--login でログインし直してください。")
                    return -1
                else:
                    print(f"    読者登録の結果: {result}")
            return 1
        print("  候補をすべて確認しましたが、対象が見つかりませんでした(既に処理済み/自分のブログのみ)。")
        return 0
    finally:
        page.close()


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="1サイクルだけ実行して終了(デフォルト)")
    mode.add_argument("--loop", action="store_true", help="無人で継続実行する(Ctrl+Cで終了)")
    mode.add_argument("--login", action="store_true", help="ブラウザを開いて手動ログインし、状態を保存する")
    parser.add_argument("--publish", action="store_true", help="実際にスター/読者登録する(指定なしはドライラン)")
    parser.add_argument("--limit", type=int, default=1, help="1回の起動で処理する候補数(既定1)")
    parser.add_argument("--ignore-lock", action="store_true", help="手動実行用: 他ジョブのミューテックスを無視する(--loopとは併用不可)")
    parser.add_argument("--log-file", help="標準出力/標準エラーをUTF-8で追記するファイル")
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit は1以上を指定してください")
    if args.ignore_lock and args.loop:
        parser.error("--ignore-lock は --loop と併用できません")

    if args.log_file:
        log_f = open(args.log_file, "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = log_f
    else:
        try:
            sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
        except Exception:
            pass

    with sync_playwright() as p:
        if args.login:
            do_login(p)
            return

    loop = args.loop
    window_start = time.time()
    batch_done = 0
    batch_attempts = 0

    while True:
        state = load_state()
        handle = None if args.ignore_lock else acquire_mutex()
        if handle is None and not args.ignore_lock:
            print("他のジョブがロックを保持中のため、このサイクルはスキップします。")
        else:
            try:
                with sync_playwright() as p:
                    ctx = open_browser(p)
                    try:
                        if args.publish and not is_logged_in(ctx):
                            print("[!] はてなにログインしていません。先に --login を実行してください。")
                        elif loop:
                            run_cycle(ctx, state, args.publish)
                        else:
                            while batch_done < args.limit and batch_attempts < max(args.limit * 5, 5):
                                batch_attempts += 1
                                got = run_cycle(ctx, state, args.publish)
                                if got < 0:
                                    return
                                batch_done += got
                                if batch_done >= args.limit:
                                    break
                                wait = random.randint(*BATCH_SLEEP_RANGE) if got else random.randint(3, 6)
                                print(f"{wait}秒待機します。")
                                time.sleep(wait)
                            print(f"バッチ完了: {batch_done}件")
                    finally:
                        ctx.close()
            except Exception as e:
                print(f"このサイクルでエラー(無視して続行): {e}")
            finally:
                if handle is not None:
                    release_mutex(handle)

        if not loop:
            return

        if time.time() - window_start >= HOURLY_BREAK_AFTER:
            rest = random.randint(*HOURLY_BREAK_RANGE)
            print(f"1時間分活動したので {rest // 60}分{rest % 60}秒休憩します。")
            time.sleep(rest)
            window_start = time.time()
        else:
            wait = random.randint(*CYCLE_SLEEP_RANGE)
            print(f"{wait}秒待機します。")
            time.sleep(wait)


if __name__ == "__main__":
    main()
