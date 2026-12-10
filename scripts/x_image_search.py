# -*- coding: utf-8 -*-
"""X通常投稿に添付する画像を「検索語」から探すモジュール。

通常のつぶやき(x-normal-post.py)が、本文に合う画像を探したいときに使う。
現在の既定ソースはAmazon.co.jpの商品画像(search_amazon_image、下記参照)。
Wikimedia Commons検索(search_commons_image)は旧ソースとして残してあるが、
現在のパイプラインからは呼ばれていない。

一般の画像検索エンジン(DuckDuckGo/Bing等)はAPIキー無しでは実用にならないため使わない
(2026-12-07 実機確認: DuckDuckGoの画像検索はJSチャレンジで弾かれ、BingはJS未実行だと
無関係な画像しか返らなかった)。

著作権上の経緯(2026-12-07): 当初はWikimedia Commonsに限定し、CC0→CC種類不問(BY/BY-SA等)の
順で緩和した。その後ユーザーが「やっぱりAmazonの商品画像を使いたい」と判断し、Amazon.co.jpの
検索結果から商品画像を直接取得する方式に変更した。これは既存のブログ運用方針
「Amazon商品ページの画像は使わない(規約上グレーなため)」(CLAUDE.md参照)を明確に上書きする
判断で、ユーザーがリスク(Amazon利用規約上グレー・商品写真の著作権は原則メーカー/Amazon側に
あり無断転載になり得る)を説明された上で選んだ方針。

顔検出フィルタ(2026-12-07追加): Commons検索時代に「Sennheiser HD 600」が実在のトランペット
奏者のポートレート写真(たまたま首にヘッドホンが写っていただけ)に誤マッチする事故が見つかった。
ライセイン・取得元に関わらず、実在の人物の写真を無関係な文脈に貼るのは肖像権・誤解のリスクが
あるため、OpenCVの顔検出(Haar Cascade)で人物の顔が写っている候補を機械的に除外する
(Amazon商品画像にもモデル着用写真等があり得るため、ソースを問わず適用する)。
"""
from __future__ import annotations

import html
import io
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_image import BANNED_LICENSE, get as _fetch_bytes, photo_problem  # noqa: E402

COMMONS_API = "https://commons.wikimedia.org/w/api.php"
MAX_SIDE = 1000
CANDIDATES_PER_QUERY = 8

AMAZON_SEARCH_URL = "https://www.amazon.co.jp/s?k={query}"
AMAZON_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
AMAZON_CANDIDATES_PER_QUERY = 6
_AMAZON_IMG_SIZE_RE = re.compile(r"\._[A-Z0-9,_]+_\.")

_SKIP_MIME_RE = re.compile(r"svg|tiff|pdf|djvu|ogg|webm|gif", re.I)

# 実在の人物が写り込んだ画像が無関係な話題(「Sennheiser HD 600」で奏者のポートレートが
# 釣られる等)に貼られる事故を防ぐための顔検出(2026-12-07、ユーザー指示)。
# Commonsの全文検索は「その対象を写した写真か」を保証しないため、License/実写判定だけでは
# この種の誤マッチを除けない。OpenCVのHaar Cascade(軽量・追加の学習済みモデル取得不要)で
# 顔が写っている候補を機械的に除外する。完全ではないが、明らかな人物写真の大半は弾ける。
_FACE_CASCADE = cv2.CascadeClassifier(
    os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
)


def _has_face(im: Image.Image) -> bool:
    try:
        gray = cv2.cvtColor(np.array(im.convert("RGB")), cv2.COLOR_RGB2GRAY)
        faces = _FACE_CASCADE.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40))
        return len(faces) > 0
    except Exception:
        # 検出自体に失敗した場合は安全側(顔ありとみなして除外)に倒す。
        return True


def _is_safe_license(license_name: str) -> bool:
    """CCの種類(BY/BY-SA等)は区別しない。NC(非営利限定)・ND(改変禁止)・ライセンス不明だけ除外する。

    fetch_image.py(ブログ画像)と同じ基準。ユーザー指示(2026-12-07)でCC0限定方針を撤回した。
    """
    s = (license_name or "").strip()
    return bool(s) and not BANNED_LICENSE.search(s)


