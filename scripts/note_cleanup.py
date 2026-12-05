# -*- coding: utf-8 -*-
"""note.com の壊れた product-banner テキストの修復と、Amazon リンクの重複整理を
任意の記事(key)リストに対して自動実行する。

`note_amazon_fix.py` は24記事分の keeper(残すリンク番号)を手作業で指定していたが、
このスクリプトは記事ごとに自動で「同じ商品(ASIN・検索キーワード)は1つだけ残す」
選定を行い、より広い範囲の記事に適用できるようにしたもの。

壊れた product-banner の検知(2026-12-05 発見):
  convert-to-note.py の旧バージョンには `.product-banner` ブロックを正しく変換
  できないケースがあり、`<a class="product-banner" href="...">` などの生HTMLタグが
  1行ずつ別々の <p> として note に貼り付けられ、読者には壊れたタグがそのまま
  文字として表示されていた(例: nc39b11e62ae9 ほか)。現在の convert-to-note.py は
  修正済みだが、過去に投稿済みの記事は直っていない。このスクリプトは note API から
  取得した本文中にこのパターンを見つけたら、本物の `<a href=...><img></a>` に
  組み直してから重複整理にかける。

使い方:
  python scripts/note_cleanup.py --keys k1,k2,... --build         # 修正案をファイル出力(公開には触れない)
  python scripts/note_cleanup.py --keys k1,k2,... --apply-live    # 実際に公開記事へ反映
  python scripts/note_cleanup.py --keys k1,k2,... --apply-live --limit 3
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import time
import uuid
from datetime import datetime, timezone, timedelta

from bs4 import BeautifulSoup, NavigableString, Tag

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
OUT_DIR = os.path.join(SCRIPTS, "note-drafts", "cleanup")

ASIN_RE = re.compile(r"/dp/([A-Z0-9]{10})")
BROKEN_OPEN_RE = re.compile(r'^<a\s+class="product-banner"\s+href="([^"]+)"[^>]*>$')
BROKEN_IMG_RE = re.compile(r'^<img\s+src="([^"]+)"\s+alt="([^"]*)"[^>]*>$')
BROKEN_CLOSE_RE = re.compile(r"^</a>$")


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def slug_map() -> dict[str, str]:
    idx = load_json(os.path.join(SCRIPTS, "note-index.json"))
    return {n["key"]: n["slug"] for n in idx.get("notes", [])}


def fix_broken_banner_paragraphs(soup: BeautifulSoup) -> int:
    """壊れた product-banner の5段落シーケンスを、本物の<a><img></a>に組み直す。"""
    ps = soup.find_all("p")
    fixed = 0
    i = 0
    while i < len(ps):
        p = ps[i]
        text = p.get_text()
        m_open = BROKEN_OPEN_RE.match(text.strip())
        if not m_open:
            i += 1
            continue
        href = m_open.group(1)
        # 次の <p> が img 行のはず
        if i + 1 >= len(ps):
            break
        m_img = BROKEN_IMG_RE.match(ps[i + 1].get_text().strip())
        if not m_img:
            i += 1
            continue
        img_src, img_alt = m_img.group(1), m_img.group(2)
        # </a> になる <p> を探す(直近10個以内)
        close_idx = None
        for j in range(i + 2, min(i + 10, len(ps))):
            if BROKEN_CLOSE_RE.match(ps[j].get_text().strip()):
                close_idx = j
                break
        if close_idx is None:
            i += 1
            continue
        label_parts = [ps[k].get_text().strip() for k in range(i + 2, close_idx)]
        label = " ".join(x for x in label_parts if x) or img_alt

        new_a = soup.new_tag("a", href=href)
        new_a["target"] = "_blank"
        new_a["rel"] = "noopener sponsored nofollow"
        new_img = soup.new_tag("img", src=img_src, alt=img_alt)
        new_a.append(new_img)
        new_p = soup.new_tag("p")
        new_p.append(new_a)
        label_p = soup.new_tag("p")
        label_p.string = label

        ps[i].insert_before(new_p)
        ps[i].insert_before(label_p)
        for k in range(i, close_idx + 1):
            ps[k].decompose()
        fixed += 1
        # ps のインデックスはもう無効なので作り直す
        ps = soup.find_all("p")
        i = 0
    return fixed


def is_amazon(a: Tag) -> bool:
    href = a.get("href") or ""
    return "amazon.co.jp" in href


def amazon_anchors(soup: BeautifulSoup) -> list[Tag]:
    out = []
    for a in soup.find_all("a", href=True):
        if not is_amazon(a):
            continue
        if a.find_parent("figure") is not None:
            continue
        out.append(a)
    return out


def standalone_paragraph(a: Tag) -> Tag | None:
    par = a.find_parent("p")
    if par is None:
        return None
    if par.get_text(" ", strip=True) == a.get_text(" ", strip=True):
        return par
    return None


def normalize_url(url: str) -> str:
    m = ASIN_RE.search(url)
    if m:
        return "asin:" + m.group(1)
    if "/s?" in url or "/s/" in url:
        return "search:" + url
    return "url:" + url


def select_keepers(soup: BeautifulSoup) -> list[int]:
    """同じ商品(ASIN・検索キーワード)は1つだけ残す。dp/リンクかつ説明が長いものを優先する。"""
    anchors = amazon_anchors(soup)
    groups: dict[str, list[int]] = {}
    for i, a in enumerate(anchors):
        norm = normalize_url(a["href"])
        groups.setdefault(norm, []).append(i)

    def score(i: int) -> tuple:
        a = anchors[i]
        has_dp = "/dp/" in a["href"] or "/gp/product/" in a["href"]
        par = standalone_paragraph(a)
        label_len = len(a.get_text(" ", strip=True))
        return (1 if has_dp else 0, 1 if par is not None else 0, label_len)

    keep_idx = []
    for norm, idxs in groups.items():
        best = max(idxs, key=score)
        keep_idx.append(best)
    return sorted(keep_idx)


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


def existing_card_targets(soup: BeautifulSoup) -> set[str]:
    """既に <figure embedded-service="external-article"> になっている Amazon カードの対象。"""
    out = set()
    for fig in soup.find_all("figure"):
        src = fig.get("data-src") or ""
        if "amazon.co.jp" in src:
            out.add(normalize_url(src))
    return out


def build_article(key: str, title: str, body_html: str, fetch_card) -> dict:
    soup = BeautifulSoup(body_html, "html.parser")
    n_fixed = fix_broken_banner_paragraphs(soup)
    anchors = amazon_anchors(soup)
    keep_idx = set(select_keepers(soup))

    seen: set[str] = set(existing_card_targets(soup))
    kept: list[dict] = []
    removed: list[dict] = []

    for i, a in enumerate(anchors):
        url = a["href"]
        norm = normalize_url(url)
        if i not in keep_idx or norm in seen:
            par = standalone_paragraph(a)
            removed.append({
                "index": i, "url": url,
                "label": a.get_text(" ", strip=True),
                "reason": "duplicate" if norm in seen else "not_selected",
            })
            if par is not None:
                par.decompose()
            else:
                a.decompose()
            continue

        seen.add(norm)
        par = standalone_paragraph(a)
        card_data = None
        if par is not None and ("/dp/" in url or "/gp/product/" in url):
            card_data = fetch_card(url)
        card = card_data is not None and card_data.get("status") == 200 and card_data.get("data")
        kept.append({
            "index": i, "url": url,
            "label": a.get_text(" ", strip=True),
            "mode": "card" if card else "text",
        })
        if card:
            par.replace_with(card_figure(soup, url, card_data["data"]))

    body = str(soup)
    text_len = len(BeautifulSoup(body, "html.parser").get_text())
    return {
        "key": key, "title": title,
        "broken_fixed": n_fixed,
        "before_count": len(anchors),
        "after_count": len(kept),
        "card_count": sum(1 for x in kept if x["mode"] == "card"),
        "text_count": sum(1 for x in kept if x["mode"] == "text"),
        "kept": kept, "removed": removed,
        "body": body, "body_text_length": text_len,
    }


def _body_fingerprint(soup: BeautifulSoup) -> dict:
    return {
        "text": re.sub(r"\s+", "", soup.get_text()),
        "h2": len(soup.find_all("h2")),
        "h3": len(soup.find_all("h3")),
    }


def _verify_public(url: str, art: dict, attempts: int = 8) -> dict:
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
        amz_figs = [f for f in soup.find_all("figure")
                    if f.get("embedded-service") == "external-article"
                    and "amazon" in (f.get("data-src") or "")]
        amz_links = [a for a in soup.find_all("a", href=True)
                     if "amazon.co.jp" in a["href"] and a.find_parent("figure") is None]
        broken_remaining = '&lt;a class=&quot;product-banner' in raw
        urls = [f.get("data-src", "") for f in amz_figs] + [a["href"] for a in amz_links]
        last = {
            "attempt": attempt,
            "amz_figs": len(amz_figs), "amz_links": len(amz_links),
            "unique_urls": len({normalize_url(u) for u in urls}),
            "total_urls": len(urls),
            "broken_remaining": broken_remaining,
        }
        if (last["amz_figs"] == art["card_count"] and last["amz_links"] == art["text_count"]
                and last["unique_urls"] == last["total_urls"] and not broken_remaining):
            last["ok"] = True
            return last
        time.sleep(4)
    last["ok"] = False
    return last


def apply_live(keys: list[str], limit: int | None, force: bool, build_only: bool):
    import importlib.machinery
    import importlib.util

    from playwright.sync_api import sync_playwright

    loader = importlib.machinery.SourceFileLoader(
        "p2n", os.path.join(ROOT, "scripts", "post-to-note.py")
    )
    spec = importlib.util.spec_from_loader("p2n", loader)
    p2n = importlib.util.module_from_spec(spec)
    loader.exec_module(p2n)

    os.makedirs(OUT_DIR, exist_ok=True)
    applied_path = os.path.join(OUT_DIR, "APPLIED.json")
    applied = load_json(applied_path) if os.path.exists(applied_path) else {}
    backup_dir = os.path.join(OUT_DIR, "live-backup")
    os.makedirs(backup_dir, exist_ok=True)

    slugs = slug_map()
    targets = keys
    if not force:
        targets = [k for k in targets if applied.get(k, {}).get("status") != "published"]
    if limit:
        targets = targets[:limit]
    if not targets:
        print("対象の記事はありません。")
        return

    with sync_playwright() as p:
        ctx, page = p2n.open_editor(p, headless=True)
        try:
            for n, key in enumerate(targets, 1):
                slug = slugs.get(key, key)
                print(f"\n[{n}/{len(targets)}] {slug} ({key})", flush=True)
                editor_url = f"https://editor.note.com/notes/{key}/edit/"
                page.goto(editor_url, wait_until="domcontentloaded", timeout=90000)
                page.wait_for_timeout(9000)

                meta = page.evaluate(
                    """async (k) => {
                        const r = await fetch('https://note.com/api/v3/notes/' + k, {credentials:'include'});
                        return r.status === 200 ? await r.json() : null;
                    }""",
                    key,
                )
                data = (meta or {}).get("data") or {}
                if not data.get("id"):
                    print("  [error] 記事情報を取得できませんでした")
                    applied[key] = {"status": "error", "reason": "fetch_failed"}
                    continue
                if data.get("status") != "published" and not force:
                    print(f"  [error] status={data.get('status')} のため中止")
                    continue

                title = data.get("name", "")
                body_html = data.get("body", "")

                def fetch_card(url, _key=key, _page=page):
                    q = ("url=" + __import__("urllib.parse", fromlist=["quote"]).quote(url, safe="")
                         + "&service=external-article&embeddable_key=" + _key
                         + "&embeddable_type=Note")
                    res = _page.evaluate(
                        """async (q) => {
                            const r = await fetch('https://note.com/api/v2/embed_by_external_api?' + q,
                                                  {credentials:'include'});
                            return {status:r.status, j: await r.json()};
                        }""",
                        q,
                    )
                    return {"status": res["status"], "data": (res["j"] or {}).get("data")}

                art = build_article(key, title, body_html, fetch_card)
                print(f"  変化: before={art['before_count']} after={art['after_count']} "
                      f"card={art['card_count']} text={art['text_count']} "
                      f"broken_fixed={art['broken_fixed']}")

                os.makedirs(os.path.join(OUT_DIR, "plan"), exist_ok=True)
                with open(os.path.join(OUT_DIR, "plan", key + ".json"), "w", encoding="utf-8") as f:
                    json.dump(art, f, ensure_ascii=False, indent=1)

                if build_only:
                    continue
                if art["after_count"] == art["before_count"] and art["broken_fixed"] == 0:
                    print("  変更なし。スキップします。")
                    applied[key] = {"status": "no_change_needed", "slug": slug}
                    with open(applied_path, "w", encoding="utf-8") as f:
                        json.dump(applied, f, ensure_ascii=False, indent=1)
                    continue

                stamp = datetime.now(timezone(timedelta(hours=9))).strftime("%Y%m%d-%H%M%S")
                with open(os.path.join(backup_dir, f"{key}-{stamp}.json"), "w", encoding="utf-8") as f:
                    json.dump({"key": key, "name": title, "body": body_html}, f, ensure_ascii=False, indent=1)

                payload = {
                    "body": art["body"], "body_length": art["body_text_length"],
                    "name": title, "index": False, "is_lead_form": False,
                }
                res = page.evaluate(
                    """async ([nid, payload]) => {
                        const r = await fetch('https://note.com/api/v1/text_notes/draft_save?id=' + nid + '&is_temp_saved=true',
                           {method:'POST', headers:{'Content-Type':'application/json','X-Requested-With':'XMLHttpRequest'},
                            credentials:'include', body:JSON.stringify(payload)});
                        return {status:r.status, text:(await r.text()).slice(0,300)};
                    }""",
                    [data["id"], payload],
                )
                print("  save:", res["status"])
                if res["status"] not in (200, 201):
                    print("  [error] 保存失敗、公開を中止します")
                    applied[key] = {"status": "save_failed", "slug": slug, "updated_at": stamp}
                    with open(applied_path, "w", encoding="utf-8") as f:
                        json.dump(applied, f, ensure_ascii=False, indent=1)
                    continue

                page.reload(wait_until="domcontentloaded", timeout=90000)
                page.wait_for_timeout(9000)

                public_url = p2n.publish_note(page)
                if not public_url:
                    print("  [error] 公開（更新）に失敗。下書きは保存済み")
                    applied[key] = {"status": "saved_not_published", "slug": slug, "updated_at": stamp}
                    with open(applied_path, "w", encoding="utf-8") as f:
                        json.dump(applied, f, ensure_ascii=False, indent=1)
                    continue

                verify = _verify_public(public_url, art)
                print("  verify:", json.dumps(verify, ensure_ascii=False))
                applied[key] = {
                    "status": "published" if verify.get("ok") else "published_unverified",
                    "slug": slug, "title": title, "public_url": public_url,
                    "before": art["before_count"], "after": art["after_count"],
                    "cards": art["card_count"], "text": art["text_count"],
                    "broken_fixed": art["broken_fixed"],
                    "verify": verify,
                    "updated_at": datetime.now(timezone(timedelta(hours=9))).isoformat(),
                }
                with open(applied_path, "w", encoding="utf-8") as f:
                    json.dump(applied, f, ensure_ascii=False, indent=1)
                time.sleep(2)
        finally:
            try:
                ctx.close()
            except Exception:  # noqa: BLE001
                pass
    print(f"\n結果: {applied_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keys", required=True, help="カンマ区切りの note key")
    ap.add_argument("--build", action="store_true", help="修正案のみ生成（公開には触れない）")
    ap.add_argument("--apply-live", action="store_true", help="公開記事へ反映する")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    keys = [k.strip() for k in args.keys.split(",") if k.strip()]
    apply_live(keys, args.limit or None, args.force, build_only=args.build and not args.apply_live)


if __name__ == "__main__":
    main()
