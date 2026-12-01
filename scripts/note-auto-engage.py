# -*- coding: utf-8 -*-
"""note で、テーマ語で見つけた記事にスキを付け、投稿者をフォローする無人スクリプト。

post-to-note.py と同じ永続プロファイル(data/note_user_data)を使う。
Ameba 版(ameba-auto-engage.py)と同じく Claude/LLM は呼ばず、検索結果に出た
記事 = キーワードと一致、という判定で関連度を決める。

使い方:
  python scripts/note-auto-engage.py --login                    初回ログイン(手動)
  python scripts/note-auto-engage.py --once                     1サイクルだけ(ドライラン)
  python scripts/note-auto-engage.py --once --publish            1サイクルだけ実際に実行
  python scripts/note-auto-engage.py --loop --publish            無人で継続実行(Ctrl+Cで終了)

注意: 自動スキ・自動フォローは note の利用規約/スパム検知と相性が悪い可能性がある。
1日の上限は控えめ(スキ30 / フォロー30)にしてあり、まず --publish 無しで確認すること。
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
PROFILE = os.path.join(BASE, "data", "note_user_data")
STATE_PATH = os.path.join(BASE, "data", "note-engage-state.json")
OWN_USERNAME = "shining_finger01"

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/153.0.0.0 Safari/537.36"
)
INIT_SCRIPT = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
window.chrome = window.chrome || {runtime: {}};
Object.defineProperty(navigator, 'languages', {get: () => ['ja', 'ja-JP', 'en']});
"""

MUTEX_NAME = "Local\\kingsworksub-blog-x-jobs"  # 他の自動化ジョブと共通
MUTEX_WAIT_MS = 10000

MAX_LIKES_PER_DAY = 30
MAX_FOLLOWS_PER_DAY = 30
CYCLE_SLEEP_RANGE = (60, 120)
BATCH_SLEEP_RANGE = (20, 40)
HOURLY_BREAK_AFTER = 60 * 60
HOURLY_BREAK_RANGE = (18 * 60, 22 * 60)
SEARCH_CANDIDATES_PER_CYCLE = 10

# category-plan.json / CLAUDE.md の配信テーマを元にした検索語。
THEMES = [
    "ウイスキー", "ハイボール", "カクテル", "酒器", "バー巡り", "ホームバー",
    "日本酒", "焼酎", "ジン", "クラフトコーラ", "炭酸水", "缶コーヒー",
    "家飲み", "晩酌", "ガジェット", "周辺機器", "資格取得", "オンライン学習",
    "ジャズ", "音楽", "ファッション", "スカーフ", "DAW", "DTM",
]

SPAM_MARKERS = [
    "仮想通貨", "エアドロ", "必ず儲かる", "絶対儲かる", "副業", "出会い", "LINE@", "LINE登録",
    "相互フォロー", "フォロバ100", "PR投稿", "タイアップ",
]

ARTICLE_URL_RE = re.compile(r"https://note\.com/([A-Za-z0-9_-]+)/n/([a-zA-Z0-9]+)")
LIKE_RE = re.compile(r"^\s*スキ\s*$")
LIKED_RE = re.compile(r"スキ済み|スキを取り消す|スキ取消")
FOLLOW_RE = re.compile(r"^\s*フォロー(する)?\s*$")
FOLLOWING_RE = re.compile(r"フォロー中|フォロー解除|フォローしている")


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
        return {"liked_entries": {}, "followed_users": {}, "daily_counts": {}}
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


def record_like(state, entry_key):
    _record(state, "liked_entries", entry_key, "likes")


def record_follow(state, username):
    _record(state, "followed_users", username, "follows")


def is_spammy(text):
    return any(marker in text for marker in SPAM_MARKERS)


