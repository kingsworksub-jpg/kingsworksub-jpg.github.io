# -*- coding: utf-8 -*-
"""検索した中で表示数・返信率が高い他人のポストに、一言だけコメントする常駐ジョブ。

2026-11-30 ユーザー依頼:
- ブログ拡散用の新規投稿（x_auto_improve.py / post-to-x.py --text-file）とは別に、
  他人の高インプレッション・高返信率ポストへ短いコメントだけを送る。
- 候補は検索キーワード方式（x-auto-like.py と同じテーマ語）。
- 「高インプレッション・高返信率」はスキャンした候補の中での上位N件ランキングで決める。
- 1日の上限は専用の X_MAX_HIGH_REACH_COMMENTS_PER_DAY（既存の返信枠とは別枠）。
- 常駐ループで動かす（実行間隔はPython側でランダム化）。

安全策:
- 1サイクル最大1件投稿。LLMは無料枠の opencode モデルチェーンのみ（Claude 不使用）。
- 表示数・返信率はLLMプロンプトに渡さない（内部施策の漏えい防止）。
- x_content_guard(strict=False) と引用禁止チェックを通過した文だけ投稿する。
- 状態ファイルで二重コメントを防ぎ、既存返信ジョブとも handled_ids を共有する。
- 他Xジョブと同じ名前付きミューテックスを1サイクルごとに取得する。
- --publish を付けない限り投稿しない（ドライランでは状態も書き換えない）。

使い方:
  python scripts/x-high-reach-comment.py --once                     # 1サイクルだけドライラン
  python scripts/x-high-reach-comment.py --once --publish            # 1サイクルだけ実際にコメント
  python scripts/x-high-reach-comment.py --loop --publish            # 常駐実行（Ctrl+Cで終了）
  python scripts/x-high-reach-comment.py --loop --publish --log-file <path>
"""
from __future__ import annotations

import argparse
import ctypes
import datetime
import importlib.util
import json
import math
import os
import random
import re
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any

BASE = Path(__file__).resolve().parent.parent
SCRIPTS = Path(__file__).resolve().parent
PROFILE = BASE / "data" / "x_user_data"
STATE_PATH = BASE / "data" / "x-high-reach-comment-state.json"
REPLIES_STATE_PATH = BASE / "data" / "x-replies-state.json"

sys.path.insert(0, str(SCRIPTS))
import x_content_guard  # noqa: E402
import x_llm  # noqa: E402
import x_web_context  # noqa: E402
from x_automation_config import get_limit  # noqa: E402

MUTEX_NAME = "Local\\kingsworksub-blog-x-jobs"
MUTEX_WAIT_MS = int(float(os.environ.get("X_MUTEX_WAIT_SEC", "10")) * 1000)
INIT_SCRIPT = "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"

JST = datetime.timezone(datetime.timedelta(hours=9))

# x-auto-like.py の THEMES と同じ検索語。更新するときは両方を見直すこと。
SEARCH_QUERIES = [
    "ウイスキー", "ハイボール", "カクテル", "酒器", "炭酸水", "クラフトコーラ",
    "DTM", "DAW", "音楽制作", "ミキシング",
    "ジャズ", "名盤",
    "映画", "映画レビュー",
    "読書", "文学",
    "ファッション",
    "インテリア",
    "自宅サーバー", "自作PC", "周辺機器",
    "プログラミング", "機材レビュー", "ヘッドホン", "オーディオ",
]

SPAM_MARKERS = [
    "仮想通貨", "エアドロ", "必ず儲かる", "絶対儲かる", "副業", "出会い", "LINE@", "LINE登録",
    "相互フォロー", "フォロバ100", "レベニューシェア", "無料プレゼント",
]
PROMO_PATTERN = re.compile(
    r"キャンペーン|プレゼント|詳細はプロフ|プロフから|DMしてください|フォロバ|相互フォロー|登録はこちら|抽選で|当たる",
    re.I,
)
# コメント対象として不適切/炎上しやすい話題（品質・安全ガード）
SENSITIVE_PATTERN = re.compile(
    r"選挙|政党|首相|議員|戦争|虐殺|ヘイト|差別|事件|逮捕|自殺|訃報|炎上|暴落|詐欺|陰謀",
    re.I,
)
ENGAGEMENT_BAIT_PATTERN = re.compile(
    r"(いいね|RT|リポスト|拡散)\s*(した人|してくれた人|お願いします|お願いします)|"
    r"リプで教えて.*(必ず|全員)|フォローしてくれたら|"
    r"当選者|締め切りは|応募方法",
    re.I,
)

