# -*- coding: utf-8 -*-
"""ブログ紹介ポストとは別に、普通のつぶやきをXへ自動投稿するジョブ。

2026-12-01 ユーザー依頼:
- 既存のブログ紹介ポスト（blog-post パイプライン）と自動改善ポスト
  （x_auto_improve.py）はそのまま残し、それらに加えて「普通のつぶやき」を出す。
- 話題はウイスキー／DTM・音楽／映画・読書／PC・自宅サーバーなど、
  アカウントの趣味の範囲からローテーションする。
- ブログ記事の紹介・URL・ハッシュタグは一切付けない。
- 1日の投稿数は15〜30件。当日の目標件数をランダムに決め、投稿間隔も
  残り時間と残り件数からランダムに調整する（--loop 常駐）。

安全策:
- 生成は x_llm.py の無料 opencode モデルチェーンのみ（Claude 不使用）。
- x_content_guard(strict=True) と重複チェックを通った文だけ投稿する。
- 当日の目標件数は X_NORMAL_POSTS_PER_DAY_MIN〜X_MAX_NORMAL_POSTS_PER_DAY
  （既定15〜30）。間隔は X_NORMAL_POST_INTERVAL_MIN/MAX 分の範囲に収める。
- 共有ミューテックスを取得して data/x_user_data の同時利用を避ける。
- --publish を付けない限り投稿せず、状態ファイルも書き換えない。

使い方:
  python scripts/x-normal-post.py --once --ignore-lock    # 1回だけドライラン
  python scripts/x-normal-post.py --once --publish         # 1回だけ実際に投稿
  python scripts/x-normal-post.py --loop --publish         # 常駐してランダム周期で投稿
  python scripts/x-normal-post.py --once --publish --force # 目標件数・時間帯を無視（テスト用）
"""
from __future__ import annotations

import argparse
import ctypes
import datetime
import difflib
import importlib.util
import json
import os
import random
import shutil
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

BASE = Path(__file__).resolve().parent.parent
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import x_content_guard  # noqa: E402
import x_image_search  # noqa: E402
import x_llm  # noqa: E402
import x_web_context  # noqa: E402
from x_automation_config import get_limit  # noqa: E402

STATE_PATH = BASE / "data" / "x-normal-post-state.json"
GUARD_LOG_PATH = BASE / "data" / "x-consulting" / "normal-post-guard.jsonl"
IMAGE_ATTEMPT_LOG_PATH = BASE / "data" / "x-consulting" / "normal-post-image.jsonl"

MUTEX_NAME = "Local\\kingsworksub-blog-x-jobs"
MUTEX_WAIT_MS = int(float(os.environ.get("X_MUTEX_WAIT_SEC", "900")) * 1000)
SKIP_JOB_MUTEX = os.environ.get("X_SKIP_JOB_MUTEX") == "1"

JST = datetime.timezone(datetime.timedelta(hours=9))
CANDIDATES_PER_RUN = max(1, min(5, int(os.environ.get("X_NORMAL_POST_CANDIDATES", "3"))))
GENERATION_ATTEMPTS = 3
MIN_TEXT_LEN = 40  # 正規化後の文字数。これ未満は中身のないつぶやきとして捨てる。
MAX_WEIGHTED_LEN = 270  # Xの280加重カウントに少し余裕を持たせる。

# 投稿時刻の窓（JST）。15〜30件/日を無理なく散らすため、既定は 07:00〜23:59。
ACTIVE_FROM_HOUR = int(os.environ.get("X_NORMAL_POST_FROM_HOUR", "7"))
ACTIVE_TO_HOUR = int(os.environ.get("X_NORMAL_POST_TO_HOUR", "23"))
USE_WEB_CONTEXT = os.environ.get("X_NORMAL_POST_WEB_CONTEXT", "1") != "0"
# 連続実行やタスク二重起動で同じ分に重ならないための最低間隔（分）。
MIN_GAP_MIN = int(os.environ.get("X_NORMAL_POST_MIN_GAP_MIN", "10"))

