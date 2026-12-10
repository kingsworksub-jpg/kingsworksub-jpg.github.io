# -*- coding: utf-8 -*-
"""重複している Amazon アフィリエイトリンクを整理し、note 商品カード化する。

対象は scripts/_note_amazon_plan_raw.json にある「同一 URL の重複を含む」24記事。
各記事の keep リスト（0 始まりのリンク番号）だけを残し、それ以外の Amazon
リンク段落を削除する。残したリンクのうち、note の埋め込み API が商品カードを
返せるものは <figure embedded-service="external-article"> に置き換える。

出力:
  scripts/note-drafts/amazon-fix/bodies/<key>.json   … 更新用の本文 HTML
  scripts/note-drafts/amazon-fix/drafts/<slug>.note.txt … 目視レビュー用
  scripts/note-drafts/amazon-fix/preview/<key>.html  … ブラウザ確認用
  scripts/note-drafts/amazon-fix/REPORT.md
  scripts/note-drafts/amazon-fix/SUMMARY.tsv

使い方:
  python scripts/note_amazon_fix.py --build
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone, timedelta

from bs4 import BeautifulSoup, NavigableString, Tag

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
OUT_DIR = os.path.join(SCRIPTS, "note-drafts", "amazon-fix")

# 0 始まりの Amazon リンク番号。重複 URL を除き、記事内に自然に散る位置を選んだ。
KEEPERS = {
    "n03e847c1a36d": [0, 4, 8],   # 断熱カーテン
    "n0edda4e5a742": [1, 5, 8],   # テルマエ・ロマエ
    "n588aacee6ada": [0, 5],      # ワイン保存
    "nb920f0cef632": [1, 4],      # チタン酒器
    "n11adb9dc9ef1": [4],         # Jarre Oxygène
    "n12b64385b528": [0, 1, 3],   # ジャズ・フュージョン
    "n53a0fd237d0a": [2, 3, 4],   # 折りたたみ傘
    "ndee7acba7533": [4],         # スカーフ
    "ne13c53a6690f": [2, 3, 4],   # Hammond B-3
    "n5d91e2846a00": [0, 1, 2],   # Randy Crawford
    "n667468ee2e46": [1, 3],      # TR-808 / Tubbutec
    "n7842c49e3a33": [3],         # Vertigo
    "n7e1efb971a38": [0, 3],      # OP-1
    "nc39b11e62ae9": [2],         # MPK Mini MK4
    "nd679877b72af": [1, 2, 3],   # ヘッドホン分解修理
    "nda76ef11b9e4": [0, 1, 2],   # 音楽理論3か月
    "ne29786c689a5": [1, 3],      # Halloween
    "nf4bf43604f12": [3],         # ネクタイ
    "n4b561c4f324a": [2],         # B&W 685
    "n9c0a04c2e3fd": [2],         # カセットテープ
    "ncc219902fe94": [2],         # Charlie Brown Christmas
    "n09c4734ae7b5": [1],         # Cubase 15 ガイド本
    "naaa7cb8f4d44": [1],         # Giant Steps / メトロノーム
    "ndf382a00e613": [1],         # Cubase Pro 15
}

# note-index.json に slug が無い記事の補完。
EXTRA_SLUGS = {"n667468ee2e46": "tubbutec-tr-8oh8-upgrade"}


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def slug_map() -> dict[str, str]:
    idx = load_json(os.path.join(SCRIPTS, "note-index.json"))
    out = {n["key"]: n["slug"] for n in idx.get("notes", [])}
    for k, v in idx.items():
        if k in ("generated_at", "notes"):
            continue
        if isinstance(v, dict) and "key" in v:
            out[v["key"]] = k
    out.update(EXTRA_SLUGS)
    return out


def is_amazon(a: Tag) -> bool:
    href = a.get("href") or ""
    return "amazon.co.jp" in href


def amazon_anchors(soup: BeautifulSoup) -> list[Tag]:
    """本文中の Amazon リンク。既存の埋め込みカード内は除外する。"""
    out = []
    for a in soup.find_all("a", href=True):
        if not is_amazon(a):
            continue
        if a.find_parent("figure") is not None:
            continue
        out.append(a)
    return out


def standalone_paragraph(a: Tag) -> Tag | None:
    """リンクだけが入っている <p> なら返す。前後に文章がある場合は None。"""
    par = a.find_parent("p")
    if par is None:
        return None
    if par.get_text(" ", strip=True) == a.get_text(" ", strip=True):
        return par
    return None


def normalize_url(url: str) -> str:
    m = re.search(r"/dp/([A-Z0-9]{10})", url)
    if m:
        return "asin:" + m.group(1)
    if "/s?" in url or "/s/" in url:
        return "search:" + url
    return "url:" + url


def card_figure(soup: BeautifulSoup, url: str, data: dict) -> Tag:
    fig = soup.new_tag("figure")
    uid = str(uuid.uuid4())
    fig.attrs = {
        "name": uid,
        "id": uid,
        "data-src": url,
        "data-identifier": "null",
        "embedded-service": "external-article",
        "embedded-content-key": data["key"],
    }
    inner = BeautifulSoup(data["html_for_embed"], "html.parser")
    for child in list(inner.children):
        fig.append(child)
    return fig


def build_article(key: str, plan: dict, cards: dict) -> dict:
    body_file = os.path.join(SCRIPTS, "_note_bodies", f"{key}.json")
    src = load_json(body_file)
    soup = BeautifulSoup(src["body"], "html.parser")
    anchors = amazon_anchors(soup)

    keep_idx = set(KEEPERS[key])
    keeper_norms = {
        normalize_url(plan["links"][i]["url"])
        for i in keep_idx
        if i < len(plan["links"])
    }
    seen: set[str] = set()
    kept: list[dict] = []
    removed: list[dict] = []

    for i, a in enumerate(anchors):
        url = a["href"]
        norm = normalize_url(url)
        link_meta = plan["links"][i] if i < len(plan["links"]) else {}
        duplicate_of = norm in seen or norm in keeper_norms
        if i not in keep_idx or (norm in seen):
            par = standalone_paragraph(a)
            removed.append({
                "index": i,
                "url": url,
                "label": a.get_text(" ", strip=True),
                "heading": link_meta.get("heading", ""),
                "pos": link_meta.get("pos", 0),
                "reason": "duplicate" if duplicate_of else "not_selected",
            })
            if par is not None:
                par.decompose()
            else:
                a.decompose()
            continue

        seen.add(norm)
        par = standalone_paragraph(a)
        card = (
            par is not None
            and ("/dp/" in url or "/gp/product/" in url)
            and cards.get(url, {}).get("status") == 200
        )
        kept.append({
            "index": i,
            "url": url,
            "label": a.get_text(" ", strip=True),
            "heading": link_meta.get("heading", ""),
            "pos": link_meta.get("pos", 0),
            "mode": "card" if card else "text",
        })
        if card:
            par.replace_with(card_figure(soup, url, cards[url]["data"]))

    body = str(soup)
    text_len = len(BeautifulSoup(body, "html.parser").get_text())
    return {
        "key": key,
        "slug": "",
        "title": src["name"],
        "tags": src.get("tags", ""),
        "note_url": src.get("note_url", ""),
        "before_count": len(anchors),
        "after_count": len(kept),
        "card_count": sum(1 for x in kept if x["mode"] == "card"),
        "text_count": sum(1 for x in kept if x["mode"] == "text"),
        "kept": kept,
        "removed": removed,
        "body": body,
        "body_text_length": text_len,
    }


def inline_text(node) -> str:
    out = []
    for child in node.children:
        if isinstance(child, NavigableString):
            out.append(str(child))
        elif isinstance(child, Tag):
            if child.name == "a":
                href = child.get("href", "")
                txt = child.get_text(" ", strip=True)
                if not txt or txt == href:
                    txt = "リンク"
                out.append(f"[{txt}]({href})")
            elif child.name == "strong":
                out.append(f"**{inline_text(child).strip()}**")
            elif child.name == "em":
                out.append(f"*{inline_text(child).strip()}*")
            elif child.name == "code":
                out.append(f"`{child.get_text()}`")
            elif child.name == "br":
                out.append("\n")
            else:
                out.append(inline_text(child))
    return "".join(out)


def figure_text(fig: Tag) -> str:
    src = fig.get("data-src", "")
    if fig.get("embedded-service"):
        if "amazon.co.jp" in src:
            return "{{AMAZON_CARD}} " + src
        return f"[埋め込みカード]({src})"
    img = fig.find("img")
    if img is not None:
        return f"[画像]({img.get('src', '')})"
    cap = fig.find("figcaption")
    if cap is not None:
        return f"[画像: {cap.get_text(' ', strip=True)}]"
    return ""


def body_to_note_text(body: str) -> str:
    soup = BeautifulSoup(body, "html.parser")
    blocks = []
    for el in soup.children:
        if not isinstance(el, Tag):
            continue
        name = el.name
        if name in ("h2", "h3", "h4"):
            level = {"h2": "##", "h3": "###", "h4": "####"}[name]
            blocks.append(level + " " + inline_text(el).strip())
        elif name == "p":
            txt = inline_text(el).strip()
            if txt:
                blocks.append(txt)
        elif name in ("ul", "ol"):
            lines = []
            for n, li in enumerate(el.find_all("li", recursive=False), 1):
                mark = "-" if name == "ul" else f"{n}."
                lines.append(f"{mark} {inline_text(li).strip()}")
            if lines:
                blocks.append("\n".join(lines))
        elif name == "figure":
            txt = figure_text(el)
            if txt:
                blocks.append(txt)
        elif name == "hr":
            blocks.append("---")
        elif name == "blockquote":
            txt = inline_text(el).strip()
            if txt:
                blocks.append("\n".join("> " + ln for ln in txt.splitlines() if ln))
        elif name == "pre":
            blocks.append("```\n" + el.get_text() + "\n```")
        else:
            txt = inline_text(el).strip()
            if txt:
                blocks.append(txt)
    return "\n\n".join(blocks)


PREVIEW_CSS = """
:root { color-scheme: light; }
body { margin:0; background:#f7f7f7; color:#222; font-family:-apple-system,BlinkMacSystemFont,"Hiragino Sans","Yu Gothic",sans-serif; }
main { max-width:760px; margin:0 auto; padding:32px 20px 80px; background:#fff; }
h1 { font-size:24px; line-height:1.5; margin:0 0 8px; }
.meta { color:#777; font-size:12px; margin-bottom:28px; }
.body { font-size:16px; line-height:1.9; }
h2 { font-size:21px; margin:40px 0 14px; border-bottom:2px solid #eee; padding-bottom:8px; }
h3 { font-size:18px; margin:30px 0 12px; }
figure { margin:24px 0; }
figure img, .external-article-widget-productImage { max-width:100%; }
.external-article-widget { display:grid; grid-template-columns:180px 1fr; gap:16px; border:1px solid #e3e3e3; border-radius:10px; padding:14px; align-items:center; background:#fff; }
.external-article-widget-image { order:2; }
.external-article-widget-productImage { display:block; width:180px; height:180px; background-size:contain; background-repeat:no-repeat; background-position:center; }
.external-article-widget a { color:#222; text-decoration:none; }
.external-article-widget-title { display:block; font-size:16px; margin-bottom:8px; }
.external-article-widget-url { color:#888; font-size:12px; }
.external-article-widget-price { margin:8px 0; font-weight:700; }
.external-article-widget-button .a-button__inner { display:inline-block; background:#222; color:#fff; padding:8px 14px; border-radius:6px; font-size:13px; }
.external-article-widget-description { display:none; }
blockquote { margin:20px 0; padding:10px 16px; border-left:4px solid #ddd; color:#555; background:#fafafa; }
pre { background:#f4f4f4; padding:12px; overflow:auto; }
ul,ol { padding-left:1.4em; }
"""


def write_preview(article: dict, path: str):
    title = html.escape(article["title"])
    doc = f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}（修正案）</title>
<style>{PREVIEW_CSS}</style></head>
<body><main>
<h1>{title}</h1>
<div class="meta">修正案 / {article['key']} / 変更前 {article['before_count']} → 変更後 {article['after_count']}（カード {article['card_count']}・テキスト {article['text_count']}）</div>
<div class="body">{article['body']}</div>
</main></body></html>"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc)


def write_note_txt(article: dict, path: str):
    text = body_to_note_text(article["body"])
    tags = article["tags"]
    tags_text = " ".join(tags) if isinstance(tags, list) else str(tags)
    content = (
        "# タイトル\n"
        f"{article['title']}\n\n"
        "# タグ（1行にまとめて貼り付け）\n"
        f"{tags_text}\n\n"
        "# 本文（ここから貼り付け）\n\n"
        f"{text}\n"
    )
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def fmt_pct(pos: float) -> str:
    return f"{pos * 100:.0f}%"


def write_report(articles: list[dict], path: str):
    now = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M JST")
    total_before = sum(a["before_count"] for a in articles)
    total_after = sum(a["after_count"] for a in articles)
    total_cards = sum(a["card_count"] for a in articles)
    total_text = sum(a["text_count"] for a in articles)
    lines = [
        "# Amazon リンク整理・商品カード化 修正案",
        "",
        f"生成: {now}",
        "",
        "## サマリー",
        "",
        f"- 対象: **{len(articles)}記事**（同一 Amazon URL の重複を含む公開記事）",
        f"- Amazon リンク: **{total_before} → {total_after}**（1記事あたり最大3）",
        f"- うち note 商品カード: **{total_cards}** / テキストリンク: **{total_text}**",
        "",
        "## 重要な制約",
        "",
        "- note が商品カード化できるのは、Amazon の商品ページ（`/dp/ASIN`）で、かつ note の Product Advertising API が商品情報を取得できるものだけです。",
        "- Amazon の検索結果ページ（`/s?k=...`）はカード化できません。今回はテキストリンクとして残しています。",
        "- 商品ページでも、販売終了・在庫切れ等で API が取得できない場合はテキストリンクになります（今回4件）。",
        "- すべてカードにしたい場合は、検索リンクを特定商品の ASIN に置き換える必要があります（内容の選定が必要）。",
        "",
        "## 一覧",
        "",
        "| # | 記事 | 変更前 | 変更後 | カード | テキスト |",
        "|---:|---|---:|---:|---:|---:|",
    ]
    for n, a in enumerate(articles, 1):
        title = a["title"].replace("|", "\\|")
        lines.append(
            f"| {n} | {title} | {a['before_count']} | {a['after_count']} | "
            f"{a['card_count']} | {a['text_count']} |"
        )

    lines += ["", "## 記事別の詳細", ""]
    for n, a in enumerate(articles, 1):
        lines += [
            f"### {n}. {a['title']}",
            "",
            f"- key: `{a['key']}` / slug: `{a['slug']}`",
            f"- 公開URL: {a['note_url']}",
            f"- 変更: **{a['before_count']} → {a['after_count']}**"
            f"（カード {a['card_count']}・テキスト {a['text_count']}）",
            "",
            "残すリンク:",
            "",
        ]
        for x in a["kept"]:
            where = x["heading"] or "（冒頭）"
            mode = "商品カード" if x["mode"] == "card" else "テキストリンク"
            lines.append(
                f"- [{x['index']}] {fmt_pct(x['pos'])} / {where} / **{mode}**"
            )
            lines.append(f"  - ラベル: {x['label']}")
            lines.append(f"  - URL: {x['url']}")
        dup = [r for r in a["removed"] if r["reason"] == "duplicate"]
        over = [r for r in a["removed"] if r["reason"] == "not_selected"]
        lines += [
            "",
            f"削除: **{len(a['removed'])}件**（重複 {len(dup)}・選定外 {len(over)}）",
            "",
        ]
        if dup:
            lines.append("- 重複として削除:")
            for r in dup:
                lines.append(f"  - [{r['index']}] {r['label']} — {r['url']}")
        if over:
            lines.append("- 今回の選定から外したリンク:")
            for r in over:
                lines.append(f"  - [{r['index']}] {r['label']} — {r['url']}")
        lines.append("")

    lines += [
        "## 出力ファイル",
        "",
        "- `bodies/<key>.json` … 更新用の本文 HTML（note の draft_save API にそのまま渡せる形式）",
        "- `drafts/<slug>.note.txt` … 目視レビュー用のテキスト",
        "- `preview/<key>.html` … ブラウザで見た目を確認する用",
        "",
    ]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def create_note_drafts(
    articles: list[dict],
    plan: dict,
    keys: set[str] | None,
    limit: int | None,
    force: bool,
):
    """修正済み本文を新しい note 下書きとして保存する（公開記事は触らない）。

    商品カードの埋め込みキーは保存先の note キーに紐づくため、下書きごとに
    embed API を呼び直し、その下書き用のキーで本文を組み立てる。
    """
    import importlib.machinery
    import importlib.util
    import time

    from playwright.sync_api import sync_playwright

    root = ROOT
    loader = importlib.machinery.SourceFileLoader(
        "p2n", os.path.join(root, "scripts", "post-to-note.py")
    )
    spec = importlib.util.spec_from_loader("p2n", loader)
    p2n = importlib.util.module_from_spec(spec)
    loader.exec_module(p2n)

    drafts_path = os.path.join(OUT_DIR, "DRAFTS.json")
    drafts = load_json(drafts_path) if os.path.exists(drafts_path) else {}

    targets = []
    for a in articles:
        if keys and a["key"] not in keys:
            continue
        existing = drafts.get(a["key"], {})
        if existing.get("draft_key") and not force:
            continue
        targets.append(a)
    if limit:
        targets = targets[:limit]

    if not targets:
        print("作成対象の下書きはありません。")
        return

    with sync_playwright() as p:
        ctx, page = p2n.open_editor(p, headless=True)
        try:
            for n, a in enumerate(targets, 1):
                print(f"\n[{n}/{len(targets)}] {a['slug']}", flush=True)
                existing = drafts.get(a["key"], {})
                if existing.get("draft_key") and force:
                    draft_key = existing["draft_key"]
                    page.goto(existing["editor_url"], wait_until="domcontentloaded", timeout=90000)
                    page.wait_for_timeout(7000)
                else:
                    page.goto(p2n.NEW_NOTE_URL, wait_until="domcontentloaded", timeout=90000)
                    page.wait_for_timeout(9000)
                    draft_key = page.url.rstrip("/").split("/")[-2]
                meta = page.evaluate(
                    """async (k) => {
                        const r = await fetch('https://note.com/api/v3/notes/' + k, {credentials:'include'});
                        return r.status === 200 ? await r.json() : null;
                    }""",
                    draft_key,
                )
                if not meta or not meta.get("data", {}).get("id"):
                    print("  [error] 下書きの ID を取得できませんでした")
                    continue
                note_id = meta["data"]["id"]

                # この下書き専用の埋め込みキーを取得する。
                fresh_cards = {}
                for i in KEEPERS[a["key"]]:
                    url = plan[a["key"]]["links"][i]["url"]
                    if "/dp/" not in url and "/gp/product/" not in url:
                        continue
                    res = page.evaluate(
                        """async ([url, key]) => {
                            const q = 'url=' + encodeURIComponent(url)
                              + '&service=external-article&embeddable_key=' + key
                              + '&embeddable_type=Note';
                            const r = await fetch('https://note.com/api/v2/embed_by_external_api?' + q,
                                                  {credentials:'include'});
                            return {status:r.status, j:await r.json()};
                        }""",
                        [url, draft_key],
                    )
                    fresh_cards[url] = {
                        "status": res["status"],
                        "data": (res["j"] or {}).get("data"),
                    }
                    if res["status"] != 200:
                        print(f"  [info] カード化不可: {url}")

                art = build_article(a["key"], plan[a["key"]], fresh_cards)
                title = "[修正案] " + art["title"]
                payload = {
                    "body": art["body"],
                    "body_length": art["body_text_length"],
                    "name": title,
                    "index": False,
                    "is_lead_form": False,
                }
                res = page.evaluate(
                    """async ([nid, payload]) => {
                        const r = await fetch(
                          'https://note.com/api/v1/text_notes/draft_save?id=' + nid + '&is_temp_saved=true',
                          {method:'POST',
                           headers:{'Content-Type':'application/json','X-Requested-With':'XMLHttpRequest'},
                           credentials:'include',
                           body:JSON.stringify(payload)});
                        return {status:r.status, text:(await r.text()).slice(0,300)};
                    }""",
                    [note_id, payload],
                )
                print("  save:", res["status"], res["text"][:120])
                if res["status"] not in (200, 201):
                    continue

                page.reload(wait_until="domcontentloaded", timeout=90000)
                page.wait_for_timeout(9000)
                stats = page.evaluate(
                    """() => {
                        const pm = document.querySelector('.ProseMirror');
                        if (!pm) return null;
                        const figs = [...pm.querySelectorAll('figure')];
                        const amzfigs = figs.filter(f => (f.getAttribute('data-src')||'').includes('amazon'));
                        const amzlinks = [...pm.querySelectorAll('a[href*="amazon.co.jp"]')]
                            .filter(a => !a.closest('figure'));
                        return {
                            title: document.querySelector('textarea[placeholder*="タイトル"]')?.value || '',
                            figures: figs.length,
                            amzfig: amzfigs.length,
                            amztext: amzlinks.length,
                            imgs: pm.querySelectorAll('figure img').length,
                            h2: pm.querySelectorAll('h2').length,
                            textlen: pm.innerText.length,
                            card_price: pm.querySelectorAll('.external-article-widget-price').length,
                            card_image: pm.querySelectorAll('.external-article-widget-productImage').length,
                        };
                    }"""
                )
                print("  verify:", json.dumps(stats, ensure_ascii=False))
                if stats:
                    if stats["amzfig"] != art["card_count"] or stats["amztext"] != art["text_count"]:
                        print(
                            f"  [warn] Amazon リンク数が想定と違います: "
                            f"card {stats['amzfig']}/{art['card_count']}, "
                            f"text {stats['amztext']}/{art['text_count']}"
                        )
                    priced_expected = sum(
                        1
                        for k in art["kept"]
                        if k["mode"] == "card"
                        and "regularprice"
                        in (
                            (fresh_cards.get(k["url"], {}).get("data") or {}).get(
                                "html_for_embed", ""
                            )
                        )
                    )
                    if stats.get("card_price", 0) < priced_expected:
                        print(
                            f"  [warn] 価格付きカードが想定より少ないです: "
                            f"{stats.get('card_price', 0)}/{priced_expected}"
                        )
                    if stats.get("card_image", 0) < art["card_count"]:
                        print(
                            f"  [warn] 商品カードの画像が不足しています: "
                            f"{stats.get('card_image', 0)}/{art['card_count']}"
                        )
                drafts[a["key"]] = {
                    "draft_key": draft_key,
                    "editor_url": f"https://editor.note.com/notes/{draft_key}/edit/",
                    "title": title,
                    "slug": a["slug"],
                    "stats": stats,
                    "created_at": datetime.now(timezone(timedelta(hours=9))).isoformat(),
                }
                with open(drafts_path, "w", encoding="utf-8") as f:
                    json.dump(drafts, f, ensure_ascii=False, indent=1)
                time.sleep(1.5)
        finally:
            try:
                ctx.close()
            except Exception:  # noqa: BLE001
                pass

    print(f"\n下書き一覧: {drafts_path}")


def _body_fingerprint(soup: BeautifulSoup) -> dict:
    """本文が取得時から変わっていないか判定するための軽量な指紋。"""
    amz_figs = [
        f
        for f in soup.find_all("figure")
        if f.get("embedded-service") == "external-article"
        and "amazon" in (f.get("data-src") or "")
    ]
    ext_figs = [
        f
        for f in soup.find_all("figure")
        if f.get("embedded-service") == "external-article"
        and "amazon" not in (f.get("data-src") or "")
    ]
    amz_links = [
        a
        for a in soup.find_all("a", href=True)
        if "amazon.co.jp" in a["href"] and a.find_parent("figure") is None
    ]
    return {
        "text": re.sub(r"\s+", "", soup.get_text()),
        "h2": len(soup.find_all("h2")),
        "h3": len(soup.find_all("h3")),
        "imgs": len([f for f in soup.find_all("figure") if f.find("img")]),
        "ext_figs": len(ext_figs),
        "amz_figs": len(amz_figs),
        "amz_links": len(amz_links),
    }


def _verify_public(url: str, art: dict, attempts: int = 8) -> dict:
    """公開ページを取得し、Amazon リンク数・カード画像・タイトルを検証する。"""
    import time
    import urllib.request

    last = {}
    for attempt in range(1, attempts + 1):
        try:
            req = urllib.request.Request(
                url + ("?v=" if "?" not in url else "&v=") + str(time.time()),
                headers={"User-Agent": "Mozilla/5.0"},
            )
            raw = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
        except Exception as e:  # noqa: BLE001
            last = {"error": str(e), "attempt": attempt}
            time.sleep(4)
            continue

        soup = BeautifulSoup(raw, "html.parser")
        amz_figs = [
            f
            for f in soup.find_all("figure")
            if f.get("embedded-service") == "external-article"
            and "amazon" in (f.get("data-src") or "")
        ]
        amz_links = [
            a
            for a in soup.find_all("a", href=True)
            if "amazon.co.jp" in a["href"] and a.find_parent("figure") is None
        ]
        card_images = sum(
            1 for f in amz_figs if f.select_one(".external-article-widget-productImage")
        )
        card_prices = sum(
            1 for f in amz_figs if f.select_one(".external-article-widget-price")
        )
        og = soup.find("meta", attrs={"property": "og:title"})
        og_title = (og.get("content") if og else "") or ""
        urls = [f.get("data-src", "") for f in amz_figs] + [
            a["href"] for a in amz_links
        ]
        last = {
            "attempt": attempt,
            "amz_figs": len(amz_figs),
            "amz_links": len(amz_links),
            "card_images": card_images,
            "card_prices": card_prices,
            "unique_urls": len({normalize_url(u) for u in urls}),
            "total_urls": len(urls),
            "title_ok": art["title"].strip() in og_title,
            "og_title": og_title,
        }
        if (
            last["amz_figs"] == art["card_count"]
            and last["amz_links"] == art["text_count"]
            and last["total_urls"] <= 3
            and last["unique_urls"] == last["total_urls"]
            and last["title_ok"]
        ):
            last["ok"] = True
            return last
        time.sleep(4)
    last["ok"] = False
    return last


def apply_live(
    articles: list[dict],
    plan: dict,
    keys: set[str] | None,
    limit: int | None,
    force: bool,
):
    """修正済み本文を公開記事へ反映し、公開ページを検証する。

    安全のため、取得済みの元本文（scripts/_note_bodies）と現在の公開本文が
    一致する記事だけを更新する。不一致の場合は --force を付けない限り中止する。
    商品カードの埋め込みキーは公開記事のキーで作り直す。
    """
    import importlib.machinery
    import importlib.util
    import time

    from playwright.sync_api import sync_playwright

    loader = importlib.machinery.SourceFileLoader(
        "p2n", os.path.join(ROOT, "scripts", "post-to-note.py")
    )
    spec = importlib.util.spec_from_loader("p2n", loader)
    p2n = importlib.util.module_from_spec(spec)
    loader.exec_module(p2n)

    applied_path = os.path.join(OUT_DIR, "APPLIED.json")
    applied = load_json(applied_path) if os.path.exists(applied_path) else {}
    backup_dir = os.path.join(OUT_DIR, "live-backup")
    outgoing_dir = os.path.join(OUT_DIR, "live-applied")
    os.makedirs(backup_dir, exist_ok=True)
    os.makedirs(outgoing_dir, exist_ok=True)

    targets = []
    for a in articles:
        if keys and a["key"] not in keys:
            continue
        if applied.get(a["key"], {}).get("status") == "published" and not force:
            continue
        targets.append(a)
    if limit:
        targets = targets[:limit]

    if not targets:
        print("反映対象の記事はありません。")
        return

    with sync_playwright() as p:
        ctx, page = p2n.open_editor(p, headless=True)
        try:
            for n, a in enumerate(targets, 1):
                key = a["key"]
                print(f"\n[{n}/{len(targets)}] {a['slug']} ({key})", flush=True)
                editor_url = f"https://editor.note.com/notes/{key}/edit/"
                page.goto(editor_url, wait_until="domcontentloaded", timeout=90000)
                page.wait_for_timeout(9000)

                meta = page.evaluate(
                    """async (k) => {
                        const r = await fetch('https://note.com/api/v3/notes/' + k,
                                              {credentials:'include'});
                        return r.status === 200 ? await r.json() : null;
                    }""",
                    key,
                )
                data = (meta or {}).get("data") or {}
                if not data.get("id"):
                    print("  [error] 公開記事の情報を取得できませんでした")
                    continue
                if data.get("status") != "published" and not force:
                    print(f"  [error] status={data.get('status')} のため中止（--force で続行可）")
                    continue

                # 取得時から本文が変わっていないか確認する。
                stored = load_json(
                    os.path.join(SCRIPTS, "_note_bodies", f"{key}.json")
                )
                current_fp = _body_fingerprint(
                    BeautifulSoup(data.get("body", ""), "html.parser")
                )
                stored_fp = _body_fingerprint(
                    BeautifulSoup(stored.get("body", ""), "html.parser")
                )
                if current_fp != stored_fp and not force:
                    print("  [error] 公開本文が取得時から変更されています。中止します。")
                    print(f"    現在: { {k: v for k, v in current_fp.items() if k != 'text'} }")
                    print(f"    取得時: { {k: v for k, v in stored_fp.items() if k != 'text'} }")
                    continue

                stamp = datetime.now(timezone(timedelta(hours=9))).strftime("%Y%m%d-%H%M%S")
                with open(
                    os.path.join(backup_dir, f"{key}-{stamp}.json"), "w", encoding="utf-8"
                ) as f:
                    json.dump(
                        {
                            "key": key,
                            "name": data.get("name"),
                            "body": data.get("body", ""),
                            "backed_up_at": stamp,
                        },
                        f,
                        ensure_ascii=False,
                        indent=1,
                    )

                # この公開記事専用の埋め込みキーを取得する。
                fresh_cards = {}
                for i in KEEPERS[key]:
                    url = plan[key]["links"][i]["url"]
                    if "/dp/" not in url and "/gp/product/" not in url:
                        continue
                    res = page.evaluate(
                        """async ([url, key]) => {
                            const q = 'url=' + encodeURIComponent(url)
                              + '&service=external-article&embeddable_key=' + key
                              + '&embeddable_type=Note';
                            const r = await fetch(
                              'https://note.com/api/v2/embed_by_external_api?' + q,
                              {credentials:'include'});
                            return {status:r.status, j:await r.json()};
                        }""",
                        [url, key],
                    )
                    fresh_cards[url] = {
                        "status": res["status"],
                        "data": (res["j"] or {}).get("data"),
                    }
                    if res["status"] != 200:
                        print(f"  [info] カード化不可: {url}")

                art = build_article(key, plan[key], fresh_cards)
                payload = {
                    "body": art["body"],
                    "body_length": art["body_text_length"],
                    "name": art["title"],
                    "index": False,
                    "is_lead_form": False,
                }
                res = page.evaluate(
                    """async ([nid, payload]) => {
                        const r = await fetch(
                          'https://note.com/api/v1/text_notes/draft_save?id=' + nid
                          + '&is_temp_saved=true',
                          {method:'POST',
                           headers:{'Content-Type':'application/json',
                                    'X-Requested-With':'XMLHttpRequest'},
                           credentials:'include',
                           body:JSON.stringify(payload)});
                        return {status:r.status, text:(await r.text()).slice(0,300)};
                    }""",
                    [data["id"], payload],
                )
                print("  save:", res["status"], res["text"][:120])
                if res["status"] not in (200, 201):
                    print("  [error] 保存に失敗したため公開を中止します")
                    continue

                page.reload(wait_until="domcontentloaded", timeout=90000)
                page.wait_for_timeout(9000)
                stats = page.evaluate(
                    """() => {
                        const pm = document.querySelector('.ProseMirror');
                        if (!pm) return null;
                        const figs = [...pm.querySelectorAll('figure')];
                        const amzfigs = figs.filter(
                          f => (f.getAttribute('data-src')||'').includes('amazon'));
                        const amzlinks = [...pm.querySelectorAll('a[href*="amazon.co.jp"]')]
                            .filter(a => !a.closest('figure'));
                        return {
                            title: document.querySelector(
                              'textarea[placeholder*="タイトル"]')?.value || '',
                            amzfig: amzfigs.length,
                            amztext: amzlinks.length,
                            imgs: pm.querySelectorAll('figure img').length,
                            h2: pm.querySelectorAll('h2').length,
                            textlen: pm.innerText.length,
                            card_price: pm.querySelectorAll(
                              '.external-article-widget-price').length,
                            card_image: pm.querySelectorAll(
                              '.external-article-widget-productImage').length,
                        };
                    }"""
                )
                print("  verify(editor):", json.dumps(stats, ensure_ascii=False))
                counts_ok = (
                    stats is not None
                    and stats["amzfig"] == art["card_count"]
                    and stats["amztext"] == art["text_count"]
                )
                if not counts_ok:
                    print("  [error] 編集画面の Amazon リンク数が想定と違うため公開を中止します")
                    applied[key] = {
                        "status": "saved_not_published",
                        "reason": "editor_count_mismatch",
                        "stats": stats,
                        "updated_at": stamp,
                    }
                    with open(applied_path, "w", encoding="utf-8") as f:
                        json.dump(applied, f, ensure_ascii=False, indent=1)
                    continue

                public_url = p2n.publish_note(page)
                if not public_url:
                    print("  [error] 公開（更新）に失敗しました。下書きは保存済みです。")
                    applied[key] = {
                        "status": "saved_not_published",
                        "reason": "publish_failed",
                        "stats": stats,
                        "updated_at": stamp,
                    }
                    with open(applied_path, "w", encoding="utf-8") as f:
                        json.dump(applied, f, ensure_ascii=False, indent=1)
                    continue

                verify = _verify_public(public_url, art)
                print("  verify(public):", json.dumps(verify, ensure_ascii=False))
                with open(
                    os.path.join(outgoing_dir, f"{key}.json"), "w", encoding="utf-8"
                ) as f:
                    json.dump(art, f, ensure_ascii=False, indent=1)

                applied[key] = {
                    "status": "published" if verify.get("ok") else "published_unverified",
                    "slug": a["slug"],
                    "title": art["title"],
                    "public_url": public_url,
                    "before": art["before_count"],
                    "after": art["after_count"],
                    "cards": art["card_count"],
                    "text": art["text_count"],
                    "editor_verify": stats,
                    "public_verify": verify,
                    "updated_at": datetime.now(
                        timezone(timedelta(hours=9))
                    ).isoformat(),
                }
                with open(applied_path, "w", encoding="utf-8") as f:
                    json.dump(applied, f, ensure_ascii=False, indent=1)
                time.sleep(2)
        finally:
            try:
                ctx.close()
            except Exception:  # noqa: BLE001
                pass

    print(f"\n反映結果: {applied_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true", help="修正案を生成する")
    ap.add_argument("--create-drafts", action="store_true", help="修正案を note の新規下書きとして保存する")
    ap.add_argument("--apply-live", action="store_true", help="修正済み本文を公開記事へ反映する")
    ap.add_argument("--keys", default="", help="カンマ区切りの key に限定する")
    ap.add_argument("--limit", type=int, default=0, help="処理する記事数の上限")
    ap.add_argument("--force", action="store_true", help="確認済み・反映済みでも強制する")
    args = ap.parse_args()

    plan_list = load_json(os.path.join(SCRIPTS, "_note_amazon_plan_raw.json"))
    plan = {a["key"]: a for a in plan_list}
    cards = load_json(os.path.join(SCRIPTS, "_note_amazon_cards.json"))
    slugs = slug_map()

    missing = [k for k in KEEPERS if k not in plan]
    if missing:
        raise SystemExit(f"plan に無い key: {missing}")

    articles = []
    for key in KEEPERS:
        art = build_article(key, plan[key], cards)
        art["slug"] = slugs.get(key, key)
        articles.append(art)
    articles.sort(key=lambda a: a["slug"])

    if args.build or not args.create_drafts:
        for sub in ("bodies", "drafts", "preview"):
            os.makedirs(os.path.join(OUT_DIR, sub), exist_ok=True)

        for a in articles:
            with open(os.path.join(OUT_DIR, "bodies", a["key"] + ".json"), "w", encoding="utf-8") as f:
                json.dump(a, f, ensure_ascii=False, indent=1)
            write_note_txt(a, os.path.join(OUT_DIR, "drafts", a["slug"] + ".note.txt"))
            write_preview(a, os.path.join(OUT_DIR, "preview", a["key"] + ".html"))

        write_report(articles, os.path.join(OUT_DIR, "REPORT.md"))

        with open(os.path.join(OUT_DIR, "SUMMARY.tsv"), "w", encoding="utf-8") as f:
            f.write("key\tslug\ttitle\tbefore\tafter\tcards\ttext\tremoved\n")
            for a in articles:
                f.write(
                    f"{a['key']}\t{a['slug']}\t{a['title']}\t{a['before_count']}\t"
                    f"{a['after_count']}\t{a['card_count']}\t{a['text_count']}\t{len(a['removed'])}\n"
                )

        print(f"生成しました: {OUT_DIR}")
        print(
            f"  記事 {len(articles)} / リンク {sum(a['before_count'] for a in articles)} → "
            f"{sum(a['after_count'] for a in articles)} / "
            f"カード {sum(a['card_count'] for a in articles)} / "
            f"テキスト {sum(a['text_count'] for a in articles)}"
        )
        for a in articles:
            print(
                f"  {a['slug']}: {a['before_count']}→{a['after_count']} "
                f"(card {a['card_count']}, text {a['text_count']})"
            )

    if args.create_drafts:
        keys = {k.strip() for k in args.keys.split(",") if k.strip()}
        create_note_drafts(articles, plan, keys or None, args.limit or None, args.force)

    if args.apply_live:
        keys = {k.strip() for k in args.keys.split(",") if k.strip()}
        apply_live(articles, plan, keys or None, args.limit or None, args.force)


if __name__ == "__main__":
    main()