# 検索語ごとの「話題語彙」。コメントが明らかに別話題へ逸れたときだけ弾く。
# 同義語まで網羅はしないので、意味的な良し悪しはプロンプト側に任せる。
TOPIC_VOCAB: dict[str, tuple[str, ...]] = {
    "drink": ("ウイスキー", "ハイボール", "カクテル", "お酒", "酒", "飲", "グラス", "香り", "味",
              "ボトル", "銘柄", "炭酸水", "コーラ", "ストレート", "BAR", "バー", "未成年"),
    "music": ("音楽", "曲", "DTM", "DAW", "プラグイン", "ミックス", "ミキシング", "楽器", "ジャズ",
              "名盤", "アルバム", "レコード", "歌", "ボーカル", "音源", "作曲", "制作", "音色"),
    "film": ("映画", "作品", "監督", "俳優", "シーン", "名作", "ホラー", "鑑賞", "字幕", "上映"),
    # 「名作」「作品」「ホラー」は映画にも小説にも使う語なので book 側にも入れる。
    # 語彙が片方にしか無いと、正しいコメントまで話題逸れで破棄されてしまう。
    "book": ("本", "小説", "文学", "読書", "作家", "読む", "読んだ", "読後", "読了",
             "書籍", "文庫", "物語", "全集", "名作", "作品", "ホラー", "一冊", "1冊", "余韻"),
    "fashion": ("服", "ファッション", "コーデ", "洋服", "スタイル", "アイテム", "着る", "鞄"),
    "interior": ("部屋", "インテリア", "家具", "窓", "リビング", "照明", "カーテン", "収納", "レイアウト"),
    "tech": ("PC", "サーバー", "プログラム", "コード", "機材", "ヘッドホン", "オーディオ",
             "周辺機器", "NAS", "GPU", "OS", "ネットワーク", "ガジェット", "自作", "HDD",
             "レビュー", "製品", "買い物", "購入", "価格", "性能", "デバイス", "設定",
             "アンプ", "スピーカー", "イヤホン", "音質", "実測", "周波数", "DAC", "ケーブル",
             "エージング", "定位", "再生", "ノイズ", "音量", "低音", "高音", "聴感", "音"),
}
QUERY_TOPIC = {
    "ウイスキー": "drink", "ハイボール": "drink", "カクテル": "drink", "酒器": "drink",
    "炭酸水": "drink", "クラフトコーラ": "drink",
    "DTM": "music", "DAW": "music", "音楽制作": "music", "ミキシング": "music",
    "ジャズ": "music", "名盤": "music",
    "映画": "film", "映画レビュー": "film",
    "読書": "book", "文学": "book",
    "ファッション": "fashion",
    "インテリア": "interior",
    "自宅サーバー": "tech", "自作PC": "tech", "周辺機器": "tech",
    "プログラミング": "tech", "機材レビュー": "tech", "ヘッドホン": "tech", "オーディオ": "tech",
}


def env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, str(default)))
    except ValueError:
        return default


