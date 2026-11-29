# -*- coding: utf-8 -*-
"""X (Twitter) の片思いフォロー整理 — 自分をフォローしていないアカウントをアンフォロー。

判定（3重チェック。1つでも「フォローされている」なら絶対にアンフォローしない）:
  1. 自分のフォロワー一覧を全件取得し、プロフィールのフォロワー数と照合（取りこぼしがあれば中止）
  2. フォロー中一覧のセルに「フォローされています」表示がない
  3. アンフォロー直前に相手のプロフィールで「フォローされています」表示がない

data/x_user_data の Chromium プロフィールは他の X ジョブ（auto-like / follow / reply / 投稿）と
共有なので、それらと同じミューテックスを取り、BATCH_SIZE 件ごとにブラウザを閉じてロックを手放す。

一度スキップしたアカウントは x-unfollow-log.jsonl から読み出して候補から除外する。
対象は「課金ボタン」と「2日以上プロフィールが読み込めなかったアカウント」。后者は
data/x-unfollow-report.json / .md にも一覧を出力する。除外しないと毎回同じ先頭数件が
連続失敗して、実際のアンフォローが進まないため。

「一時的に制限されています」の警告画面が出るアカウントは「プロフィールを表示する」を
自動で押してから本画面のボタンを確認する（2026-11-28 実機確認。修正前の skip_not_loaded
はこれによる誤判定で、除外カウントには含めない）。

使い方:
  python scripts/x-unfollow-non-mutual.py --dry-run      # 候補一覧だけ出力
  python scripts/x-unfollow-non-mutual.py [--limit N]    # 本番（既定は50〜100件のランダム）
"""

import argparse
import ctypes
import json
import os
import random
import re
import sys
import time
from datetime import datetime

from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILE = os.path.join(BASE, "data", "x_user_data")
LOG_PATH = os.path.join(BASE, "data", "x-unfollow-log.jsonl")
CANDIDATES_PATH = os.path.join(BASE, "data", "x-unfollow-candidates.json")
REPORT_PATH = os.path.join(BASE, "data", "x-unfollow-report.json")
REPORT_MD_PATH = os.path.join(BASE, "data", "x-unfollow-report.md")

# 毎回同じ件数だと機械的に見えるため、実行ごとに範囲内でランダムに決める。
# 2026-11-19: 仮ラベルを受けて 100〜150 → 5〜10 に引き下げ、
# 2026-11-25: ユーザー指示で 5〜10 → 50〜100 に引き上げ（他ジョブの上限は据え置き）。
DEFAULT_LIMIT_RANGE = (50, 100)
BATCH_SIZE = 5
BATCH_PAUSE_RANGE = (60, 120)  # 秒。この間に他ジョブがロックを取れる
# 課金ボタンは毎回同じ結果になるので一度スキップしたら永続的に除外
PERMANENT_SKIP_ACTIONS = {"skip_subscription_button"}
# プロフィール未読込は一時的なら再試行するが、別日に2回以上続くアカウントは除外してレポートに出す
NOT_LOADED_ACTION = "skip_not_loaded"
BLOCKED_DAYS = 2
# 2026-11-28以前の未読込は「一時的に制限されています」の警告画面による誤判定。
# 自動で「プロフィールを表示する」を押すよう修正したので、除外カウントには含めない。
NOT_LOADED_EXCLUDE_AFTER = "2026-11-29"
# 凍結・非公開アカウント等で、表示フォロワー数と一覧の件数は数件ずれることがある
FOLLOWER_TOLERANCE = 3
MAX_CONSECUTIVE_FAILURES = 5

MUTEX_NAME = "Local\\kingsworksub-blog-x-jobs"
# 既定は blog-x-*-task の LockWaitMin と同じ15分。手動で大量件数を処理する場合は
# X_MUTEX_WAIT_SEC で延長できる（他ジョブのロックが長く空かないときの再試行用）。
MUTEX_WAIT_MS = int(float(os.environ.get("X_MUTEX_WAIT_SEC", "900")) * 1000)

INIT_SCRIPT = "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"

# サイドバーの「おすすめユーザー」を拾わないよう primaryColumn 内に限定
COLLECT_CELLS_JS = """() => Array.from(
    document.querySelectorAll('[data-testid="primaryColumn"] [data-testid="UserCell"]')
).map(cell => {
    const link = cell.querySelector('a[href^="/"]');
    const handle = link ? link.getAttribute('href').split('/')[1] : '';
    const nameLink = Array.from(cell.querySelectorAll('a[href^="/"]')).find(a => a.innerText.trim());
    const name = nameLink ? nameLink.innerText.split('\\n')[0] : '';
    const followsMe = !!cell.querySelector('[data-testid="userFollowIndicator"]')
        || cell.innerText.includes('フォローされています');
    return {handle, name, followsMe};
}).filter(u => u.handle)"""