def _strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def _search_candidates(query: str, limit: int = CANDIDATES_PER_QUERY) -> list[dict]:
    q = urllib.parse.urlencode({
        "action": "query", "generator": "search", "gsrsearch": query,
        "gsrnamespace": "6", "gsrlimit": str(limit), "format": "json",
        "prop": "imageinfo", "iiprop": "url|extmetadata|mime|size",
        "iiurlwidth": str(MAX_SIDE),
    })
    data = json.loads(_fetch_bytes(COMMONS_API + "?" + q))
    pages = (data.get("query") or {}).get("pages") or {}
    out: list[dict] = []
    for p in pages.values():
        ii_list = p.get("imageinfo") or []
        if not ii_list:
            continue
        ii = ii_list[0]
        mime = ii.get("mime") or ""
        if not mime.startswith("image") or _SKIP_MIME_RE.search(mime):
            continue
        meta = ii.get("extmetadata") or {}
        license_name = _strip_html((meta.get("LicenseShortName") or {}).get("value", ""))
        restrictions = _strip_html((meta.get("Restrictions") or {}).get("value", ""))
        if restrictions:
            continue
        if not _is_safe_license(license_name):
            continue
        download = ii.get("thumburl") or ii.get("url")
        if not download:
            continue
        author = _strip_html((meta.get("Artist") or {}).get("value", ""))[:80]
        out.append({
            "title": p.get("title", ""),
            "download": download,
            "page": ii.get("descriptionurl", ""),
            "license": license_name,
            "author": author,
        })
    return out


def search_commons_image(query: str, dest_dir: str | None = None) -> dict | None:
    """検索語からCC0/パブリックドメインの実写画像を1枚探し、ローカルに保存して返す。

    戻り値: {"path", "title", "license", "author", "page"} か、見つからなければ None。
    失敗(通信エラー・候補なし・全滅)しても例外は出さず None を返す。
    """
    query = (query or "").strip()
    if not query:
        return None
    try:
        candidates = _search_candidates(query)
    except Exception:
        return None

    for cand in candidates:
        try:
            raw = _fetch_bytes(cand["download"])
            im = Image.open(io.BytesIO(raw))
            im.load()
        except Exception:
            continue
        if photo_problem(im):
            continue
        if _has_face(im):
            continue
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        out_dir = dest_dir or tempfile.mkdtemp(prefix="x-img-")
        path = os.path.join(out_dir, "commons.jpg")
        try:
            im.convert("RGB").save(path, "JPEG", quality=85, optimize=True)
        except Exception:
            continue
        return {
            "path": path,
            "title": cand["title"],
            "license": cand["license"],
            "author": cand["author"],
            "page": cand["page"],
        }
    return None


def _amazon_get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={
        "User-Agent": AMAZON_UA,
        "Accept-Language": "ja-JP,ja;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read()


def _upsize_amazon_image_url(url: str) -> str:
    """サムネイルURL(例 ..._AC_UL320_.jpg)の画像サイズ指定を大きいサイズに差し替える。"""
    return _AMAZON_IMG_SIZE_RE.sub("._AC_SL1500_.", url, count=1)


def _search_amazon_candidates(query: str, limit: int = AMAZON_CANDIDATES_PER_QUERY) -> list[dict]:
    from bs4 import BeautifulSoup

    url = AMAZON_SEARCH_URL.format(query=urllib.parse.quote(query))
    soup = BeautifulSoup(_amazon_get(url), "html.parser")
    out: list[dict] = []
    for res in soup.select('div[data-component-type="s-search-result"]'):
        asin = res.get("data-asin") or ""
        img = res.select_one("img.s-image")
        src = img.get("src") if img else None
        if not asin or not src:
            continue
        title_el = res.select_one("h2 span")
        title = title_el.get_text(strip=True) if title_el else ""
        out.append({
            "asin": asin,
            "title": title,
            "download": _upsize_amazon_image_url(src),
            "page": f"https://www.amazon.co.jp/dp/{asin}",
        })
        if len(out) >= limit:
            break
    return out


def search_amazon_image(query: str, dest_dir: str | None = None) -> dict | None:
    """Amazon.co.jpの検索結果から商品画像を1枚取得する(2026-12-07、ユーザー指示で採用)。

    戻り値: {"path", "title", "asin", "page"} か、見つからなければ None。
    失敗(通信エラー・ブロック・候補なし・全滅)しても例外は出さず None を返し、
    呼び出し元はテキストのみの投稿にフォールバックする。
    """
    query = (query or "").strip()
    if not query:
        return None
    try:
        candidates = _search_amazon_candidates(query)
    except Exception:
        return None

    for cand in candidates:
        try:
            raw = _fetch_bytes(cand["download"])
            im = Image.open(io.BytesIO(raw))
            im.load()
        except Exception:
            continue
        if photo_problem(im):
            continue
        if _has_face(im):
            continue
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        out_dir = dest_dir or tempfile.mkdtemp(prefix="x-img-")
        path = os.path.join(out_dir, "amazon.jpg")
        try:
            im.convert("RGB").save(path, "JPEG", quality=85, optimize=True)
        except Exception:
            continue
        return {
            "path": path,
            "title": cand["title"],
            "asin": cand["asin"],
            "page": cand["page"],
        }
    return None