# ランキング用の最低ライン。上位N件方式だが、あまりにも小さい投稿は候補にしない。
MIN_VIEWS = env_int("X_HRC_MIN_VIEWS", 150)
MIN_REPLIES = env_int("X_HRC_MIN_REPLIES", 2)
# 返信率のフロアは「極端に反応のない投稿」を除くだけの緩い値。
# 実測では人気投稿でも 0.01〜0.3% 程度なので、0.3% は厳しすぎる。
# 実際の「高返信率」判定はあくまで候補内の上位N件ランキングで行う。
MIN_REPLY_RATE_PCT = float(os.environ.get("X_HRC_MIN_REPLY_RATE_PCT", "0.01"))
QUERIES_PER_CYCLE = env_int("X_HRC_QUERIES_PER_CYCLE", 2)
MAX_SCROLLS = env_int("X_HRC_MAX_SCROLLS", 3)
TOP_N = env_int("X_HRC_TOP_N", 3)
MAX_COMMENT_LEN = env_int("X_HRC_MAX_COMMENT_LEN", 140)
POST_PER_CYCLE = 1

# 収集用JS。x_consultant.py:collect_x_snapshot() と同じく、
# 表示数は /analytics リンク、返信数は data-testid="reply" の aria-label から読む。
COLLECT_JS = """
() => Array.from(document.querySelectorAll('article[data-testid="tweet"]')).map(a => {
  const timeEl = a.querySelector('time');
  const link = timeEl ? timeEl.closest('a') : null;
  const href = link ? link.getAttribute('href') : null;
  const get = (id) => {
    const el = a.querySelector(`[data-testid="${id}"]`);
    return el ? (el.getAttribute('aria-label') || el.innerText || '').trim() : null;
  };
  const viewEl = a.querySelector('a[href*="/analytics"]');
  const nameLink = a.querySelector('div[data-testid="User-Name"] a[href^="/"]');
  const textEl = a.querySelector('div[data-testid="tweetText"]');
  return {
    href: href,
    time: timeEl ? timeEl.getAttribute('datetime') : null,
    text: textEl ? textEl.innerText : '',
    reply: get('reply'),
    like: get('like'),
    views: viewEl ? (viewEl.getAttribute('aria-label') || viewEl.innerText || '').trim() : null,
    handle: nameLink ? (nameLink.getAttribute('href') || '').trim().split('/').filter(Boolean)[0] : null,
    header: (a.innerText || '').split('\\n').slice(0, 4),
  };
})
"""


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

def today_key() -> str:
    return datetime.datetime.now(JST).date().isoformat()


def load_state() -> dict[str, Any]:
    try:
        data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    data.setdefault("commented_ids", {})
    data.setdefault("seen_ids", {})
    data.setdefault("daily_counts", {})
    return data


def save_state(state: dict[str, Any]) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def comments_today(state: dict[str, Any]) -> int:
    try:
        return int((state.get("daily_counts") or {}).get(today_key(), 0))
    except (TypeError, ValueError):
        return 0


def load_shared_handled() -> set[str]:
    """既存返信ジョブが処理したID（通知ベース返信/フォロー中リプライ）。"""
    try:
        data = json.loads(REPLIES_STATE_PATH.read_text(encoding="utf-8"))
        return set((data or {}).get("handled_ids") or [])
    except (OSError, json.JSONDecodeError, AttributeError):
        return set()


def add_shared_handled(tweet_id: str) -> None:
    """同じポストへ既存返信ジョブが二重に返信しないよう既読だけ共有する。

    日次の返信カウンタは共有しない（このジョブの上限は専用枠で管理する）。
    """
    try:
        data = {}
        if REPLIES_STATE_PATH.exists():
            data = json.loads(REPLIES_STATE_PATH.read_text(encoding="utf-8")) or {}
        ids = data.setdefault("handled_ids", [])
        if tweet_id not in ids:
            ids.append(tweet_id)
            REPLIES_STATE_PATH.write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
    except (OSError, json.JSONDecodeError, AttributeError):
        pass


def already_handled(state: dict[str, Any], tweet_id: str, shared: set[str]) -> bool:
    return (
        tweet_id in (state.get("commented_ids") or {})
        or tweet_id in (state.get("seen_ids") or {})
        or tweet_id in shared
    )


def mark_seen(state: dict[str, Any], tweet_ids: list[str]) -> None:
    seen = state.setdefault("seen_ids", {})
    now = datetime.datetime.now(JST).isoformat(timespec="seconds")
    for tid in tweet_ids:
        seen[tid] = now
    if len(seen) > 800:
        newest = sorted(seen.items(), key=lambda kv: kv[1])[-500:]
        state["seen_ids"] = dict(newest)
    save_state(state)