PROFILE_FOLLOWS_ME_JS = """() => {
    const col = document.querySelector('[data-testid="primaryColumn"]');
    if (!col) return true;
    if (col.querySelector('[data-testid="userFollowIndicator"]')) return true;
    const header = col.querySelector('[data-testid="UserName"]');
    return !!(header && header.innerText.includes('フォローされています'));
}"""


def acquire_mutex(timeout_ms=MUTEX_WAIT_MS):
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if not handle:
        return None
    WAIT_OBJECT_0 = 0
    WAIT_ABANDONED = 0x80
    if kernel32.WaitForSingleObject(handle, timeout_ms) in (WAIT_OBJECT_0, WAIT_ABANDONED):
        return handle
    kernel32.CloseHandle(handle)
    return None


def release_mutex(handle):
    if handle:
        ctypes.windll.kernel32.ReleaseMutex(handle)
        ctypes.windll.kernel32.CloseHandle(handle)


def open_browser(p):
    os.makedirs(PROFILE, exist_ok=True)
    ctx = p.chromium.launch_persistent_context(
        user_data_dir=PROFILE,
        headless=False,
        viewport={"width": 1280, "height": 1600},
        args=["--disable-blink-features=AutomationControlled"],
    )
    ctx.add_init_script(INIT_SCRIPT)
    return ctx


def get_my_handle(page):
    """ログイン中のハンドルを返す。未ログインなら None。"""
    try:
        page.goto("https://x.com/home", wait_until="domcontentloaded", timeout=20000)
        btn = page.wait_for_selector('[data-testid="SideNav_AccountSwitcher_Button"]', timeout=10000)
        m = re.search(r"@(\w+)", btn.inner_text())
        return m.group(1) if m else None
    except PWTimeout:
        return None


def parse_count(text):
    """'1,779 フォロー中' → 1779。'1.2万' のような概数は検証できないので None。"""
    m = re.search(r"([\d,.]+)\s*(万|K|M)?", text or "")
    if not m or m.group(2):
        return None
    return int(m.group(1).replace(",", "").replace(".", ""))


def get_profile_counts(page, me):
    page.goto(f"https://x.com/{me}", wait_until="domcontentloaded", timeout=20000)
    page.wait_for_selector(f'a[href="/{me}/following" i]', timeout=15000)
    texts = page.evaluate("""(me) => {
        const pick = (paths) => {
            for (const p of paths) {
                const a = document.querySelector(`a[href="/${me}/${p}" i]`);
                if (a) return a.innerText;
            }
            return '';
        };
        return {following: pick(['following']), followers: pick(['verified_followers', 'followers'])};
    }""", me)
    return parse_count(texts["following"]), parse_count(texts["followers"])


def collect_list(page, url, label):
    """一覧ページを最後までスクロールして全ユーザーを取得（表示順を保持）。"""
    page.goto(url, wait_until="domcontentloaded", timeout=20000)
    try:
        page.wait_for_selector('[data-testid="primaryColumn"] [data-testid="UserCell"]', timeout=20000)
    except PWTimeout:
        print(f"  {label}: 0 件（一覧が表示されませんでした）")
        return []
    page.wait_for_timeout(2000)

    users = {}
    stall = 0
    # 仮想スクロールなので高さ比較では終端を判定できない。新規が10回連続で出なければ終了
    while stall < 10:
        before = len(users)
        for u in page.evaluate(COLLECT_CELLS_JS):
            key = u["handle"].lower()
            if key in users:
                users[key]["followsMe"] = users[key]["followsMe"] or u["followsMe"]
            else:
                users[key] = u
        stall = 0 if len(users) > before else stall + 1
        if len(users) // 100 > before // 100:
            print(f"  {label}: {len(users)} 件...")
        page.evaluate("window.scrollBy(0, window.innerHeight * 0.8)")
        page.wait_for_timeout(1200 if stall == 0 else 2500)

    print(f"  {label}: {len(users)} 件")
    return list(users.values())


def read_log_entries():
    """アンフォローログを読み出す（壊れた行は無視）。"""
    entries = []
    if not os.path.exists(LOG_PATH):
        return entries
    with open(LOG_PATH, "r", encoding="utf-8") as f:
        for line in f:
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get("target_handle"):
                entries.append(entry)
    return entries