# 話題のローテーション用。x-auto-like.py / x-high-reach-comment.py の検索語と
# 同じ趣味の範囲に揃える（アカウントの文体から外れる話題は増やさない）。
# 2026-12-01 ユーザー指示：抽象的な「心に残る」などのぼんやりした表現を避け、
# 具体的な固有名詞（作品名、著者、カクテルの名前、機材の型番など）をWeb検索で引くなりして
# リアルで自然な描写にする。
TOPICS: list[dict[str, str]] = [
    {"name": "ウイスキー", "query": "シングルモルト スモーキー 銘柄 味わい", "hint": "特定の銘柄のピート香や潮気、口当たりの具体的な感想", "image_fallback": "whisky bottle"},
    {"name": "ハイボール", "query": "ハイボール 美味しい 割り方 グラス", "hint": "炭酸の強さやウイスキーとソーダの比率のこだわり", "image_fallback": "highball glass"},
    {"name": "カクテル", "query": "自宅 カクテル レシピ ジン", "hint": "ジントニックやマティーニなど具体的なカクテルの味の感想", "image_fallback": "cocktail glass"},
    {"name": "酒器", "query": "酒器 薄手 グラス 日本酒 ウイスキー", "hint": "口当たりの薄いグラスや陶器の質感による変化", "image_fallback": "sake cup"},
    {"name": "DTM", "query": "DTM 音楽制作 プラグイン コンプレッサー", "hint": "特定のプラグイン名やEQの掛け方の手応え", "image_fallback": "audio mixing console"},
    {"name": "DAW", "query": "Logic Pro Ableton Live ワークフロー", "hint": "DAWの特定のショートカットやルーティンの快適さ", "image_fallback": "synthesizer keyboard"},
    {"name": "ジャズ", "query": "ジャズ 名盤 1950年代 ピアノ", "hint": "特定のアルバムやプレイヤーの演奏の空気感", "image_fallback": "alto saxophone"},
    {"name": "レコード", "query": "レコード プレイヤ カートリッジ 針", "hint": "アナログ盤のノイズや音の太さの手触り", "image_fallback": "vinyl record player"},
    {"name": "映画", "query": "映画 2026 公開 話題作 脚本", "hint": "最近観た作品のワンシーンやカメラワークの印象", "image_fallback": "cinema screen"},
    {"name": "読書", "query": "小説 文庫 2026 話題 結末", "hint": "特定の小説のタイトルや、読後のすっきりした結末の余韻", "image_fallback": "bookshelf"},
    {"name": "自宅サーバー", "query": "自宅サーバー Proxmox NAS 構築", "hint": "M.2 SSDの換装やコンテナの構築のちょっとした苦労", "image_fallback": "server rack"},
    {"name": "自作PC", "query": "自作PC ケース 静音 130mm ファン", "hint": "パーツの配線や静音ファンの静けさの体感", "image_fallback": "PC case fan"},
    {"name": "ヘッドホン", "query": "ヘッドホン 有線 開放型 試聴", "hint": "特定のヘッドホンの低音の抜けや側圧の装着感", "image_fallback": "over-ear headphones"},
    {"name": "オーディオ", "query": "オーディオ インシュレーター スピーカー", "hint": "インシュレーターの素材による音の締まり方の違い", "image_fallback": "stereo speaker"},
    {"name": "プログラミング", "query": "Python リファクタリング 綺麗 効率", "hint": "コードをリファクタリングしてスッキリした瞬間の感覚", "image_fallback": "computer keyboard closeup"},
]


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


# ---------------------------------------------------------------------------
# Mutex（他Xジョブと data/x_user_data を同時に使わない）
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# State / caps
# ---------------------------------------------------------------------------

def load_state() -> dict[str, Any]:
    state = load_json(STATE_PATH, {})
    if not isinstance(state, dict):
        state = {}
    state.setdefault("version", 1)
    state.setdefault("daily_counts", {})
    state.setdefault("daily_targets", {})
    state.setdefault("history", [])
    state.setdefault("last_post_at", "")
    return state


def posts_today(state: dict[str, Any], date: str) -> int:
    try:
        return int((state.get("daily_counts") or {}).get(date, 0))
    except (TypeError, ValueError):
        return 0


def daily_target(state: dict[str, Any], date: str, persist: bool) -> int:
    """当日の目標投稿数（15〜30）を返す。日付ごとに1回だけランダム決定する。

    persist=False（ドライラン）では状態を書き換えない。
    """
    lo = get_limit("X_NORMAL_POSTS_PER_DAY_MIN", 15)
    hi = get_limit("X_MAX_NORMAL_POSTS_PER_DAY", 30)
    if hi < lo:
        lo, hi = hi, lo
    targets = state.setdefault("daily_targets", {})
    raw = targets.get(date)
    try:
        target = int(raw) if raw is not None else 0
    except (TypeError, ValueError):
        target = 0
    if target <= 0:
        target = random.randint(max(0, lo), max(0, hi))
        if persist:
            targets[date] = target
            # 古い日付は14日分だけ残す
            for key in sorted(targets)[:-14]:
                targets.pop(key, None)
            save_json(STATE_PATH, state)
    # 設定変更で範囲が狭まった場合は当日分もクランプする
    return max(lo, min(hi, target))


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