def record_comment(state: dict[str, Any], item: dict[str, Any], text: str, result: dict[str, Any]) -> None:
    state.setdefault("commented_ids", {})[item["id"]] = {
        "at": datetime.datetime.now(JST).isoformat(timespec="seconds"),
        "handle": item["handle"],
        "text": text,
        "score": round(item.get("score", 0), 4),
        "views": item["views"],
        "replies": item["replies"],
        "reply_rate_pct": round(item["reply_rate_pct"], 3),
        "query": item["query"],
        # url/status_id は「こちらが投稿した返信」のもの。従来は返信先のIDが
        # 入っていたので、target_url と明確に分けて記録する。
        "url": result.get("reply_url") or result.get("url") or f"https://x.com/i/status/{item['id']}",
        "status_id": result.get("reply_status_id") or result.get("status_id"),
        "target_url": f"https://x.com/i/status/{item['id']}",
    }
    day = today_key()
    counts = state.setdefault("daily_counts", {})
    counts[day] = int(counts.get(day, 0)) + 1
    state["last_cycle_at"] = datetime.datetime.now(JST).isoformat(timespec="seconds")
    save_state(state)
    add_shared_handled(item["id"])


# ---------------------------------------------------------------------------
# Mutex / browser / posting
# ---------------------------------------------------------------------------

def acquire_mutex():
    if os.name != "nt":
        return True
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if not handle:
        return None
    result = kernel32.WaitForSingleObject(handle, MUTEX_WAIT_MS)
    if result in (0x0, 0x80):
        return handle
    kernel32.CloseHandle(handle)
    return None


def release_mutex(handle) -> None:
    if os.name != "nt" or not handle:
        return
    ctypes.windll.kernel32.ReleaseMutex(handle)
    ctypes.windll.kernel32.CloseHandle(handle)


def open_browser(p):
    PROFILE.mkdir(parents=True, exist_ok=True)
    ctx = p.chromium.launch_persistent_context(
        user_data_dir=str(PROFILE),
        headless=False,
        args=["--disable-blink-features=AutomationControlled"],
    )
    ctx.add_init_script(INIT_SCRIPT)
    return ctx


def get_own_handle(page) -> str:
    page.goto("https://x.com/home", wait_until="domcontentloaded", timeout=20000)
    link = page.wait_for_selector('[data-testid="AppTabBar_Profile_Link"]', timeout=10000)
    return (link.get_attribute("href") or "").strip("/").lower()


_POST_MODULE = None


def load_post_module():
    global _POST_MODULE
    if _POST_MODULE is None:
        path = SCRIPTS / "post-to-x.py"
        spec = importlib.util.spec_from_file_location("post_to_x", path)
        mod = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(mod)
        _POST_MODULE = mod
    return _POST_MODULE


# ---------------------------------------------------------------------------
# Discovery / ranking / guards
# ---------------------------------------------------------------------------

def parse_metric(label: str | None) -> int | None:
    if not label:
        return None
    m = re.search(r"([0-9,]+)", label)
    if not m:
        return None
    try:
        return int(m.group(1).replace(",", ""))
    except ValueError:
        return None


def is_spammy(text: str) -> bool:
    return any(marker in text for marker in SPAM_MARKERS)