def load_exclusions(entries):
    """除外ハンドルと、未読込が続いたアカウントをログから作る。"""
    subscription = set()
    not_loaded_days = {}
    not_loaded_counts = {}
    old_notice = {}
    for entry in entries:
        handle = entry["target_handle"].strip().lower()
        action = entry.get("action")
        if action in PERMANENT_SKIP_ACTIONS:
            subscription.add(handle)
        elif action == NOT_LOADED_ACTION:
            day = (entry.get("timestamp") or "")[:10]
            # 修正前の警告画面による誤判定は除外せず、レポートには「修正済み」として残す
            if day and day < NOT_LOADED_EXCLUDE_AFTER:
                old_notice[handle] = old_notice.get(handle, 0) + 1
                continue
            if day:
                not_loaded_days.setdefault(handle, set()).add(day)
            not_loaded_counts[handle] = not_loaded_counts.get(handle, 0) + 1

    blocked = [
        {
            "handle": handle,
            "days": sorted(days),
            "count": not_loaded_counts[handle],
        }
        for handle, days in not_loaded_days.items()
        if len(days) >= BLOCKED_DAYS
    ]
    blocked.sort(key=lambda b: b["handle"])
    excluded = subscription | {b["handle"] for b in blocked}
    return excluded, subscription, blocked, old_notice