def active_window_end(now: datetime.datetime | None = None) -> datetime.datetime:
    now = now or now_jst()
    return now.replace(hour=ACTIVE_TO_HOUR, minute=59, second=59, microsecond=0)


def seconds_until_active_start(now: datetime.datetime | None = None) -> int:
    """次の投稿時間帯の開始まで待つ秒数（少しランダムにずらす）。"""
    now = now or now_jst()
    start = now.replace(hour=ACTIVE_FROM_HOUR, minute=0, second=0, microsecond=0)
    if now >= start:
        start += datetime.timedelta(days=1)
    return int(max(60, (start - now).total_seconds() + random.uniform(0, 300)))


def next_interval_seconds(state: dict[str, Any], date: str) -> int:
    """残り時間と残り件数から次の投稿までの秒数をランダムに決める。

    目標件数に届くよう「残り時間 ÷ 残り件数」を基準に 0.65〜1.35 倍で揺らし、
    X_NORMAL_POST_INTERVAL_MIN/MAX 分の範囲に収める。
    """
    now = now_jst()
    target = daily_target(state, date, persist=False)
    used = posts_today(state, date)
    remaining = max(0, target - used)
    end = active_window_end(now)
    if remaining <= 0 or now >= end or not in_active_window(now):
        return seconds_until_active_start(now)

    avg = max(0.0, (end - now).total_seconds()) / max(1, remaining)
    sec = avg * random.uniform(0.65, 1.35)
    lo = get_limit("X_NORMAL_POST_INTERVAL_MIN", 25) * 60
    hi = get_limit("X_NORMAL_POST_INTERVAL_MAX", 90) * 60
    if hi < lo:
        lo, hi = hi, lo
    return int(max(lo, min(hi, sec)))


def recent_history(state: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    rows = state.get("history") or []
    return [r for r in rows[-limit:] if isinstance(r, dict)]


def record(state: dict[str, Any], entry: dict[str, Any], published: bool) -> None:
    rows = state.setdefault("history", [])
    rows.append(entry)
    state["history"] = rows[-120:]
    if published:
        counts = state.setdefault("daily_counts", {})
        date = today_key()
        counts[date] = int(counts.get(date, 0)) + 1
        state["last_post_at"] = now_iso()
    save_json(STATE_PATH, state)


def log_blocked(reasons: list[str], text: str, model: str) -> None:
    entry = {
        "at": now_iso(),
        "kind": "normal_post",
        "reasons": reasons,
        "model": model,
        "text_head": (text or "")[:80],
    }
    try:
        GUARD_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with GUARD_LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def log_image_attempt(entry: dict[str, Any]) -> None:
    entry = {"at": now_iso(), **entry}
    try:
        IMAGE_ATTEMPT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with IMAGE_ATTEMPT_LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Text generation / validation
# ---------------------------------------------------------------------------

_URL_RE = re.compile(r"https?://\S+")
_MENTION_RE = re.compile(r"(?<![\w])@[A-Za-z0-9_]{1,15}")
_EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")


def weighted_len(text: str) -> int:
    """post-to-x.py の x_weighted_len と同じく、全角2・半角1で数える。"""
    text = _URL_RE.sub("x" * 23, text)
    total = 0
    for ch in text:
        cp = ord(ch)
        wide = (
            0x1100 <= cp <= 0x115F
            or 0x2E80 <= cp <= 0xA4CF
            or 0xAC00 <= cp <= 0xD7A3
            or 0xF900 <= cp <= 0xFAFF
            or 0xFE30 <= cp <= 0xFE6F
            or 0xFF00 <= cp <= 0xFF60
            or 0xFFE0 <= cp <= 0xFFE6
            or 0x1F300 <= cp <= 0x1FAFF
            or 0x20000 <= cp <= 0x3FFFD
        )
        total += 2 if wide else 1
    return total


def sanitize(text: str) -> str:
    text = (text or "").strip().strip('"').strip("'").strip()
    text = _URL_RE.sub("", text)
    text = _MENTION_RE.sub("", text)
    text = re.sub(r"#\S+", "", text)
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text)
    text = re.sub(r"[ \t\u3000]+", " ", text)
    text = re.sub(r"\r\n?", "\n", text)
    text = re.sub(r"\n{2,}", " ", text).strip()
    emojis = _EMOJI_RE.findall(text)
    if len(emojis) > 1:
        for e in emojis[1:]:
            text = text.replace(e, "", 1)
    while weighted_len(text) > MAX_WEIGHTED_LEN and len(text) > 20:
        cut = max(text.rfind("。"), text.rfind("！"), text.rfind("？"), text.rfind("\n"))
        if cut < 10:
            cut = len(text) - 2
        text = text[:cut].rstrip()
    return text.strip()


