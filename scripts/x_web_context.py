# -*- coding: utf-8 -*-
"""X のコメント生成用に、外部Webから「具体名」の参考情報を取る補助モジュール。

x-high-reach-comment.py からだけ呼ぶ。APIキーは使わず、
DuckDuckGo Lite の HTML を urllib で取得して結果の見出しとスニペットだけを抜く。
取得失敗・ブロック時は空リストを返し、コメント生成は従来どおり続行する。

注意: ここで取得するのはあくまで「外部の一般情報」だけ。
表示数・返信率・運用ルールなどの内部情報は一切渡さない。
"""
from __future__ import annotations

import html as html_mod
import json
import re
import urllib.parse
import urllib.request
from typing import Any

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
DDG_LITE = "https://lite.duckduckgo.com/lite/?q="
WIKI_API = "https://ja.wikipedia.org/w/api.php"

# 「具体名を募る投稿」をざっくり判定する。疑問形だけだと修辞疑問も混ざるので、
# 依頼・候補を求める語も合わせて見る。
QUESTION_HINT = re.compile(
    r"教えて|おすすめ|オススメ|何ですか|どんな|どの|どれ|一冊|1冊|一本|1本|"
    r"作品|銘柄|名前|タイトル|ありますか|ないですか|知ってる|教えください|挙げて"
)


def needs_concrete_context(text: str) -> bool:
    """返信に具体名が必要そうな投稿かどうか。"""
    if not text:
        return False
    if "？" in text or "?" in text:
        return True
    return bool(QUESTION_HINT.search(text))


def _clean(value: str) -> str:
    value = re.sub(r"<[^>]+>", " ", value or "")
    value = html_mod.unescape(value)
    return re.sub(r"\s+", " ", value).strip()


def _fetch(url: str, timeout: float = 8.0) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "ignore")


def _search_duckduckgo(query: str, limit: int) -> list[dict[str, str]]:
    page = _fetch(DDG_LITE + urllib.parse.quote(query))
    titles = re.findall(r"class=['\"]result-link['\"][^>]*>(.*?)</a>", page, re.S)
    snippets = re.findall(r"class=['\"]result-snippet['\"][^>]*>(.*?)</td>", page, re.S)
    out: list[dict[str, str]] = []
    for i, title_html in enumerate(titles):
        title = _clean(title_html)
        snippet = _clean(snippets[i]) if i < len(snippets) else ""
        if not title or not snippet:
            continue
        out.append({"title": title, "snippet": snippet})
        if len(out) >= limit:
            break
    return out


def _search_wikipedia(query: str, limit: int) -> list[dict[str, str]]:
    url = (WIKI_API + "?action=query&list=search&format=json&srlimit="
           + str(limit) + "&srsearch=" + urllib.parse.quote(query))
    data: dict[str, Any] = json.loads(_fetch(url))
    out: list[dict[str, str]] = []
    for row in (data.get("query") or {}).get("search") or []:
        out.append({"title": _clean(row.get("title", "")), "snippet": _clean(row.get("snippet", ""))})
    return out


def _looks_like_echo(text: str, post_text: str) -> bool:
    """元投稿の文をなぞった検索結果（Xの転載など）は参考情報から除外する。"""
    def norm(s: str) -> str:
        return re.sub(r"[\s\W_]+", "", (s or "").lower())

    a, b = norm(text), norm(post_text)
    if not a or not b:
        return False
    if "on x" in a.lower() or "x.com" in a:
        return True
    # 元投稿の先頭12文字以上がそのまま入っていれば「同じ質問を引用しただけ」
    head = b[:12]
    return len(head) >= 8 and head in a


def search_context(post_text: str, topic: str = "", limit: int = 3) -> list[dict[str, str]]:
    """投稿内容をもとにWeb検索し、返信の手がかりになりそうな情報を返す。

    失敗してもジョブ全体を止めない（空リストを返す）。
    """
    query = re.sub(r"\s+", " ", (post_text or "").strip())[:140]
    if topic and topic not in query:
        query = (query + " " + topic).strip()[:160]
    if not query:
        return []

    results: list[dict[str, str]] = []
    for searcher in (_search_duckduckgo, _search_wikipedia):
        try:
            results = searcher(query, limit + 2)
        except Exception:
            results = []
        if results:
            break

    kept: list[dict[str, str]] = []
    for row in results:
        title, snippet = row.get("title", ""), row.get("snippet", "")
        if not title or not snippet:
            continue
        if _looks_like_echo(title, post_text) or _looks_like_echo(snippet, post_text):
            continue
        kept.append({"title": title[:120], "snippet": snippet[:400]})
        if len(kept) >= limit:
            break
    return kept