def open_browser(p):
    os.makedirs(PROFILE, exist_ok=True)
    ctx = p.chromium.launch_persistent_context(
        user_data_dir=PROFILE,
        headless=False,
        user_agent=UA,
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
    page.goto("https://note.com/", wait_until="domcontentloaded", timeout=60000)
    print("ブラウザで note にログインしてください。完了したら Enter を押します。")
    input()
    page.wait_for_timeout(1500)
    print("ログイン状態を保存しました。")
    ctx.close()


def is_logged_in(ctx):
    """自分のプロフィールに投稿/設定/メッセージ導線があればログイン済み。"""
    page = ctx.new_page()
    try:
        page.goto(f"https://note.com/{OWN_USERNAME}", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3500)
        return page.locator(
            'a[href="/notes/new"], a[href="/settings/profile"], a[href="/messages/rooms"]'
        ).count() > 0
    except Exception:
        return False
    finally:
        page.close()


def search_article_links(page, query):
    """https://note.com/search?q=<query> の記事リンクを新着寄りの順で返す。"""
    url = f"https://note.com/search?q={urllib.parse.quote(query)}"
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(3000)
    hrefs = page.evaluate(
        r"""() => Array.from(document.querySelectorAll('a'))
            .map(a => a.getAttribute('href'))
            .filter(h => h && /^https:\/\/note\.com\/[A-Za-z0-9_-]+\/n\/[a-zA-Z0-9]+$/.test(h))"""
    )
    seen = []
    for h in hrefs:
        if h not in seen:
            seen.append(h)
    return seen[:SEARCH_CANDIDATES_PER_CYCLE]


def button_texts(page):
    return page.evaluate(
        """() => Array.from(document.querySelectorAll('button'))
            .map(b => (b.innerText || b.getAttribute('aria-label') || '').trim())"""
    )


def like_article(page, publish):
    """記事ページでスキを押す。戻り値: liked | already_liked | not_found | dry_run | login_required"""
    if page.locator('svg[aria-label="スキを取り消す"]:visible').count() > 0:
        return "already_liked"

    btn = page.locator('button:has(svg[aria-label="スキ"]):visible')
    if btn.count() == 0:
        if page.locator('a[href*="login"], button:has-text("ログイン")').count() > 0:
            return "login_required"
        return "not_found"

    if not publish:
        return "dry_run"

    btn.first.click(timeout=15000)
    page.wait_for_timeout(2500)
    if page.locator('svg[aria-label="スキを取り消す"]:visible').count() > 0:
        return "liked"
    return "verify_failed"


def follow_user(page, username, publish):
    """投稿者のプロフィールを開き、未フォローならフォローする。"""
    page.goto(f"https://note.com/{username}", wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(2500)

    if page.locator('button:visible:has-text("フォロー中")').count() > 0:
        return "already_following"

    btn = page.locator("button:visible").filter(has_text=FOLLOW_RE)
    if btn.count() == 0:
        if page.locator('a[href*="login"], button:has-text("ログイン")').count() > 0:
            return "login_required"
        return "not_found"

    if not publish:
        return "dry_run"

    btn.first.click(timeout=15000)
    page.wait_for_timeout(2500)
    if page.locator('button:visible:has-text("フォロー中")').count() > 0:
        return "followed"
    return "verify_failed"


def run_cycle(ctx, state, publish):
    """候補を1件処理する。戻り値: 1=処理, 0=候補なし, -1=ログイン切れで中止。"""
    likes_today, follows_today = counts_today(state)
    likes_ok = likes_today < MAX_LIKES_PER_DAY
    follows_ok = follows_today < MAX_FOLLOWS_PER_DAY
    if not likes_ok and not follows_ok:
        print(f"本日の上限(スキ{MAX_LIKES_PER_DAY}/フォロー{MAX_FOLLOWS_PER_DAY})に達したため、本日はこれ以上行いません。")
        return 0

    query = random.choice(THEMES)
    page = ctx.new_page()
    try:
        print(f"検索: {query}")
        try:
            links = search_article_links(page, query)
        except Exception as e:
            print(f"  検索に失敗(無視して続行): {e}")
            return 0
        if not links:
            print("  検索結果が見つかりませんでした。")
            return 0

        for link in links:
            m = ARTICLE_URL_RE.match(link)
            if not m:
                continue
            username, note_key = m.group(1), m.group(2)
            entry_key = f"{username}/{note_key}"
            if username == OWN_USERNAME:
                continue
            if entry_key in state.get("liked_entries", {}) and username in state.get("followed_users", {}):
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

            if likes_ok and entry_key not in state.get("liked_entries", {}):
                result = like_article(page, publish)
                if result in ("liked", "already_liked"):
                    record_like(state, entry_key)
                    if result == "liked":
                        likes_today += 1
                    print(f"    スキしました(本日 {likes_today}件目)。" if result == "liked" else "    既にスキ済みでした。")
                elif result == "dry_run":
                    print("    --publish 未指定のためドライラン: スキしません。")
                elif result == "login_required":
                    print("    ログインが必要です。--login でログインし直してください。")
                    return -1
                else:
                    print(f"    スキの結果: {result}")

            if follows_ok and username not in state.get("followed_users", {}):
                try:
                    result = follow_user(page, username, publish)
                except Exception as e:
                    print(f"    フォロー処理でエラー: {e}")
                    result = "error"
                if result in ("followed", "already_following"):
                    record_follow(state, username)
                    if result == "followed":
                        follows_today += 1
                    print(f"    @{username} をフォローしました(本日 {follows_today}件目)。" if result == "followed" else f"    @{username} は既にフォロー済みでした。")
                elif result == "dry_run":
                    print(f"    --publish 未指定のためドライラン: @{username} はフォローしません。")
                elif result == "login_required":
                    print("    ログインが必要です。--login でログインし直してください。")
                    return -1
                else:
                    print(f"    フォローの結果: {result}")
            return 1
        print("  候補をすべて確認しましたが、対象が見つかりませんでした(既に処理済み/自分の投稿のみ)。")
        return 0
    finally:
        page.close()


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="1サイクルだけ実行して終了(デフォルト)")
    mode.add_argument("--loop", action="store_true", help="無人で継続実行する(Ctrl+Cで終了)")
    mode.add_argument("--login", action="store_true", help="ブラウザを開いて手動ログインし、状態を保存する")
    parser.add_argument("--publish", action="store_true", help="実際にスキ/フォローする(指定なしはドライラン)")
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
                            print("[!] note にログインしていません。先に --login を実行してください。")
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