def parse_candidate(raw: dict[str, Any], query: str, own_handle: str,
                    state: dict[str, Any], shared: set[str]) -> dict[str, Any] | None:
    href = raw.get("href") or ""
    if "/status/" not in href:
        return None
    tweet_id = href.rsplit("/status/", 1)[1].split("?")[0].split("/")[0]
    if not tweet_id.isdigit():
        return None

    handle = (raw.get("handle") or "").lower()
    if not handle or handle == own_handle:
        return None
    if already_handled(state, tweet_id, shared):
        return None

    text = (raw.get("text") or "").strip()
    if len(text) < 30:
        return None
    # URL/メンション/ハッシュタグだらけの投稿は会話価値が低い
    plain = re.sub(r"https?://\S+|[@#]\S+|\s+", "", text)
    if len(plain) < 15:
        return None
    if len(re.findall(r"#\S+", text)) >= 4:
        return None
    if re.fullmatch(r"(https?://\S+|\S*@\w[\w.]*)+", text):
        return None
    if any("広告" in h or "Promoted" in h for h in (raw.get("header") or [])):
        return None
    if is_spammy(text) or is_spammy(handle) or PROMO_PATTERN.search(text):
        return None
    if SENSITIVE_PATTERN.search(text) or ENGAGEMENT_BAIT_PATTERN.search(text):
        return None

    # 古すぎる投稿へのコメントは不自然なので避ける（取得できる場合のみ）
    raw_time = raw.get("time")
    if raw_time:
        try:
            dt = datetime.datetime.fromisoformat(str(raw_time).replace("Z", "+00:00"))
            age_hours = (datetime.datetime.now(datetime.timezone.utc) - dt).total_seconds() / 3600
            if age_hours > 48:
                return None
        except Exception:
            pass

    views = parse_metric(raw.get("views"))
    replies = parse_metric(raw.get("reply"))
    if not views or not replies:
        return None  # 表示数が見えない投稿は順位付けできないので対象外
    rate = replies / views * 100.0
    if views < MIN_VIEWS or replies < MIN_REPLIES or rate < MIN_REPLY_RATE_PCT:
        return None

    return {
        "id": tweet_id,
        "handle": handle,
        "text": text,
        "query": query,
        "views": views,
        "replies": replies,
        "reply_rate_pct": rate,
        "time": raw_time,
    }


