# -*- coding: utf-8 -*-
"""Render .photo photo--left/right figures as non-floating, centered blocks for Ameba.

Ameba injects its own in-article ads (`in-article-injected-ad-N`, SP_InreadPanel /
PC_InreadPanel) into the article body based on character offsets in the raw text, with
no awareness of any CSS float that happens to still be open at that point. A
non-positioned float is painted after in-flow block boxes but before inline-level boxes
(CSS2.1 Appendix E), and Ameba's SP in-article ad slot is an inline-level iframe, so when
the ad lands while our float is still active, the ad paints *on top of* the floated
figure -- visually covering part of the photo (confirmed 2026-12-06 on mobile: a
`photo photo--right` figure and `in-article-injected-ad-*` landed on fully overlapping
rectangles).

We don't control where Ameba's script decides to inject an ad, so the float itself has
to go. This mirrors the note.com figure treatment (float is not supported there either,
so images simply stack -- see CLAUDE.md), applied to Ameba for the same reason: no
floating rectangle left means there's nothing for an ad to land on top of.

Idempotent: a figure that already has a style attribute is left alone.

    python ameba_figures.py < in.html > out.html
"""

from __future__ import annotations

import re
import sys

FIGURE = re.compile(r'<figure\b([^>]*)\bclass="photo photo--(left|right)"([^>]*)>(.*?)</figure>', re.S)
IMG_TAG_RE = re.compile(r"<img\b[^>]*>")
WIDTH_ATTR_RE = re.compile(r'width="(\d+)"')
HEIGHT_ATTR_RE = re.compile(r'height="(\d+)"')

TARGET_WIDTH = 320

FIG_STYLE = "display:block;width:100%;max-width:320px;margin:0.8em auto 1.2em;text-align:center"
IMG_STYLE = "width:100%;height:auto;display:block;margin:0 auto"
CAPTION_STYLE = "font-size:0.8em;line-height:1.5;margin:0.4em 0 0;text-align:center"
CREDIT_STYLE = "display:block;font-size:0.72em;line-height:1.4;color:#888;margin-top:0.2em;text-align:center"


def _fix_img(m: re.Match) -> str:
    tag = m.group(0)
    w, h = WIDTH_ATTR_RE.search(tag), HEIGHT_ATTR_RE.search(tag)
    if w and h:
        ow, oh = int(w.group(1)), int(h.group(1))
        if ow > TARGET_WIDTH:
            nh = round(oh * TARGET_WIDTH / ow)
            tag = WIDTH_ATTR_RE.sub(f'width="{TARGET_WIDTH}"', tag, count=1)
            tag = HEIGHT_ATTR_RE.sub(f'height="{nh}"', tag, count=1)
    if "style=" not in tag:
        tag = tag.replace("<img", f'<img style="{IMG_STYLE}"', 1)
    return tag


def _fix_figure(m: re.Match) -> str:
    before, side, after, body = m.group(1), m.group(2), m.group(3), m.group(4)
    if "style=" in before + after:
        return m.group(0)  # already converted
    body = IMG_TAG_RE.sub(_fix_img, body, count=1)
    body = body.replace("<figcaption>", f'<figcaption style="{CAPTION_STYLE}">')
    body = body.replace('<span class="credit">', f'<span class="credit" style="{CREDIT_STYLE}">')
    return f'<figure{before}class="photo photo--{side}"{after} style="{FIG_STYLE}">{body}</figure>'


def stack_figures(html: str) -> str:
    return FIGURE.sub(_fix_figure, html)


if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(stack_figures(sys.stdin.read()))
