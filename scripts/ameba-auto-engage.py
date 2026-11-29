# -*- coding: utf-8 -*-
"""
Amebaブログで、自分のブログ(Ameba配信カテゴリ: ウイスキー/飲料/酒器/ドリンクツール/ガジェット/
学習など)のターゲット層に近そうな読者のブログを検索で巡回し、記事に「いいね!」を残し、
ブログをフォローする、無人・継続実行のスクリプト。x-auto-like.py のAmeba版。

post-to-ameba.py と同じ永続プロファイル(data/ameba_user_data)でログイン状態を使う。
検索は search.ameba.jp の一般ブログ・新着記事フィルタ(2026-11-06実機確認: 人気記事はsortField=0、
新着記事はsortField=1)を使い、X版の「検索結果に出た=キーワードと一致」をそのまま関連度判定として
使う方式を踏襲する(Claudeは呼ばない。1〜2分間隔のコストの都合)。

いいね!ボタンは data-uranus-component="entryButtonIcon" のSVGを持つ<button>で、
未いいねはラベルが「いいね」、いいね済みは「いいね!しました」になる(2026-11-06実機確認、
CSSモジュールのクラス名はビルドごとに変わりうるため使わない)。
フォローは https://blog.ameba.jp/reader.do?bnm=<ブログID> にアクセスし、
「既にフォローしています。」が出ていなければフォローボタンを押すだけでよい(2026-11-06実機確認)。

ペース: x-auto-like.py と同じ(1サイクル60〜120秒待機、経過60分ごとに18〜22分休憩)。
run-claude-task.ps1 / x-auto-like.py と同じ名前付きミューテックスを使い、
Ameba投稿(post-to-ameba.py、data/ameba_user_data を共有)との競合を避ける。

使い方:
  python scripts/ameba-auto-engage.py --once                 1サイクルだけ実行(ドライラン)
  python scripts/ameba-auto-engage.py --once --publish        1サイクルだけ実行(実際にいいね+フォロー)
  python scripts/ameba-auto-engage.py --loop --publish         無人で継続実行(Ctrl+Cで終了)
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
PROFILE = os.path.join(BASE, "data", "ameba_user_data")
STATE_PATH = os.path.join(BASE, "data", "ameba-engage-state.json")

OWN_BLOG_ID = "sfd0501"  # post-to-ameba.py の公開URLと同じ(ブログID)

INIT_SCRIPT = (
    "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
)

MUTEX_NAME = "Local\\kingsworksub-blog-x-jobs"  # run-claude-task.ps1 / x-auto-like.py と共通
MUTEX_WAIT_MS = 10000

MAX_LIKES_PER_DAY = 100
MAX_FOLLOWS_PER_DAY = 100  # 2026-11-06、ユーザー指示でX版のいいねと同じ上限に引き上げ

CYCLE_SLEEP_RANGE = (60, 120)
HOURLY_BREAK_AFTER = 60 * 60
HOURLY_BREAK_RANGE = (18 * 60, 22 * 60)

SEARCH_CANDIDATES_PER_CYCLE = 10  # 検索結果のうち何件まで「既にいいね済み」等をスキップして探すか

# Ameba配信カテゴリ(category-plan.jsonのchannel=="ameba")から人力で選んだ検索語(2026-11-06作成)。
THEMES = [
    "ウイスキー", "ハイボール", "カクテル", "酒器", "バー巡り", "ホームバー",
    "日本酒", "焼酎", "ジン", "クラフトコーラ", "炭酸水", "缶コーヒー",
    "家飲み", "晩酌", "お酒好き", "シェイカー",
    "ガジェット", "周辺機器", "資格取得", "オンライン学習",
]

SPAM_MARKERS = [
    "仮想通貨", "エアドロ", "必ず儲かる", "絶対儲かる", "副業", "出会い", "LINE@", "LINE登録",
    "相互フォロー", "フォロバ100", "PR投稿", "タイアップ",
]

ENTRY_URL_RE = re.compile(r"https://ameblo\.jp/([^/]+)/entry-(\d+)\.html")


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
        return {"liked_entries": {}, "followed_blogs": {}, "daily_counts": {}}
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


def record_like(state, entry_key):
    state.setdefault("liked_entries", {})[entry_key] = datetime.datetime.now().isoformat(timespec="seconds")
    day = state.setdefault("daily_counts", {}).setdefault(today_key(), {})
    day["likes"] = day.get("likes", 0) + 1
    save_state(state)


def record_follow(state, blog_id):
    state.setdefault("followed_blogs", {})[blog_id] = datetime.datetime.now().isoformat(timespec="seconds")
    day = state.setdefault("daily_counts", {}).setdefault(today_key(), {})
    day["follows"] = day.get("follows", 0) + 1
    save_state(state)


def is_spammy(text):
    return any(marker in text for marker in SPAM_MARKERS)


def open_browser(p):
    os.makedirs(PROFILE, exist_ok=True)
    ctx = p.chromium.launch_persistent_context(
        user_data_dir=PROFILE,
        headless=False,
        args=["--disable-blink-features=AutomationControlled"],
    )
    ctx.add_init_script(INIT_SCRIPT)
    return ctx


def dismiss_cookie_banner(page):
    for sel in ["[aria-label='閉じる']", "text=とじる"]:
        try:
            page.click(sel, timeout=1500)
            return
        except Exception:
            continue


def search_entry_links(page, query):
    """search.ameba.jp の一般ブログ・新着記事フィルタで検索し、記事URLの一覧を返す(新着順)。"""
    url = f"https://search.ameba.jp/general/entry/{urllib.parse.quote(query)}.html?sortField=1"
    page.goto(url, wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(1500)
    hrefs = page.evaluate(
        """() => Array.from(document.querySelectorAll('a'))
            .map(a => a.getAttribute('href'))
            .filter(h => h && /^https:\\/\\/ameblo\\.jp\\/[^\\/]+\\/entry-\\d+\\.html$/.test(h))"""
    )
    seen = []
    for h in hrefs:
        if h not in seen:
            seen.append(h)
    return seen[:SEARCH_CANDIDATES_PER_CYCLE]


def like_article(page, publish):
    """記事ページ(呼び出し側で既に開いている想定)でいいね!ボタンを押す。ボタンは本文下にあり
    遅延描画されるため、見つかるまで少しずつスクロールする(2026-11-06実測: 固定量のスクロールだと
    長い記事でボタンの手前までしか届かず見つからないことがあった)。
    戻り値: "liked" | "already_liked" | "not_found" | "dry_run" """
    dismiss_cookie_banner(page)
    liked_sel = "button:has-text('いいね!しました'), button:has-text('いいね！しました')"
    not_liked_sel = "button:has(span:text-is('いいね'))"

    found = None
    for _ in range(15):
        if page.locator(liked_sel).count() > 0:
            found = "already_liked"
            break
        if page.locator(not_liked_sel).count() > 0:
            found = "not_liked"
            break
        page.mouse.wheel(0, 1200)
        page.wait_for_timeout(500)
        at_bottom = page.evaluate(
            "window.innerHeight + window.scrollY >= document.body.scrollHeight - 5"
        )
        if at_bottom:
            break

    if found == "already_liked":
        return "already_liked"
    if found != "not_liked":
        return "not_found"

    btn = page.locator(not_liked_sel).first

    if not publish:
        return "dry_run"

    btn.click()
    page.wait_for_timeout(1500)
    return "liked"


def follow_blog(page, blog_id, publish):
    """https://blog.ameba.jp/reader.do?bnm=<blog_id> を開き、未フォローならフォローする。
    戻り値: "followed" | "already_following" | "not_found" | "dry_run" """
    page.goto(f"https://blog.ameba.jp/reader.do?bnm={blog_id}", wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(1500)

    if page.get_by_text("既にフォローしています", exact=False).count() > 0:
        return "already_following"

    btn = page.get_by_role("button", name="フォロー")
    if btn.count() == 0:
        return "not_found"

    if not publish:
        return "dry_run"

    btn.click()
    page.wait_for_timeout(2500)
    return "followed"


def run_cycle(ctx, state, publish):
    likes_today, follows_today = counts_today(state)
    likes_ok = likes_today < MAX_LIKES_PER_DAY
    follows_ok = follows_today < MAX_FOLLOWS_PER_DAY
    if not likes_ok and not follows_ok:
        print(f"本日の上限(いいね{MAX_LIKES_PER_DAY}/フォロー{MAX_FOLLOWS_PER_DAY})に達したため、本日はこれ以上行いません。")
        return

    query = random.choice(THEMES)
    page = ctx.new_page()
    try:
        print(f"検索: {query}")
        try:
            links = search_entry_links(page, query)
        except Exception as e:
            print(f"  検索に失敗(無視して続行): {e}")
            return
        if not links:
            print("  検索結果が見つかりませんでした。")
            return

        for link in links:
            m = ENTRY_URL_RE.match(link)
            if not m:
                continue
            blog_id, entry_id = m.group(1), m.group(2)
            if blog_id == OWN_BLOG_ID:
                continue
            entry_key = f"{blog_id}/{entry_id}"
            if entry_key in state.get("liked_entries", {}):
                continue

            print(f"  候補: {link}")
            try:
                page.goto(link, wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(1500)
                dismiss_cookie_banner(page)
                title_el = page.query_selector("h1, title")
                title_text = (title_el.inner_text() if title_el else "") or ""
                if is_spammy(title_text):
                    print("    スパムらしきタイトルのためスキップ。")
                    continue
            except Exception as e:
                print(f"    記事を開けませんでした(無視して次の候補へ): {e}")
                continue

            if likes_ok:
                result = like_article(page, publish)
                if result == "liked":
                    record_like(state, entry_key)
                    likes_today += 1
                    print(f"    いいねしました(本日 {likes_today}件目)。")
                elif result == "already_liked":
                    print("    既にいいね済みでした。")
                elif result == "dry_run":
                    print("    --publish 未指定のためドライラン: いいねボタンは押しません。")
                elif result == "not_found":
                    print("    いいねボタンが見つかりませんでした(ページ構造の変更の可能性)。")

            if follows_ok:
                fresult = follow_blog(page, blog_id, publish)
                if fresult == "followed":
                    record_follow(state, blog_id)
                    follows_today += 1
                    print(f"    @{blog_id} をフォローしました(本日 {follows_today}件目)。")
                elif fresult == "already_following":
                    print(f"    @{blog_id} は既にフォロー済みでした。")
                elif fresult == "dry_run":
                    print(f"    --publish 未指定のためドライラン: @{blog_id} はフォローしません。")
                elif fresult == "not_found":
                    print("    フォローボタンが見つかりませんでした(ページ構造の変更の可能性)。")
            return
        print("  候補をすべて確認しましたが、対象が見つかりませんでした(既に処理済み/自分のブログのみ)。")
    finally:
        page.close()


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="1サイクルだけ実行して終了(デフォルト)")
    mode.add_argument("--loop", action="store_true", help="無人で継続実行する(Ctrl+Cで終了)")
    parser.add_argument(
        "--publish", action="store_true", help="実際にいいね/フォローする(指定なしはドライラン)"
    )
    parser.add_argument(
        "--log-file",
        help="指定すると標準出力/標準エラーをこのファイルにUTF-8で追記する"
        "(PowerShellの *>> リダイレクトはコンソールのコードページ経由でデコードされ直されるため、"
        "UTF-8で書いた日本語が壊れる。x-auto-like.py で2026-11-06実測。無人実行時はこちらを使うこと)",
    )
    args = parser.parse_args()

    if args.log_file:
        log_f = open(args.log_file, "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = log_f
    else:
        try:
            sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
        except Exception:
            pass

    loop = args.loop
    window_start = time.time()

    while True:
        state = load_state()
        handle = acquire_mutex()
        if handle is None:
            print("他のジョブがロックを保持中のため、このサイクルはスキップします。")
        else:
            try:
                with sync_playwright() as p:
                    ctx = open_browser(p)
                    try:
                        run_cycle(ctx, state, args.publish)
                    finally:
                        ctx.close()
            except Exception as e:
                print(f"このサイクルでエラー(無視して続行): {e}")
            finally:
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