def _norm(text: str) -> str:
    return re.sub(r"[\s\W_]+", "", (text or "").lower())


def is_duplicate(text: str, state: dict[str, Any], others: list[str] | None = None) -> bool:
    a = _norm(text)
    if len(a) < 10:
        return True
    history = [str(r.get("text") or "") for r in recent_history(state, 50)]
    for candidate in history + list(others or []):
        b = _norm(candidate)
        if not b or len(b) < 10:
            continue
        if a in b or b in a:
            return True
        if difflib.SequenceMatcher(None, a, b).ratio() >= 0.72:
            return True
    return False


def pick_topics(state: dict[str, Any], count: int) -> list[dict[str, str]]:
    recent = [str(r.get("topic") or "") for r in recent_history(state, 12)]
    fresh = [t for t in TOPICS if t["name"] not in recent]
    pool = fresh if len(fresh) >= count else TOPICS
    return random.sample(pool, min(count, len(pool)))


def model_from_log(log: list[str]) -> str:
    """生成ログの成功行から採用モデル名を取る（無ければ空文字）。"""
    for line in reversed(log or []):
        m = re.match(r"\[✓\] ([^:]+):", line)
        if m:
            return m.group(1)
    return ""


def collect_context(topics: list[dict[str, str]]) -> list[dict[str, str]]:
    if not USE_WEB_CONTEXT or not topics:
        return []
    try:
        return x_web_context.search_context(topics[0]["query"], limit=2)
    except Exception:
        return []


def build_ctx(state: dict[str, Any], topics: list[dict[str, str]], retry_hint: str = "") -> dict[str, Any]:
    rows = recent_history(state, 12)
    return {
        "count": CANDIDATES_PER_RUN,
        "preferred_topics": [f"{t['name']}（{t['hint']}）" for t in topics],
        "recent_topics": [str(r.get("topic") or "") for r in rows if r.get("topic")],
        "recent_posts": [str(r.get("text") or "") for r in rows if r.get("text")],
        "context": collect_context(topics),
        "retry_hint": retry_hint,
    }


def choose_candidate(
    generated: dict[str, str],
    image_queries: dict[str, str],
    state: dict[str, Any],
    llm_log: list[str],
    model: str,
) -> tuple[str, str, str] | tuple[None, str, str]:
    """ガード・重複を通した1件を選ぶ。

    戻り値: 成功時 (本文, "", 画像検索語)。失敗時 (None, skip_reason, "")。
    """
    reasons_all: list[str] = []
    kept: list[tuple[str, str]] = []  # (text, key)
    for key in sorted(generated, key=lambda k: (len(k), k)):
        text = sanitize(str(generated[key] or ""))
        if len(text) < MIN_TEXT_LEN:
            llm_log.append(f"[!] {key}: 本文が短すぎるため除外")
            continue
        reasons = x_content_guard.find_unsafe_reasons(text, strict=True)
        if reasons:
            reasons_all += [f"{key}:{r}" for r in reasons]
            llm_log.append(f"[!] {key}: content_guard blocked ({', '.join(reasons)})")
            continue
        if is_duplicate(text, state, [t for t, _ in kept]):
            llm_log.append(f"[!] {key}: 直近の投稿/候補と重複するため除外")
            continue
        kept.append((text, key))
    if not kept:
        if reasons_all:
            log_blocked(reasons_all, "", model)
            return None, "content_guard", ""
        return None, "no_valid_text", ""
    chosen_text, chosen_key = kept[0]
    return chosen_text, "", image_queries.get(chosen_key, "")


# ---------------------------------------------------------------------------
# Posting (reuse post-to-x.py)
# ---------------------------------------------------------------------------