def collect_candidates(ctx, queries: list[str], own_handle: str,
                       state: dict[str, Any], shared: set[str]) -> list[dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for query in queries:
        # f=top (人気順) を使う。f=live だと投稿直後ばかりで表示数・返信数が
        # 極端に小さく、「高インプレッション・高返信率」の候補がほぼ取れない。
        url = "https://x.com/search?q=" + urllib.parse.quote(query) + "&src=typed_query&f=top"
        page = ctx.new_page()
        try:
            print(f"  検索: {query}")
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            try:
                page.wait_for_selector('article[data-testid="tweet"]', timeout=10000)
            except Exception:
                print("    検索結果が見つかりませんでした。")
                continue
            page.wait_for_timeout(1200)
            for _ in range(MAX_SCROLLS):
                batch = page.evaluate(COLLECT_JS) or []
                for raw in batch:
                    try:
                        item = parse_candidate(raw, query, own_handle, state, shared)
                    except Exception as exc:
                        print(f"    1件の解析に失敗(無視): {exc}")
                        continue
                    if item and item["id"] not in found:
                        found[item["id"]] = item
                page.mouse.wheel(0, 1800)
                page.wait_for_timeout(1200)
        except Exception as exc:
            print(f"    検索サイクルでエラー(無視して続行): {exc}")
        finally:
            page.close()
    return list(found.values())


def rank_candidates(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """表示数と返信率を個別に正規化し、几何平均で上位N件を選ぶ。

    片方しか高い投稿（バズったけど返信0 / 返信だけ多い小さな投稿）を
    上位に上げないように相乘（sqrt）で評価する。
    """
    if not items:
        return []
    max_views = max(i["views"] for i in items)
    max_rate = max(i["reply_rate_pct"] for i in items)
    if max_views <= 0 or max_rate <= 0:
        return []
    for item in items:
        view_score = item["views"] / max_views
        rate_score = item["reply_rate_pct"] / max_rate
        item["score"] = math.sqrt(view_score * rate_score)
    ranked = sorted(items, key=lambda i: (-i["score"], -i["views"]))
    return ranked[:TOP_N]


def topic_matches(reply: str, query: str, tweet_text: str) -> bool:
    """コメントが検索語の話題から大きく逸れていないかを簡易チェックする。

    以前は「元投稿に話題語があるのにコメントに無ければ破棄」だったが、語彙は
    言い換えを拾えないため正しいコメントまで落ちていた。そこで、
    コメントが**別の話題グループの語彙を明確に含む場合だけ**破棄する。
    例: 文学ポストへの「スモーキーな香り／グラス／銘柄」は drink 語彙なので破棄。
    話題語が無いだけの一般的なコメントは通す（意味的な妥当性はプロンプトに任せる）。
    """
    group = QUERY_TOPIC.get(query)
    if not group:
        return True
    vocab = TOPIC_VOCAB[group]
    if any(word in reply for word in vocab):
        return True
    if not any(word in tweet_text for word in vocab):
        return True
    for other, other_vocab in TOPIC_VOCAB.items():
        if other == group:
            continue
        if any(word in reply for word in other_vocab):
            return False
    return True


def quotes_source(reply: str, tweet_text: str, min_len: int = 6) -> bool:
    """返信文が元投稿の表現をなぞっていないか（引用禁止の絶対ルール）。"""
    def norm(s: str) -> str:
        return re.sub(r"[\s\W_]+", "", (s or "").lower())

    a, b = norm(reply), norm(tweet_text)
    if not a or not b:
        return False
    if len(a) < min_len or len(b) < min_len:
        return bool(a and a in b)
    prev = [0] * (len(b) + 1)
    best = 0
    for ca in a:
        cur = [0] * (len(b) + 1)
        for j, cb in enumerate(b, 1):
            if ca == cb:
                cur[j] = prev[j - 1] + 1
                if cur[j] > best:
                    best = cur[j]
                    if best >= min_len:
                        return True
        prev = cur
    return False


# ---------------------------------------------------------------------------
# Cycle
# ---------------------------------------------------------------------------

def run_cycle(ctx, own_handle: str, state: dict[str, Any], publish: bool) -> None:
    shared = load_shared_handled()
    queries = random.sample(SEARCH_QUERIES, min(QUERIES_PER_CYCLE, len(SEARCH_QUERIES)))
    print(f"検索語: {' / '.join(queries)}")
    found = collect_candidates(ctx, queries, own_handle, state, shared)
    print(f"  高表示・高返信の候補: {len(found)}件")
    if not found:
        return

    top = rank_candidates(found)
    if not top:
        return
    for item in top:
        print(f"  候補 @{item['handle']} views={item['views']} replies={item['replies']} "
              f"rate={item['reply_rate_pct']:.2f}% score={item['score']:.3f}")

    # 具体名を募る質問には、外部Webから手がかりを取ってLLMに渡す。
    # 内部指標は一切渡さない（x_web_context は一般情報だけを扱う）。
    for item in top:
        item["context"] = []
        if x_web_context.needs_concrete_context(item["text"]):
            try:
                item["context"] = x_web_context.search_context(item["text"], item["query"])
            except Exception as exc:
                print(f"  Web検索に失敗(無しで続行): {exc}")
            if item["context"]:
                print(f"  Web参考情報を {len(item['context'])}件 取得: @{item['handle']}")

    items = [{"id": i["id"], "author": i["handle"], "text": i["text"],
              "topic": i["query"], "context": i.get("context") or []} for i in top]
    comments, log, _declined = x_llm.generate_high_reach_comments(items)
    for line in log:
        print("  " + line)
    if not comments:
        print("  コメントが生成されませんでした。")
        if publish:
            mark_seen(state, [i["id"] for i in found])
        return

    post_mod = load_post_module()
    posted_ids: set[str] = set()
    for item in top:
        text = (comments.get(item["id"]) or "").strip()
        if not text:
            continue
        weighted = post_mod.x_weighted_len(text)
        if weighted > MAX_COMMENT_LEN:
            print(f"  文字数オーバー({weighted})のため破棄: {text[:40]}")
            continue
        reasons = x_content_guard.find_unsafe_reasons(text, strict=False)
        if reasons:
            print(f"  内部設計ガード({','.join(reasons)})のため破棄: {text[:40]}")
            continue
        if quotes_source(text, item["text"]):
            print(f"  引用ルールのため破棄: {text[:40]}")
            continue
        if not topic_matches(text, item["query"], item["text"]):
            print(f"  話題逸れのため破棄(検索語={item['query']}): {text[:40]}")
            continue

        if not publish:
            print(f"  ドライラン: @{item['handle']} へのコメント案 → {text}")
            continue

        result = post_mod.reply_to_tweet(ctx, item["id"], text, True)
        if result.get("posted"):
            posted_ids.add(item["id"])
            record_comment(state, item, text, result)
            print(f"  コメント投稿しました: @{item['handle']} → 返信 "
                  f"{result.get('reply_url') or result.get('url')} "
                  f"/ 元ポスト https://x.com/i/status/{item['id']} "
                  f"(本日 {comments_today(state)}件)")
            break
        print("  投稿に失敗しました。次候補を試します。")

    if publish:
        mark_seen(state, [i["id"] for i in found if i["id"] not in posted_ids])


def wait_seconds() -> int:
    """1日20件を消化できるペース（実質 1日約21〜22サイクル、ロックスキップ込みで約20件）。

    日中 35〜65分（平均50分）× 16時間 ≒ 19.2サイクル、
    深夜 100〜170分（平均135分）× 8時間 ≒ 3.6サイクル。
    8%の確率で1.4〜1.9倍に延長しても合計 ≒ 22サイクル/day になり、
    他ジョブとのmutex競合を差し引いても上限20件に届く。
    """
    now = datetime.datetime.now(JST)
    if 7 <= now.hour < 23:
        wait = random.randint(35 * 60, 65 * 60)
    else:
        wait = random.randint(100 * 60, 170 * 60)
    if random.random() < 0.08:
        wait = int(wait * random.uniform(1.4, 1.9))
    return wait


def seconds_until_tomorrow() -> int:
    now = datetime.datetime.now(JST)
    tomorrow = (now + datetime.timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return int((tomorrow - now).total_seconds()) + random.randint(60, 600)


def main() -> int:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="1サイクルだけ実行して終了(デフォルト)")
    mode.add_argument("--loop", action="store_true", help="ランダム間隔で常駐実行する")
    parser.add_argument("--publish", action="store_true", help="実際にコメントする(未指定はドライラン)")
    parser.add_argument("--ignore-lock", action="store_true", help="他ジョブのロックを無視(ドライラン専用)")
    parser.add_argument("--log-file", help="標準出力/標準エラーをUTF-8で追記するファイル")
    args = parser.parse_args()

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

    from playwright.sync_api import sync_playwright

    while True:
        cap = get_limit("X_MAX_HIGH_REACH_COMMENTS_PER_DAY", 10)
        state = load_state()
        used = comments_today(state)
        if used >= cap:
            print(f"本日の専用上限({cap}件)に達しました(現在 {used}件)。")
            if not args.loop:
                return 0
            sleep = seconds_until_tomorrow()
            print(f"翌日まで {sleep // 60}分 待機します。")
            time.sleep(sleep)
            continue

        if args.ignore_lock:
            handle = True
        else:
            handle = acquire_mutex()
            if handle is None:
                print("他ジョブがロック中のため、このサイクルはスキップします。")

        if handle is not False and handle is not None:
            try:
                with sync_playwright() as p:
                    ctx = open_browser(p)
                    try:
                        home = ctx.new_page()
                        try:
                            own_handle = get_own_handle(home)
                        finally:
                            home.close()
                        run_cycle(ctx, own_handle, state, args.publish)
                    finally:
                        ctx.close()
            except Exception as exc:
                print(f"このサイクルでエラー(無視して続行): {exc}")
            finally:
                if not args.ignore_lock:
                    release_mutex(handle)

        if not args.loop:
            return 0
        sleep = wait_seconds()
        print(f"{sleep // 60}分{sleep % 60}秒 待機します。")
        time.sleep(sleep)


if __name__ == "__main__":
    raise SystemExit(main())
