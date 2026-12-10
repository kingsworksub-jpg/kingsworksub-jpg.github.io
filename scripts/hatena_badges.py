# -*- coding: utf-8 -*-
"""Inline-style Amazon associate links so they render as badges on Hatena Blog.

Hatena does not load this site's stylesheet, so on Hatena the CTA links come out as
plain blue text. This rewrites the body HTML with inline styles:

  * a link that is alone in its <p>        -> orange pill badge
  * a link inside <figcaption> (credit)    -> small orange pill badge
  * a link inline in a sentence            -> orange bold underlined text
  * <a class="product-banner">             -> left alone (hatena_banner.py already inlined it)
  * Hatena's native Amazon widget          -> left alone (already a card)

It also rewrites root-relative src/href (e.g. "/images/...") to absolute URLs, because
on Hatena's domain a relative path would 404.

Idempotent: an anchor that already carries the badge style is left unchanged.

    python hatena_badges.py < in.html > out.html
"""
from __future__ import annotations

import re
import sys

SITE_ORIGIN = "https://kingsworksub-jpg.github.io"
BADGE_MARK = "border-radius:999px"

PILL = (
    "display:inline-block;box-sizing:border-box;margin:0.2rem 0.35rem 0.2rem 0;"
    "padding:0.5em 1.05em;border-radius:999px;background:#E8590C;color:#fff;"
    "font-weight:700;font-size:0.9rem;line-height:1.5;text-decoration:none;"
    "border:1px solid #cf4e0a;"
)
SMALL = (
    "display:inline-block;box-sizing:border-box;margin:0.15em 0;padding:0.15em 0.65em;"
    "border-radius:999px;background:#E8590C;color:#fff;font-weight:700;font-size:0.7rem;"
    "line-height:1.5;text-decoration:none;"
)
INLINE = "color:#c2410c;font-weight:600;text-decoration:underline;text-underline-offset:2px;"

ANCHOR_RE = re.compile(r"<a\b[^>]*>.*?</a>", re.S | re.I)
AMAZON_RE = re.compile(r"amazon\.co\.jp", re.I)
REL_RE = re.compile(r'\b(src|href)="/(?!/)')


def _set_style(tag: str, style: str) -> str:
    """Replace the tag's style attribute (or add one)."""
    if re.search(r'\sstyle="', tag):
        return re.sub(r'\sstyle="[^"]*"', f' style="{style}"', tag, count=1)
    return re.sub(r"\s*/?>$", lambda m: f' style="{style}"' + m.group(0).lstrip(), tag, count=1)


def _protected_ranges(html: str) -> list[tuple[int, int]]:
    """Ranges that must not be restyled: product banners and Hatena's native ASIN cards."""
    ranges: list[tuple[int, int]] = []
    for m in re.finditer(r'<a\b[^>]*\bclass="product-banner"[^>]*>.*?</a>', html, re.S | re.I):
        ranges.append((m.start(), m.end()))
    # Hatena's Amazon widget: scan <div> depth so nested divs don't end it early.
    for m in re.finditer(r'<div\b[^>]*\bclass="[^"]*hatena-asin-detail[^"]*"[^>]*>', html, re.I):
        depth = 0
        i = m.start()
        while True:
            nxt_open = html.find("<div", i)
            nxt_close = html.find("</div>", i)
            if nxt_close < 0:
                break
            if nxt_open >= 0 and nxt_open < nxt_close:
                depth += 1
                i = nxt_open + 4
            else:
                depth -= 1
                i = nxt_close + 6
                if depth <= 0:
                    ranges.append((m.start(), i))
                    break
    return ranges


def _in_ranges(pos: int, ranges: list[tuple[int, int]]) -> bool:
    return any(a <= pos < b for a, b in ranges)


def _classify(html: str, m: re.Match) -> str | None:
    """Return 'small' (figcaption), 'pill' (alone in a paragraph) or 'inline'."""
    start, end = m.start(), m.end()
    fig_open = html.rfind("<figcaption", 0, start)
    fig_close = html.rfind("</figcaption>", 0, start)
    if fig_open > fig_close:
        return "small"

    p_open = html.rfind("<p", 0, start)
    p_close = html.rfind("</p>", 0, start)
    if p_open > p_close:
        p_end = html.find("</p>", end)
        if p_end >= 0:
            inner = html[p_open:p_end]
            inner = ANCHOR_RE.sub("", inner)
            inner = re.sub(r"<[^>]+>", "", inner)
            inner = inner.replace("&nbsp;", "").replace("\u00a0", "").strip()
            if not inner:
                return "pill"
    return "inline"


def inline_badges(html: str) -> str:
    html = REL_RE.sub(lambda m: f'{m.group(1)}="{SITE_ORIGIN}/', html)
    protected = _protected_ranges(html)
    out: list[str] = []
    pos = 0
    for m in ANCHOR_RE.finditer(html):
        if not AMAZON_RE.search(m.group(0)):
            continue
        if _in_ranges(m.start(), protected):
            continue
        if BADGE_MARK in m.group(0):
            continue
        if "<img" in m.group(0).lower():
            continue  # image links are figures, not text CTAs
        kind = _classify(html, m)
        if kind is None:
            continue
        style = {"small": SMALL, "pill": PILL, "inline": INLINE}[kind]
        open_end = m.group(0).find(">") + 1
        open_tag = _set_style(m.group(0)[:open_end], style)
        out.append(html[pos:m.start()])
        out.append(open_tag + m.group(0)[open_end:])
        pos = m.end()
    out.append(html[pos:])
    return "".join(out)


def main() -> None:
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(inline_badges(sys.stdin.read()))


if __name__ == "__main__":
    main()