def _load_post_module():
    path = SCRIPTS / "post-to-x.py"
    spec = importlib.util.spec_from_file_location("post_to_x", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def resolve_image(image_query: str, topic_fallback: str, dest_dir: Path) -> dict[str, Any]:
    """80%(既定、X_NORMAL_POST_IMAGE_PCTで調整可)の確率でAmazonの商品画像を探す。

    画像ソースはAmazon.co.jpの検索結果(2026-12-07、ユーザー指示で採用。既存の
    「Amazon商品ページの画像は使わない」というブログ方針を上書きする判断で、
    ユーザーがリスクを承知の上で選択した)。LLMが出した具体的な検索語(image_query)
    で見つからなければ、話題の汎用語(topic_fallback、TOPICSの image_fallback)で
    もう一度試す。

    戻り値: {"attempted": bool, "found": bool, "info": dict|None, "reason": str,
             "query_used": str, "queries_tried": list[str]}
    すべて外れた場合は found=False を返すだけで、呼び出し元はテキストのみの
    投稿にフォールバックする(ポストしない選択はしない——テキストは必ず投稿する)。
    """
    queries = [q for q in (image_query, topic_fallback) if q]
    # 重複(LLMが偶然fallbackと同じ語を出した場合)は1回に畳む
    seen: set[str] = set()
    queries = [q for q in queries if not (q in seen or seen.add(q))]
    if not queries:
        return {"attempted": False, "found": False, "info": None, "reason": "no_image_query",
                "query_used": "", "queries_tried": []}
    pct = get_limit("X_NORMAL_POST_IMAGE_PCT", 80)
    if random.randint(1, 100) > pct:
        return {"attempted": False, "found": False, "info": None, "reason": "dice_skip",
                "query_used": "", "queries_tried": []}

    dest_dir.mkdir(parents=True, exist_ok=True)
    tried: list[str] = []
    for q in queries:
        tried.append(q)
        try:
            info = x_image_search.search_amazon_image(q, dest_dir=str(dest_dir))
        except Exception as exc:
            return {"attempted": True, "found": False, "info": None, "reason": f"error:{exc}",
                    "query_used": "", "queries_tried": tried}
        if info:
            return {"attempted": True, "found": True, "info": info, "reason": "ok",
                    "query_used": q, "queries_tried": tried}
    return {"attempted": True, "found": False, "info": None, "reason": "no_match",
            "query_used": "", "queries_tried": tried}


def run(publish: bool, force: bool) -> dict[str, Any]:
    state = load_state()
    date = today_key()
    hour = now_jst().hour
    target = daily_target(state, date, persist=publish)
    used = posts_today(state, date)
    since_min = minutes_since(state.get("last_post_at") or "")

    if not force:
        if not in_active_window():
            return {"ok": True, "skipped": "inactive_hour", "hour": hour,
                    "active": [ACTIVE_FROM_HOUR, ACTIVE_TO_HOUR],
                    "target": target, "used": used}
        if used >= target:
            return {"ok": True, "skipped": "daily_target", "used": used, "target": target}
        if since_min is not None and since_min < MIN_GAP_MIN:
            return {"ok": True, "skipped": "min_gap",
                    "minutes_since_last_post": round(since_min, 1),
                    "min_gap_min": MIN_GAP_MIN,
                    "target": target, "used": used}

    topics = pick_topics(state, CANDIDATES_PER_RUN)
    llm_log: list[str] = []
    chosen: str | None = None
    skip_reason = ""
    image_query = ""
    model = ""
    retry_hint = ""
    for attempt in range(GENERATION_ATTEMPTS):
        generated, image_queries, part_log, _declined = x_llm.generate_normal_posts(
            build_ctx(state, topics, retry_hint=retry_hint)
        )
        llm_log += part_log
        model = model_from_log(llm_log)
        chosen, skip_reason, image_query = choose_candidate(
            generated, image_queries, state, llm_log, model
        )
        if chosen:
            break
        if skip_reason != "content_guard":
            break
        retry_hint = "前回の文に内部設計・運用の話が含まれていました。趣味の話題だけを書いてください。"
        llm_log.append(f"[!] content_guard のため再生成 ({attempt + 1}/{GENERATION_ATTEMPTS})")

    if not chosen:
        result = {
            "ok": skip_reason == "content_guard",
            "skipped": skip_reason or "llm_failed",
            "llm_log": llm_log,
            "model": model,
            "topics": [t["name"] for t in topics],
            "note": "投稿できる文が得られなかったため送信しませんでした",
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return result

    topic_name = topics[0]["name"]
    topic_fallback = topics[0].get("image_fallback", "")
    tmp_dir = Path(tempfile.mkdtemp(prefix="x-normal-img-"))
    image_result = resolve_image(image_query, topic_fallback, tmp_dir)
    log_image_attempt({
        "topic": topic_name, "image_query": image_query, "topic_fallback": topic_fallback,
        "attempted": image_result["attempted"], "found": image_result["found"],
        "reason": image_result["reason"], "query_used": image_result.get("query_used", ""),
        "queries_tried": image_result.get("queries_tried", []),
        "asin": (image_result.get("info") or {}).get("asin"),
        "source": "amazon",
    })

    result: dict[str, Any] = {
        "ok": True,
        "date": date,
        "daily_target": target,
        "posted_today_before": used,
        "model": model,
        "topic": topic_name,
        "topics": [t["name"] for t in topics],
        "post_text": chosen,
        "weighted_len": weighted_len(chosen),
        "image_query": image_query,
        "image_fallback": topic_fallback,
        "image_attempted": image_result["attempted"],
        "image_found": image_result["found"],
        "image_reason": image_result["reason"],
        "image_query_used": image_result.get("query_used", ""),
        "image_queries_tried": image_result.get("queries_tried", []),
        "image_info": image_result.get("info"),
        "llm_log": llm_log,
        "dry_run": not publish,
    }

    try:
        if not publish:
            result["posted"] = False
            result["note"] = "dry-run: --publish で実際に投稿します"
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return result

        pt = _load_post_module()
        from playwright.sync_api import sync_playwright

        image_path = (image_result.get("info") or {}).get("path") if image_result["found"] else None
        try:
            with sync_playwright() as p:
                ctx = pt.open_browser(p)
                try:
                    if image_path:
                        post_result = pt.post_text_with_image(ctx, chosen, image_path, True)
                    else:
                        post_result = pt.post_text(ctx, chosen, True)
                finally:
                    ctx.close()
        except Exception as exc:
            result.update({"ok": False, "posted": False, "error": str(exc)})
            record(state, {
                "at": now_iso(), "topic": topic_name, "text": chosen,
                "model": model, "status": "failed", "error": str(exc)[:300],
                "image_attached": bool(image_path),
            }, False)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return result

        posted = bool(post_result.get("posted"))
        result.update({
            "posted": posted,
            "image_attached": bool(image_path),
            "status_id": post_result.get("status_id"),
            "url": post_result.get("url"),
        })
        record(state, {
            "at": now_iso(), "topic": topic_name, "text": chosen,
            "model": model, "status": "posted" if posted else "failed",
            "image_attached": bool(image_path),
            "status_id": post_result.get("status_id"), "url": post_result.get("url"),
        }, posted)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return result
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def execute_once(publish: bool, force: bool, ignore_lock: bool) -> dict[str, Any]:
    """ミューテックスを1サイクル分だけ取得して run() を実行する。"""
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
    """1サイクル終了後、次に試すまでの待ち時間。"""
    if not publish:
        return 60  # ドライラン無限ループでLLMを叩き続けないための固定待ち
    skip = str(res.get("skipped") or "")
    if skip in ("inactive_hour", "daily_target"):
        return seconds_until_active_start()
    if skip in ("lock", "min_gap"):
        return random.randint(120, 600)
    if skip in ("llm_failed", "no_valid_text", "content_guard"):
        return random.randint(300, 900)
    if not res.get("posted"):
        return random.randint(300, 900)
    return next_interval_seconds(load_state(), today_key())


def run_loop(publish: bool, force: bool, ignore_lock: bool) -> int:
    print(f"[loop] 開始 publish={publish} target={get_limit('X_NORMAL_POSTS_PER_DAY_MIN', 15)}"
          f"〜{get_limit('X_MAX_NORMAL_POSTS_PER_DAY', 30)}件/日", flush=True)
    try:
        while True:
            res = execute_once(publish=publish, force=force, ignore_lock=ignore_lock)
            sec = loop_wait_seconds(res, publish)
            print(f"[loop] 次の実行まで {sec // 60}分{sec % 60}秒 待機します。", flush=True)
            time.sleep(sec)
    except KeyboardInterrupt:
        print("[loop] 中断しました。", flush=True)
        return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="1回だけ実行（既定）")
    mode.add_argument("--loop", action="store_true", help="常駐し、ランダム周期で15〜30件/日を投稿する")
    ap.add_argument("--publish", action="store_true", help="実際に投稿する（未指定はドライラン）")
    ap.add_argument("--ignore-lock", action="store_true", help="他ジョブのロックを無視（ドライラン専用）")
    ap.add_argument("--force", action="store_true", help="目標件数・投稿時間帯を無視（テスト用）")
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