def write_report(before, after, subscription, blocked, names, old_notice):
    """除外したアカウントを JSON / Markdown レポートに出力する。"""
    now = datetime.now().isoformat()
    blocked_report = [
        {
            "handle": b["handle"],
            "name": names.get(b["handle"], ""),
            "not_loaded_days": b["days"],
            "not_loaded_count": b["count"],
        }
        for b in blocked
    ]
    notice_report = [
        {
            "handle": handle,
            "name": names.get(handle, ""),
            "count": count,
            "status": "fixed: restricted-profile notice is now dismissed automatically",
        }
        for handle, count in sorted(old_notice.items())
    ]
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(
            {
                "generated_at": now,
                "candidates_before": before,
                "candidates_after": after,
                "excluded_subscription": len(subscription),
                "excluded_not_loaded": len(blocked_report),
                "blocked_accounts": blocked_report,
                "restricted_notice_before_fix": notice_report,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    lines = [
        "# X アンフォロー レポート",
        "",
        f"- 生成: {now}",
        f"- 片思い候補: {before} 件 → 除外後 {after} 件",
        f"- 課金ボタンで除外: {len(subscription)} 件",
        f"- 未読込が{BLOCKED_DAYS}日以上続いて除外: {len(blocked_report)} 件",
        "",
        "## 未読込が続いて除外したアカウント",
        "",
        "| handle | name | 日付 | 回数 |",
        "|---|---|---|---|",
    ]
    for b in blocked_report:
        lines.append(f"| @{b['handle']} | {b['name']} | {', '.join(b['not_loaded_days'])} | {b['not_loaded_count']} |")
    if not blocked_report:
        lines.append("| (なし) | | | |")
    lines.extend([
        "",
        "## 修正前に制限警告で未読込だったアカウント（現在は自動で表示）",
        "",
        "| handle | name | 未読込回数 |",
        "|---|---|---|",
    ])
    for b in notice_report:
        lines.append(f"| @{b['handle']} | {b['name']} | {b['count']} |")
    if not notice_report:
        lines.append("| (なし) | | |")
    lines.append("")
    with open(REPORT_MD_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return blocked_report


def build_candidates(page):
    """片思い候補を古い順で返す。安全に判定できない場合は None。"""
    me = get_my_handle(page)
    if not me:
        print("Error: X にログインされていません（`python scripts/post-to-x.py --login`）")
        return None
    print(f"ログイン中: @{me}")

    exp_following, exp_followers = get_profile_counts(page, me)
    print(f"プロフィール表示: フォロー中 {exp_following} / フォロワー {exp_followers}")
    print()

    print("フォロワー一覧を取得中...")
    followers = {}
    for path in ("followers", "verified_followers"):
        for u in collect_list(page, f"https://x.com/{me}/{path}", path):
            followers[u["handle"].lower()] = u
    print(f"フォロワー合計: {len(followers)} 件")

    if exp_followers is None or len(followers) + FOLLOWER_TOLERANCE < exp_followers:
        print(f"Error: フォロワーの取得が不完全です（取得 {len(followers)} / 表示 {exp_followers}）")
        print("  相互フォローを誤ってアンフォローしないよう、処理を中止します")
        return None
    print()

    print("フォロー中一覧を取得中...")
    following = collect_list(page, f"https://x.com/{me}/following", "following")
    print()

    mutual = [u for u in following if u["handle"].lower() in followers or u["followsMe"]]
    missed = [u for u in following if u["followsMe"] and u["handle"].lower() not in followers]
    candidates = [u for u in following if u["handle"].lower() not in followers and not u["followsMe"]]
    # 一覧は新しい順。最近フォローした相手にはフォローバックの猶予を残すため古い順に処理
    candidates.reverse()

    # 課金ボタン／未読込が続く相手はログから除外しないと、毎回同じ先頭が潰れて進まない
    names = {u["handle"].lower(): u.get("name", "") for u in candidates}
    excluded, subscription, blocked, old_notice = load_exclusions(read_log_entries())
    before = len(candidates)
    candidate_handles = set(names)
    removed_subscription = len(subscription & candidate_handles)
    removed_blocked = len({b["handle"] for b in blocked} & candidate_handles)
    candidates = [u for u in candidates if u["handle"].lower() not in excluded]
    print(f"スキップ済み（ログで除外）: {before - len(candidates)} 件"
          f"（課金 {removed_subscription} / 未読込{BLOCKED_DAYS}日以上 {removed_blocked}）")

    blocked_report = write_report(before, len(candidates), subscription, blocked, names, old_notice)
    if blocked_report:
        print(f"未読込が{BLOCKED_DAYS}日以上続いたアカウント（レポートに出力）:")
        for b in blocked_report[:30]:
            print(f"  @{b['handle']} ({b['name']}) — {', '.join(b['not_loaded_days'])} ({b['not_loaded_count']}回)")
        if len(blocked_report) > 30:
            print(f"  ...ほか {len(blocked_report) - 30} 件")
        print(f"  → {REPORT_MD_PATH}")

    with open(CANDIDATES_PATH, "w", encoding="utf-8") as f:
        json.dump(candidates, f, ensure_ascii=False, indent=2)

    print(f"フォロー中: {len(following)} 件（表示 {exp_following}）")
    print(f"  相互フォロー: {len(mutual)} 件")
    print(f"  片思い（候補）: {len(candidates)} 件 → {CANDIDATES_PATH}")
    if missed:
        print(f"  ※フォロワー一覧に無いがセルに「フォローされています」表示: {len(missed)} 件（除外済み）")
    print()
    return candidates


def unfollow_if_safe(page, handle):
    """プロフィールで最終確認してからアンフォロー。結果ステータスを返す。"""
    page.goto(f"https://x.com/{handle}", wait_until="domcontentloaded", timeout=20000)
    col = '[data-testid="primaryColumn"]'
    # 一時的に制限されたアカウントは警告画面が出て、UserName / フォローボタンが描画されない。
    # 手動で「プロフィールを表示する」を押すのと同じ操作を自動で行う（2026-11-28 実機確認）。
    try:
        page.wait_for_selector(
            f'{col} [data-testid="UserName"], {col} [data-testid="empty_state_button_text"]',
            timeout=15000,
        )
    except PWTimeout:
        return "skip_not_loaded"
    try:
        notices = page.locator(f'{col} [data-testid="empty_state_button_text"]')
        if notices.count():
            notice = notices.first
            if re.search(r"プロフィールを表示する|View profile", notice.inner_text() or ""):
                notice.click()
                page.wait_for_timeout(1500)
    except Exception:
        pass
    try:
        page.wait_for_selector(f'{col} [data-testid="UserName"]', timeout=15000)
        page.wait_for_selector(
            f'{col} [data-testid$="-unfollow"], {col} [data-testid$="-follow"], {col} [data-testid$="-cancel"]',
            timeout=15000,
        )
    except PWTimeout:
        return "skip_not_loaded"
    page.wait_for_timeout(800)

    if page.evaluate(PROFILE_FOLLOWS_ME_JS):
        return "skip_follows_me"

    btn = page.locator(f'{col} [data-testid$="-unfollow"]').first
    if btn.count() == 0:
        return "skip_not_following"
    label = (btn.get_attribute("aria-label") or "").strip()
    # サブスク提供アカウントは同じ "-unfollow" testid が「購入する～@handle」（月額課金）ボタンになる。
    # 2026-11-07 の初回本番で実際に購入シートを開いてしまったため、ラベル完全一致以外は絶対に押さない
    if "購入" in label:
        return "skip_subscription_button"
    if not re.fullmatch(rf"(フォロー中|Following) @{re.escape(handle)}", label, re.IGNORECASE):
        return "skip_button_mismatch"
    user_id = btn.get_attribute("data-testid").rsplit("-", 1)[0]

    btn.click()
    confirm = page.locator('[data-testid="confirmationSheetConfirm"]')
    try:
        confirm.wait_for(timeout=5000)
    except PWTimeout:
        page.keyboard.press("Escape")
        return "failed"
    if not re.search(r"フォロー解除|Unfollow", confirm.inner_text()):
        page.keyboard.press("Escape")
        return "skip_unexpected_dialog"
    confirm.click()

    # 下部の「おすすめユーザー」にも -follow ボタンがあるので、同じユーザーIDのボタンで検証する
    try:
        page.wait_for_selector(f'[data-testid="{user_id}-follow"]', timeout=8000)
        return "unfollowed"
    except PWTimeout:
        return "failed"


def log_action(action, handle, reason=""):
    entry = {"timestamp": datetime.now().isoformat(), "action": action, "target_handle": handle, "reason": reason}
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def with_locked_browser(fn):
    """共有ミューテックスを取ってブラウザを開き fn(page) を実行。ロックが取れなければ (False, None)。"""
    handle = acquire_mutex()
    if handle is None:
        return False, None
    try:
        with sync_playwright() as p:
            ctx = open_browser(p)
            try:
                return True, fn(ctx.new_page())
            finally:
                ctx.close()
    finally:
        release_mutex(handle)


def main():
    parser = argparse.ArgumentParser(description="X の片思いフォロー整理")
    parser.add_argument("--dry-run", action="store_true", help="候補一覧を出力するだけでアンフォローしない")
    parser.add_argument("--limit", type=int, default=None,
                        help=f"最大アンフォロー件数（デフォルト: {DEFAULT_LIMIT_RANGE[0]}〜{DEFAULT_LIMIT_RANGE[1]} のランダム）")
    parser.add_argument("--log-file", help="標準出力/標準エラーをこのファイルにUTF-8で追記する（無人実行用）")
    args = parser.parse_args()

    if args.log_file:
        sys.stdout = sys.stderr = open(args.log_file, "a", encoding="utf-8", buffering=1)
    else:
        sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    if args.limit is None:
        args.limit = random.randint(*DEFAULT_LIMIT_RANGE)

    print(f"=== {datetime.now():%Y-%m-%d %H:%M:%S} {'ドライラン' if args.dry_run else '本番実行'}: 最大 {args.limit} 件アンフォロー")

    got_lock, candidates = with_locked_browser(build_candidates)
    if not got_lock:
        print("他の X ジョブがロックを保持し続けているため中止します")
        sys.exit(1)
    if candidates is None:
        sys.exit(1)

    if args.dry_run:
        for u in candidates[:30]:
            print(f"  @{u['handle']} ({u['name']})")
        if len(candidates) > 30:
            print(f"  ...ほか {len(candidates) - 30} 件")
        return

    targets = candidates[: args.limit]
    stats = {}
    state = {"done": 0, "consecutive_failures": 0, "aborted": False}

    def run_batch(page, batch):
        for u in batch:
            state["done"] += 1
            handle = u["handle"]
            print(f"[{state['done']}/{len(targets)}] @{handle} ({u['name']}) — ", end="", flush=True)
            try:
                status = unfollow_if_safe(page, handle)
            except Exception as e:
                status = "failed"
                print(f"例外: {e} — ", end="")
            stats[status] = stats.get(status, 0) + 1
            log_action(status, handle, "non_mutual")
            print(status)

            if status in ("failed", "skip_not_loaded"):
                state["consecutive_failures"] += 1
            else:
                state["consecutive_failures"] = 0
            if state["consecutive_failures"] >= MAX_CONSECUTIVE_FAILURES:
                print(f"失敗が {MAX_CONSECUTIVE_FAILURES} 回連続したため中断します（レート制限の可能性）")
                state["aborted"] = True
                return
            page.wait_for_timeout(random.randint(3000, 6000))

    for start in range(0, len(targets), BATCH_SIZE):
        if start > 0:
            time.sleep(random.randint(*BATCH_PAUSE_RANGE))
        got_lock, _ = with_locked_browser(lambda page: run_batch(page, targets[start:start + BATCH_SIZE]))
        if not got_lock:
            print("他の X ジョブがロックを保持し続けているため、残りは次回に回します")
            break
        if state["aborted"]:
            break

    print()
    print("=" * 50)
    for k, v in sorted(stats.items()):
        print(f"{k}: {v}")
    print("=" * 50)


if __name__ == "__main__":
    main()
