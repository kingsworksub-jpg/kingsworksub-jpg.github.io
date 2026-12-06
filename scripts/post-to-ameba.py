# -*- coding: utf-8 -*-
"""Amebaブログ(アメブロ) への投稿を Playwright で自動化する。

Ameba には投稿用の公開 API が無いため、Chromium/Edge の永続プロファイルに
ログイン状態を保存し、ブログ編集画面への入力を自動化する。

編集画面の仕様(2026-10-11 実測):
  - エディタURL: https://blog.ameba.jp/ucs/entry/srventryinsertinput.do
    (未ログインだと auth.user.ameba.jp へリダイレクトされる)
  - タイトル: input[name="entry_title"]  (placeholder「タイトルを入力してください」)
  - 本文: textarea#amebloeditor[name="entry_text"] を CKEditor が置き換える。
    `CKEDITOR.instances['amebloeditor'].setData(html)` で内容を設定する。
  - 投稿/下書き: button.js-submitButton[publishflg="0"]=投稿する / [publishflg="1"]=下書き保存
  - ログイン画面は https://auth.user.ameba.jp/signin (user.ameba.jp/login は接続できない)
  - **本文に amazon.co.jp への生リンクがあると「投稿する」が失敗する**(2026-10-11実測。「保存ができませんでした。
    リンクを削除するかAmeba Pickリンクに差し替えて投稿を行ってください。」というエラーが、投稿する押下後に開く
    ポップアップ(srventryupdateend.do)に出る。見た目は普通に編集画面へ戻るだけなので気づきにくい)。
    `convert_amazon_links_to_pick()` が setData 後に対応する。ASINが分かるリンク(`.../dp/{ASIN}`)が
    画像を包んでいれば、Ameba自身の「pickCreative」アンカー(`href=""` + `data-df-item-id`/`data-item-id`
    属性)に作り替える — Ameba側のJSがページ表示時にこれを実際の追跡リンクに解決する(2026-10-11実機確認: クリックで
    `amazon.co.jp/dp/{ASIN}?...&tag=amebablog_st1-22` に遷移。Amebaの共有Associatesタグによる按分)。
    画像の直後に「（※画像からAmazonの詳細・購入ページへ移動します）」という小さな注記も挿入する。
    ASINが無いAmazonリンク(検索リンクのフォールバック、キャプション内の文字リンク、
    まとめ表など)はリンクだけ外す(今まで通り)。figure の中の検索リンクも外すが、
    その figure には `data-pick-skip` を付けて、ASINの自動割当(下記)が別商品の
    ASINを誤って貼らないようにする(2026-11-14)。ASINがあるテキストリンクは、
    Ameba Pickのテキストリンク形式(`class="pickCreative"` + `href=""` + data属性)に
    変換する(2026-11-14、コンバージョン率改善プランA)。
  - 公開URL: https://ameblo.jp/sfd0501/entry-{entry_id}.html (ブログID "sfd0501")

使い方:
  # 1回だけ。ブラウザ(Edge)が開くので手動でログインすると検知して終了する
  python scripts/post-to-ameba.py --login

  # 記事を下書き保存 (Hugo でレンダリングした本文を入力し、下書き保存ボタンを押す)
  python scripts/post-to-ameba.py --slug <slug> --save

  # 記事を公開
  python scripts/post-to-ameba.py --slug <slug> --publish

  # CVR最適化(CTA/テキストリンクの自動挿入)を無効にして公開
  python scripts/post-to-ameba.py --slug <slug> --publish --no-cvr
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from affiliate_tag import rewrite_for  # noqa: E402
from ameba_figures import stack_figures  # noqa: E402
from cvr_optimize import optimize as cvr_optimize  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

BASE = r"C:\Users\norio\my-github-blog"
POSTS = os.path.join(BASE, "content", "posts")
PROFILE = os.path.join(BASE, "data", "ameba_user_data")
EDITOR_URL = "https://blog.ameba.jp/ucs/entry/srventryinsertinput.do"
ADMIN_LIST_URL = "https://blog.ameba.jp/ucs/entry/srventrylist.do"
LOGIN_URL = "https://auth.user.ameba.jp/signin"
SITE = "https://kingsworksub-jpg.github.io"
LOGIN_TIMEOUT = 480  # seconds

INIT_SCRIPT = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
window.chrome = window.chrome || {runtime: {}};
Object.defineProperty(navigator, 'languages', {get: () => ['ja', 'ja-JP', 'en']});
"""


def parse_front_matter(text):
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    raw = text[3:end]
    body = text[end + 4:].lstrip("\n")
    meta = {}
    for line in raw.split("\n"):
        line = line.strip()
        if not line or ":" not in line:
            continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        meta[k] = v
    return meta, body


def extract_post_content(html_path):
    """<div class="post-content md-content"> の中身を div のネストを追跡して抽出する。

    extract-post-html.sh の awk ロジックの移植。開始マーカー行の残りも本文に含める。
    """
    with open(html_path, encoding="utf-8") as f:
        html = f.read()
    marker = '<div class="post-content md-content">'
    start = html.find(marker)
    if start == -1:
        raise RuntimeError(f"post-content not found in {html_path}")
    i = start + len(marker)
    depth = 1
    out = []
    buf = []
    n = len(html)
    while i < n and depth > 0:
        # 次の <div か </div> を探す
        open_i = html.find("<div", i)
        close_i = html.find("</div>", i)
        if open_i == -1 and close_i == -1:
            buf.append(html[i:])
            break
        if close_i != -1 and (open_i == -1 or close_i < open_i):
            buf.append(html[i:close_i])
            depth -= 1
            i = close_i + 6
            if depth == 0:
                break
            buf.append("</div>")
        else:
            buf.append(html[i:open_i + 4])
            depth += 1
            i = open_i + 4
    out = "".join(buf)
    # ルート相対の src/href を絶対URLにする
    out = re.sub(r'(src|href)="/([^"#])', rf'\1="{SITE}/\2', out)
    return out


FIGURE_RE = re.compile(r'<figure class="photo photo--(?:left|right)".*?</figure>', re.S)
IMG_TAG_RE = re.compile(r"<img\b[^>]*>")
WIDTH_ATTR_RE = re.compile(r'width="(\d+)"')
HEIGHT_ATTR_RE = re.compile(r'height="(\d+)"')
AMEBA_FIGURE_IMG_WIDTH = 220


def shrink_figure_img_attrs(html, target_width=AMEBA_FIGURE_IMG_WIDTH):
    """Rewrite width/height on <img> inside .photo figures down to a target display size.

    Historical note (2026-10-11): Ameba's own lazy-load rewriter (added on save: data-src +
    a placeholder SVG) looks at the img's width/height *attributes*, not inline CSS, to
    decide layout. A large attribute (e.g. the image's native 750x1000 from
    fetch_image.py) made it pick data-amb-layout="fill-width" and stretch the image to the
    full column width, breaking the float and overlapping the text that was supposed to
    wrap beside it.

    As of 2026-12-06, `render_body_html()` no longer floats figures for Ameba at all (see
    `ameba_figures.stack_figures()` -- floats turned out to collide with Ameba's own
    in-article ad injection). This function is kept only for the one-off batch scripts
    under data/ that still import it directly; the main pipeline no longer calls it.
    """

    def fix_img(m):
        tag = m.group(0)
        w, h = WIDTH_ATTR_RE.search(tag), HEIGHT_ATTR_RE.search(tag)
        if not w or not h:
            return tag
        ow, oh = int(w.group(1)), int(h.group(1))
        if ow <= target_width:
            return tag
        nh = round(oh * target_width / ow)
        tag = WIDTH_ATTR_RE.sub(f'width="{target_width}"', tag, count=1)
        tag = HEIGHT_ATTR_RE.sub(f'height="{nh}"', tag, count=1)
        return tag

    def fix_figure(m):
        return IMG_TAG_RE.sub(fix_img, m.group(0), count=1)

    return FIGURE_RE.sub(fix_figure, html)


def render_body_html(slug, cvr=True):
    """Hugo で記事をレンダリングし、本文の HTML を返す(はてな用変換も適用)。

    cvr=True(既定) のとき、Ameba 向けにコンバージョン率改善プランA
    (scripts/cvr_optimize.py)を適用する。既存の figure・画像 URL・リンクは
    変更せず、CTA ブロックとテキストリンクだけを挿入する。
    """
    build = tempfile.mkdtemp(prefix="ameba-build-")
    try:
        subprocess.run(
            ["hugo", "--destination", build],
            cwd=BASE, check=True, capture_output=True,
        )
        post = os.path.join(build, "posts", slug, "index.html")
        if not os.path.exists(post):
            raise RuntimeError(f"rendered post not found: {post} (slug={slug})")
        body = extract_post_content(post)

        if cvr:
            body, changes = cvr_optimize(body, platform="ameba")
            for c in changes:
                print(f"CVR: {c}")
            if not changes:
                print("CVR: 追加の導線最適化はありません")

        py = None
        for cand in (
            os.path.join(BASE, "scripts", ".venv", "Scripts", "python.exe"),
            sys.executable,
        ):
            if os.path.exists(cand):
                py = cand
                break
        if py is None:
            py = sys.executable
        body = subprocess.run(
            [py, os.path.join(BASE, "scripts", "hatena_banner.py")],
            input=body.encode("utf-8"),
            capture_output=True, check=True,
        ).stdout.decode("utf-8")
        # Figures are rendered as non-floating, centered blocks for Ameba (not the
        # left/right float used on the site and Hatena) -- see ameba_figures.py for why.
        body = stack_figures(body)
        body = rewrite_for(body, "ameba")
        return body
    finally:
        shutil.rmtree(build, ignore_errors=True)


def open_browser(p):
    ctx = p.chromium.launch_persistent_context(
        user_data_dir=PROFILE,
        headless=False,
        channel="msedge",
        viewport={"width": 1366, "height": 900},
        locale="ja-JP",
    )
    ctx.add_init_script(INIT_SCRIPT)
    return ctx


def is_logged_in(checker):
    try:
        checker.goto(EDITOR_URL, wait_until="domcontentloaded", timeout=30000)
        checker.wait_for_timeout(1200)
        return "blog.ameba.jp/ucs/entry" in checker.url and "login" not in checker.url
    except Exception as e:
        print("  (check err)", str(e)[:100])
        return False


def do_login(p):
    ctx = open_browser(p)
    page = ctx.new_page()
    checker = ctx.new_page()
    print("Ameba ログインページを開きます。表示された画面でログインしてください。")
    try:
        page.goto(LOGIN_URL, wait_until="domcontentloaded", timeout=60000)
    except Exception as e:
        print("login page err:", e)
    page.bring_to_front()

    start = time.time()
    ok = False
    while time.time() - start < LOGIN_TIMEOUT:
        time.sleep(5)
        if is_logged_in(checker):
            ok = True
            break
        print(f"  ... waiting ({int(time.time()-start)}s)")
    if not ok:
        print("TIMEOUT: ログインを検知できませんでした。")
        ctx.close()
        sys.exit(1)
    print("ログイン完了。プロファイルを保存しました。後は --slug で投稿できます。")
    ctx.close()


def dismiss_dialogs(page):
    """Ameba editor pops up onboarding/notice <dialog> elements (e.g. "AmebaPickからのお知らせ")
    that intercept clicks. Close whatever is open, a few times, falling back to Escape."""
    for _ in range(4):
        dlg = page.query_selector("dialog[open]")
        if not dlg:
            return
        closed = False
        for b in dlg.query_selector_all("button"):
            try:
                if b.is_visible():
                    b.click(timeout=1500, force=True)
                    closed = True
                    break
            except Exception:
                pass
        page.wait_for_timeout(500)
        if not closed:
            page.keyboard.press("Escape")
            page.wait_for_timeout(500)


AMEBA_PICK_DISCLAIMER = "（※画像からAmazonの詳細・購入ページへ移動します）"
AMAZON_CATEGORY_ID = "AZ000001"  # Ameba Pick's fixed id for the Amazon "shop"
ASIN_RE = re.compile(r"amazon\.co\.jp/dp/([A-Z0-9]{10})")

# 2026-12-06: Amazon誘導(とfigure内の公式サイト誘導)をタップしたくなる「バッジ」の見た目にする。
# Ameba にはサイトCSSが効かないため、この色・形はすべてインラインstyleで埋め込む。
BADGE_IMAGE_STYLE = (
    "display:block;width:100%;box-sizing:border-box;text-align:center;"
    "background:linear-gradient(135deg,#FF9900,#E8590C);color:#fff;"
    "font-weight:700;font-size:0.95rem;padding:11px 0;border-radius:8px;"
    "text-decoration:none;box-shadow:0 3px 10px rgba(232,89,12,0.35);"
    "margin:0.7em 0 0.2em;letter-spacing:0.02em"
)
BADGE_TEXT_STYLE = (
    "display:inline-block;background:linear-gradient(135deg,#FF9900,#E8590C);"
    "color:#fff;font-weight:700;font-size:0.95rem;padding:10px 22px;"
    "border-radius:999px;text-decoration:none;box-shadow:0 3px 10px rgba(232,89,12,0.35);"
    "letter-spacing:0.02em"
)
BADGE_AMAZON_LABEL = "\U0001F6D2 Amazonで見る"
BADGE_OFFICIAL_LABEL = "\U0001F517 公式サイトで見る"


def convert_amazon_links_to_pick(page):
    """Ameba refuses to publish (see publish-time error) any entry whose body contains a plain
    amazon.co.jp link ("リンクを削除するかAmeba Pickリンクに差し替えて投稿を行ってください" — bare
    affiliate links aren't allowed). Discovered 2026-10-11 when both pending drafts failed to
    publish with that exact error.

    For a link that wraps a product image and has a real ASIN (.../dp/{ASIN}), rebuild it as
    Ameba's own "pickCreative" anchor instead of just stripping it: same image, same float
    layout, but `href=""` plus `data-df-item-id`/`data-item-id` attributes. Ameba's own
    front-end JS hydrates that on page view into a real tracked redirect (confirmed 2026-10-11:
    clicking one on the live page opened `https://www.amazon.co.jp/dp/<asin>?...&tag=amebablog_st1-22`,
    i.e. Ameba's shared Associates tag with per-press tracking — this is the only way a
    affiliate link survives Ameba's publish check). A small-print line is inserted right after
    the image to disclose that it's an Amazon link.

    Any other amazon.co.jp link (search-fallback `/s?k=`, or a plain text link with no ASIN,
    e.g. the "Amazonで見る →" caption credit or the summary table) can't be turned into a
    pickCreative card, so it's just unwrapped (kept as plain text) like before.

    Text-only links that DO carry an ASIN (the CTA block / text links that
    scripts/cvr_optimize.py adds after each product image) are rebuilt as Ameba Pick
    *text* links (`pickCreative` + `href=""` + data attributes) instead of being stripped.
    That is the same hydration mechanism as the image cards; verify one click on a live
    page after changing this.

    2026-12-06: every image card and "stand-alone" text CTA (a link that is the sole
    content of its own `<p>`, as opposed to a product-name link inside a summary table
    or an inline link in running prose) gets a visible button-style badge
    (BADGE_IMAGE_STYLE / BADGE_TEXT_STYLE) instead of plain colored text or a tiny gray
    disclaimer line — the plain-text/underline version didn't read as tappable. A
    `figure.photo` whose link points somewhere other than amazon.co.jp (the "Amazonに
    商品が無い場合は公式サイトへ" cases) gets the same badge treatment with a
    "公式サイトで見る" label instead, so every product figure gets a consistent,
    obviously-tappable call to action.
    """
    counts = page.evaluate(
        """({disclaimer, imgBadgeStyle, textBadgeStyle, amazonLabel, officialLabel}) => {
            const ed = window.CKEDITOR.instances['amebloeditor'];
            const doc = ed.document.$;
            let picked = 0, textPicked = 0, stripped = 0, officialBadged = 0;
            // 同じ商品(同じASIN)に対する目立つバッジは記事内で1個だけに抑える。
            // 画像の回り込み直後にcvr_optimizeのテキストリンクが付く記事では、
            // さらに手書きのCTA文まで重なって同じ商品のバッジが3連続することがあるため。
            const badgedAsins = new Set();

            function addDisclaimer(afterNode, parent) {
                const p = doc.createElement('p');
                p.setAttribute('style', 'font-size:0.7em;color:#999;margin:0.3em 0 0;text-align:center');
                p.textContent = disclaimer;
                if (!afterNode.nextSibling || afterNode.nextSibling.textContent !== disclaimer) {
                    parent.insertBefore(p, afterNode.nextSibling);
                }
            }

            function makeImageBadge(asin, label) {
                const badge = doc.createElement('a');
                badge.setAttribute('class', 'pickCreative');
                badge.setAttribute('data-df-item-id', asin);
                badge.setAttribute('data-item-id', 'AZ000001');
                badge.setAttribute('href', '');
                badge.setAttribute('target', '_blank');
                badge.setAttribute('rel', 'noopener');
                badge.setAttribute('style', imgBadgeStyle);
                badge.textContent = label;
                return badge;
            }

            doc.querySelectorAll('a[href*="amazon.co.jp"]').forEach(a => {
                const m = a.href.match(/amazon\\.co\\.jp\\/dp\\/([A-Z0-9]{10})/);
                const img = a.querySelector('img');
                if (m && img) {
                    a.setAttribute('class', 'pickCreative');
                    a.setAttribute('data-df-item-id', m[1]);
                    a.setAttribute('data-item-id', 'AZ000001');
                    a.setAttribute('href', '');
                    a.removeAttribute('data-cke-saved-href');
                    a.setAttribute('target', '_blank');
                    a.setAttribute('rel', 'noopener');
                    a.removeAttribute('sponsored');
                    const existing = a.style.cssText || '';
                    a.setAttribute('style', existing + ';display:block');
                    const fig = a.closest('figure');
                    // cvr-cta-block のカードは内側に既にバッジ付きCTAを持っている。
                    // また、同じ商品(同じASIN)のバッジを記事内で既に出した場合も、
                    // 2個目以降は目立たせず、従来どおりの小さな注記だけに留める。
                    if (!a.classList.contains('cvr-cta-link') && !badgedAsins.has(m[1])) {
                        const already = a.nextSibling && a.nextSibling.tagName === 'A' &&
                            a.nextSibling.getAttribute('data-df-item-id') === m[1];
                        let badge = already ? a.nextSibling : makeImageBadge(m[1], amazonLabel);
                        if (!already) a.parentNode.insertBefore(badge, a.nextSibling);
                        addDisclaimer(badge, a.parentNode);
                        badgedAsins.add(m[1]);
                    } else if (!a.classList.contains('cvr-cta-link')) {
                        // バッジの代わりに、従来どおりの小さな注記だけ付ける
                        // (この商品は既に別の場所でバッジ化されているため)。
                        addDisclaimer(a, a.parentNode);
                    } else {
                        badgedAsins.add(m[1]);
                    }
                    picked++;
                } else if (m) {
                    // ASIN付きのテキストリンク → Ameba Pickのテキストリンク形式
                    const cls = a.getAttribute('class') || '';
                    a.setAttribute('class', (cls ? cls + ' ' : '') + 'pickCreative');
                    a.setAttribute('data-df-item-id', m[1]);
                    a.setAttribute('data-item-id', 'AZ000001');
                    a.setAttribute('href', '');
                    a.removeAttribute('data-cke-saved-href');
                    a.setAttribute('target', '_blank');
                    a.setAttribute('rel', 'noopener');
                    a.removeAttribute('sponsored');
                    // 単独のCTA段落(段落の中身がこのリンクだけ)だけをバッジ化する。
                    // まとめ表のセルや、文中の一部としてのリンクはバッジにすると崩れるため素通しする。
                    // 同じ商品のバッジが既に別の場所にある場合は、2個目以降を目立たせない。
                    const parentP = a.parentElement;
                    const isStandaloneCta = parentP && parentP.tagName === 'P' &&
                        parentP.textContent.trim() === a.textContent.trim();
                    if (isStandaloneCta && !badgedAsins.has(m[1])) {
                        a.setAttribute('style', textBadgeStyle);
                        parentP.style.textAlign = 'center';
                        badgedAsins.add(m[1]);
                    }
                    textPicked++;
                } else {
                    // ASINの無いAmazonリンク(検索フォールバックの /s?k= など)は
                    // Amebaが生リンクを拒否するため必ず外す。figure の中だった場合は
                    // 「リンク無しfigure」として印を付け、下のASIN自動割当が
                    // 別商品のASINを誤って貼らないようにする(2026-11-14)。
                    const parent = a.parentNode;
                    if (parent) {
                        const fig = a.closest ? a.closest('figure') : null;
                        if (fig) fig.setAttribute('data-pick-skip', '1');
                        while (a.firstChild) parent.insertBefore(a.firstChild, a);
                        parent.removeChild(a);
                        stripped++;
                    }
                }
            });

            // Gather all ASINs from the document
            const allAsins = [];
            doc.querySelectorAll('a[href*="amazon.co.jp"]').forEach(a => {
                const m = a.href.match(/amazon\\.co\\.jp\\/dp\\/([A-Z0-9]{10})/);
                if (m && !allAsins.includes(m[1])) allAsins.push(m[1]);
            });

            // If there are ASINs and figures without links, attach ASINs to them
            if (allAsins.length > 0) {
                let asinIdx = 0;
                doc.querySelectorAll('figure.photo').forEach(fig => {
                    if (fig.getAttribute('data-pick-skip') === '1') return;
                    const img = fig.querySelector('img');
                    const existingA = fig.querySelector('a');
                    if (img && !existingA && asinIdx < allAsins.length) {
                        const asin = allAsins[asinIdx++];
                        const a = doc.createElement('a');
                        a.setAttribute('class', 'pickCreative');
                        a.setAttribute('data-df-item-id', asin);
                        a.setAttribute('data-item-id', 'AZ000001');
                        a.setAttribute('href', '');
                        a.setAttribute('target', '_blank');
                        a.setAttribute('style', 'display:block');

                        img.parentNode.insertBefore(a, img);
                        a.appendChild(img);

                        if (!badgedAsins.has(asin)) {
                            const badge = makeImageBadge(asin, amazonLabel);
                            fig.appendChild(badge);
                            addDisclaimer(badge, fig);
                            badgedAsins.add(asin);
                        } else {
                            const p = doc.createElement('p');
                            p.setAttribute('style', 'font-size:0.7em;color:#999;margin:0.3em 0 0;text-align:center');
                            p.textContent = disclaimer;
                            fig.appendChild(p);
                        }
                        picked++;
                    }
                });
            }

            // 商品がAmazonに無く、figure の画像が公式サイト等へ(amazon.co.jp以外へ)
            // リンクしているケースにも、同じ見た目のバッジを付けて一貫性を持たせる。
            doc.querySelectorAll('figure.photo').forEach(fig => {
                if (fig.getAttribute('data-pick-skip') === '1') return;
                const a = fig.querySelector('a');
                if (!a || a.hasAttribute('data-df-item-id')) return;
                if (!a.getAttribute('href') || a.href.includes('amazon.co.jp')) return;
                if (a.getAttribute('data-official-badged') === '1') return;
                if (!a.querySelector('img')) return;
                a.setAttribute('data-official-badged', '1');
                const badge = doc.createElement('a');
                badge.setAttribute('href', a.getAttribute('href'));
                badge.setAttribute('target', '_blank');
                badge.setAttribute('rel', a.getAttribute('rel') || 'noopener');
                badge.setAttribute('style', imgBadgeStyle);
                badge.textContent = officialLabel;
                a.parentNode.insertBefore(badge, a.nextSibling);
                officialBadged++;
            });

            ed.updateElement();
            return {picked, textPicked, stripped, officialBadged};
        }""",
        {
            "disclaimer": AMEBA_PICK_DISCLAIMER,
            "imgBadgeStyle": BADGE_IMAGE_STYLE,
            "textBadgeStyle": BADGE_TEXT_STYLE,
            "amazonLabel": BADGE_AMAZON_LABEL,
            "officialLabel": BADGE_OFFICIAL_LABEL,
        },
    )
    if counts["picked"]:
        print(f"Amazon画像リンクを{counts['picked']}件 Ameba Pick形式(バッジ付き)に変換しました。")
    if counts["textPicked"]:
        print(f"Amazonテキストリンクを{counts['textPicked']}件 Ameba Pick形式(テキスト)に変換しました。")
    if counts["stripped"]:
        print(f"ASIN無しのAmazonリンクを{counts['stripped']}件除去しました(Ameba Pick未対応)。")
    if counts["officialBadged"]:
        print(f"Amazon以外の商品リンクに{counts['officialBadged']}件バッジを追加しました。")


JS_ADMIN_ROWS = """() => {
    const out = [];
    for (const link of document.querySelectorAll('a[href*="srventryupdateinput.do"]')) {
        const m = (link.href || '').match(/[?&]id=(\\d+)/);
        if (!m) continue;
        const column = link.closest('.entry-column');
        const title = (column?.querySelector('h2 a')?.innerText || '').trim();
        if (!title) continue;
        const status = (column?.innerText || '').includes('下書き') ? 'draft' : 'published';
        out.push({id: m[1], title, status});
    }
    return out;
}"""


def admin_month_urls():
    """管理画面の月別一覧URL。既定(当月)に加えて当年と前年の全月を走査する。"""
    import datetime
    year = datetime.date.today().year
    return [ADMIN_LIST_URL] + [
        f"{ADMIN_LIST_URL}?entry_ym={yy}{mm:02d}"
        for yy in (year, year - 1) for mm in range(1, 13)
    ]


def iter_admin_rows(page, stop_when=None):
    """管理画面の全月・全ページを読み取り専用で走査し、記事行を yield する。

    `stop_when(rows_on_page)` が真を返したら即座に終了する(投稿後の検証では
    最初の一致で十分で、全月を巡回する無駄を避けるため)。
    """
    for base in admin_month_urls():
        url = base
        for _ in range(20):  # 1月あたりのページ上限(安全装置)
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(1200)
                if "blog.ameba.jp/ucs/entry" not in page.url:
                    print("[warn] Ameba記事一覧を開けません(ログイン切れの可能性)。")
                    return
                rows = page.evaluate(JS_ADMIN_ROWS)
            except Exception as e:  # noqa: BLE001
                print(f"[warn] Ameba記事一覧の確認に失敗: {e}")
                return
            yield from rows
            if stop_when and stop_when(rows):
                return
            try:
                href = page.locator('a:has-text("次へ")').first.get_attribute("href", timeout=2000)
            except Exception:  # noqa: BLE001
                href = None
            if not href:
                break
            url = href if href.startswith("http") else "https://blog.ameba.jp" + href


def find_admin_entries_by_title(page, title):
    """管理画面の記事一覧から、タイトルが完全一致する記事を読み取り専用で探す。

    2026-11-24 の重複投稿事故の対策。投稿ボタン押下後のポップアップ有無は
    成功判定に使えない（出ないことがある／「カバーなしで投稿する」が実は
    投稿処理そのもので、リトライすると同名記事が増える）ため、投稿後は
    この一覧で記事が実際に作られたかを確認する。
    """
    wanted = (title or "").strip()
    if not wanted:
        return []
    wanted_rows = []
    for r in iter_admin_rows(page, stop_when=lambda rows: any(x["title"] == wanted for x in rows)):
        if r["title"] == wanted:
            wanted_rows.append({"entry_id": r["id"], "title": r["title"], "status": r["status"]})
    return wanted_rows


def click_submit_and_check(page, ctx, publish, title=None):
    """投稿ボタンを **一度だけ** 押し、記事一覧で結果を検証する。

    2026-11-24 修正前は「カバーなしで投稿する」を単なるモーダル.close()とみなし、
    投稿ボタンを最大4回リトライしていた。実際にはそのボタンが投稿そのもので、
    同名記事が複数作成されていた。また確認ポップアップ(srventryupdateend.do)が
    出ない場合を失敗と誤判定していた。以降:

      - 投稿ボタンは1回のみ。モーダルは閉じても **再クリックしない**。
      - 「カバーなしで投稿する」は投稿処理として扱う。
      - 成否はポップアップではなく管理画面の記事一覧でタイトル一致を確認する。
      - 取得した entry_id を呼び出し元へ返し、0番地を報告しないようにする。
    """
    flg = "0" if publish else "1"
    label = "投稿する" if publish else "下書き保存"
    sel = f'button.js-submitButton[publishflg="{flg}"]'
    btn = page.wait_for_selector(sel, timeout=20000)
    btn.scroll_into_view_if_needed()
    page.wait_for_timeout(500)

    # 1回だけ押す。ポップアップが開かなくても成功していることがあるので、
    # expect_page の成否はここでは成否判定に使わない。
    popup = None
    try:
        with ctx.expect_page(timeout=8000) as pinfo:
            btn.click(timeout=10000)
        popup = pinfo.value
    except Exception:
        pass

    # 「カバーなしで投稿する」はモーダルを閉じるためのボタンではなく投稿ボタン本身。
    # ここで押したら投稿済みなので、絶対に 投稿する を再クリックしない。
    try:
        b = page.get_by_role("button", name="カバーなしで投稿する")
        if b.is_visible(timeout=1500):
            b.click(timeout=5000)
            print("「カバーなしで投稿する」を押しました(投稿処理として扱い、再クリックしません)。")
    except Exception:
        pass

    # それ以外のモーダルは閉じるだけ。閉じた後に 投稿する を押し直すと重複する。
    for text in ("復元しない", "閉じる"):
        try:
            b = page.get_by_role("button", name=text)
            if b.is_visible(timeout=1000):
                b.click(timeout=3000)
                print(f"モーダルを「{text}」で閉じました(投稿ボタンは再クリックしません)。")
        except Exception:
            pass

    page.wait_for_timeout(4000)

    if popup is not None:
        try:
            popup.wait_for_load_state("domcontentloaded", timeout=30000)
            popup.wait_for_timeout(1500)
            popup_text = popup.inner_text("body")
        except Exception as e:  # noqa: BLE001
            print(f"[warn] 確認ポップアップの読み込みに失敗: {e}")
            popup_text = ""
        finally:
            try:
                popup.close()
            except Exception:
                pass
        if "できませんでした" in popup_text or "エラー" in popup_text:
            print("公開エラー:", popup_text[:300])
            return {"ok": False, "reason": "ameba rejected the post", "entry_id": None}

    entries = find_admin_entries_by_title(page, title)
    if not entries:
        print(f"[error] {label} 押下後、記事一覧にタイトル「{title}」が見つかりません。"
              "再投稿せず、手動で状態を確認してください。")
        return {"ok": False, "reason": "not found in admin list", "entry_id": None}
    # 同名が既存する場合は id 最大(最新)を今回の記事として報告する。
    entry_id = max(int(e["entry_id"]) for e in entries)
    print(f"{label} を押しました。記事一覧で確認しました (entry_id={entry_id})。")
    return {"ok": True, "entry_id": entry_id}


def _dump_delete_diagnostics(page, entry_id, stage):
    """Best-effort screenshot + visible-element dump for debugging a failed delete_entry() step.
    Returns the screenshot path (or None if even that failed) — never raises itself."""
    try:
        path = os.path.join(BASE, "data", f"ameba_delete_fail_{entry_id}_{stage}.png")
        page.screenshot(path=path, full_page=True)
    except Exception:  # noqa: BLE001
        path = None
    try:
        texts = page.evaluate(
            "() => Array.from(document.querySelectorAll('button, a, [role=menuitem]'))"
            ".map(e => (e.innerText || e.getAttribute('aria-label') || '').trim()).filter(Boolean).slice(0, 80)"
        )
        print(f"  [debug] ameba entry {entry_id} @ {stage}: url={page.url}", flush=True)
        print(f"  [debug] visible button/link texts: {texts}", flush=True)
    except Exception:  # noqa: BLE001
        pass
    return path


def delete_entry(entry_id, expected_title):
    """Delete a PUBLISHED Ameba entry, via the article LIST page (srventrylist.do) — NOT the
    per-entry edit page (an earlier version of this function guessed the delete control lived
    there; it doesn't). Confirmed 2026-10-16 by reading the real DOM: each row in the list has
    an actions block

        <li class="action"><a href=".../srventryupdateinput.do?id={id}" class="process">編集</a></li>
        <li class="action"><button onclick="copyEntry(this,{id});..." class="process">複製</button></li>
        <li class="action"><button class="process" data-remove-article-button data-entry-id="{id}">削除</button></li>

    so the delete control is selected directly and unambiguously by
    `button[data-remove-article-button][data-entry-id="{id}"]` — no text/position guessing
    needed. The row's own `<h2><a>` holds the article title, which is checked against
    `expected_title` BEFORE anything is clicked (raises, rather than returning a falsy value, on
    any mismatch or missing element). What happens after the click (native confirm() vs. a
    custom modal) was NOT observed before this was first run live, so both are handled: a native
    dialog is auto-accepted (and logged) by the page.on("dialog", ...) handler registered below,
    and dismiss_dialogs() mops up any custom <dialog> that might appear instead.
    """
    with sync_playwright() as p:
        ctx = open_browser(p)
        page = ctx.new_page()
        page.on("dialog", lambda d: (print(f"  [debug] native dialog: {d.message}", flush=True), d.accept()))

        list_url = "https://blog.ameba.jp/ucs/entry/srventrylist.do"
        page.goto(list_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(4000)
        if "blog.ameba.jp/ucs/entry" not in page.url:
            ctx.close()
            raise RuntimeError(f"ameba entry {entry_id}: 記事一覧を開けません(ログイン切れの可能性): {page.url}")
        dismiss_dialogs(page)

        row = page.evaluate(
            """(id) => {
                const editLink = Array.from(document.querySelectorAll('a[href*="srventryupdateinput.do"]'))
                    .find(a => a.href.includes('id=' + id));
                if (!editLink) return {found: false};
                const entryDiv = editLink.closest('.entry-column')?.querySelector('.entry');
                const titleLink = entryDiv?.querySelector('h2 a');
                const delBtn = editLink.closest('li.entry-item')
                    ?.querySelector('button[data-remove-article-button][data-entry-id="' + id + '"]');
                return {found: true, title: (titleLink?.innerText || '').trim(), hasDeleteButton: !!delBtn};
            }""",
            entry_id,
        )
        if not row.get("found"):
            shot = _dump_delete_diagnostics(page, entry_id, "row-not-found")
            ctx.close()
            raise RuntimeError(
                f"ameba entry {entry_id}: 記事一覧にこの記事の行が見つかりません"
                f"(表示範囲外の月の可能性があります。スクリーンショット: {shot})")
        actual_title = row.get("title", "")
        if actual_title != expected_title.strip():
            shot = _dump_delete_diagnostics(page, entry_id, "title-mismatch")
            ctx.close()
            raise RuntimeError(
                f"ameba entry {entry_id}: 一覧のタイトル「{actual_title}」が期待値「{expected_title}」と"
                f"一致しないため中止(スクリーンショット: {shot})")
        if not row.get("hasDeleteButton"):
            shot = _dump_delete_diagnostics(page, entry_id, "no-delete-button")
            ctx.close()
            raise RuntimeError(f"ameba entry {entry_id}: 「削除」ボタンが見つかりません(削除操作を中止、"
                                f"スクリーンショット: {shot})")

        # Title confirmed correct — screenshot right before the destructive click, so a wrong
        # outcome is diagnosable even though everything checked out beforehand.
        _dump_delete_diagnostics(page, entry_id, "pre-delete-click")

        delete_btn = page.locator(f'button[data-remove-article-button][data-entry-id="{entry_id}"]')
        delete_btn.scroll_into_view_if_needed()
        page.wait_for_timeout(500)
        delete_btn.click(timeout=10000)
        page.wait_for_timeout(1500)
        # Unknown post-click flow: could be a native confirm() (auto-accepted above), a custom
        # <dialog>, or an immediate delete with no confirmation at all. Screenshot now, before
        # touching anything else, so whichever it was is visible in the diagnostics.
        _dump_delete_diagnostics(page, entry_id, "immediately-after-click")

        # Confirmed 2026-10-16 (screenshot): a custom (non-<dialog>) overlay "記事を削除します
        # か？ / 削除してしまうと復元できなくなります" with キャンセル/削除する buttons. It is
        # NOT a <dialog open> element, so dismiss_dialogs() (which only looks for that) finds and
        # clicks nothing here — confirmed by an earlier run where the modal was still open,
        # untouched, after dismiss_dialogs() ran. Click 削除する specifically and deliberately;
        # never dismiss_dialogs() here, since clicking "any visible button" in this particular
        # modal could just as easily hit キャンセル as 削除する.
        confirm_btn = page.get_by_role("button", name="削除する")
        try:
            confirm_btn.wait_for(state="visible", timeout=8000)
            confirm_btn.click(timeout=5000)
            page.wait_for_timeout(2000)
        except Exception as e:  # noqa: BLE001
            shot = _dump_delete_diagnostics(page, entry_id, "no-confirm-button")
            ctx.close()
            raise RuntimeError(
                f"ameba entry {entry_id}: 確認ダイアログの「削除する」ボタンが見つかりません"
                f"(削除は未実行。スクリーンショット: {shot}): {e}") from e

        dismiss_dialogs(page)  # mop up any unrelated announcement dialog that might follow
        page.wait_for_timeout(2000)
        _dump_delete_diagnostics(page, entry_id, "post-click-settled")
        ctx.close()

    public_url = f"https://ameblo.jp/sfd0501/entry-{entry_id}.html"
    try:
        req = urllib.request.Request(public_url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        urllib.request.urlopen(req, timeout=15)
        raise RuntimeError(f"ameba entry {entry_id}: 削除操作後も公開URLが200を返します({public_url})。"
                            "削除できていない可能性が高いため、成功として扱わないでください。")
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise RuntimeError(f"ameba entry {entry_id}: 削除後の確認で想定外のHTTP {e.code}: {public_url}") from e
    # 404 confirmed — deletion verified.


def _fill_and_submit(page, ctx, slug, publish, expect_title=None, expect_entry_id=None, cvr=True):
    """共通処理: タイトル入力 → 本文setData → Amazonリンクのpick変換 → 投稿。
    新規投稿(srventryinsertinput.do)と既存記事の更新(srventryupdateinput.do)の
    どちらでも、ページ遷移後にCKEditorインスタンスが準備できていれば同じ流れで使える。

    2026-10-23の事故を受けた安全策: 既存記事の更新(expect_entry_id指定時)では、
    投稿ボタンを押す直前に「タイトル欄」「隠しentry_id」「本文の長さ」を再読込し、
    こちらが設定した値のままかを確認してから初めて投稿する。Amebaのエディタには
    同じブラウザプロファイル内の別記事の未保存下書きを静かに復元する挙動があり
    (2026-10-23実測: 無関係な記事の下書きで上書きされ、新規エントリが作られた)、
    この確認が無いと気づかないまま誤った内容を投稿してしまう。
    """
    dismiss_dialogs(page)

    title_box = page.wait_for_selector('input[name="entry_title"]', timeout=30000)
    if title_box is None:
        print("タイトル欄が見つかりません。")
        if "/login" in page.url:
            print("ログインされていません。")
        ctx.close()
        sys.exit(1)

    if expect_title is not None:
        actual_title = page.input_value('input[name="entry_title"]')
        if actual_title.strip() != expect_title.strip():
            print(f"[error] 既存記事のタイトルが一致しません。期待値「{expect_title}」"
                  f" / 実際「{actual_title}」。誤った記事を更新する事故を避けるため中止します。")
            ctx.close()
            sys.exit(1)

    with open(os.path.join(POSTS, f"{slug}.md"), encoding="utf-8-sig") as f:
        meta, _ = parse_front_matter(f.read())
    title = meta.get("title", slug)
    page.fill('input[name="entry_title"]', title)
    print(f"タイトル入力: {title}")

    body = render_body_html(slug, cvr=cvr)
    print(f"本文HTML: {len(body)} chars")
    page.wait_for_function(
        "window.CKEDITOR && window.CKEDITOR.instances && window.CKEDITOR.instances['amebloeditor']",
        timeout=60000,
    )
    # setData は既存本文を含めて丸ごと置き換える(CKEditorの仕様)
    page.evaluate("(html) => window.CKEDITOR.instances['amebloeditor'].setData(html)", body)
    page.wait_for_timeout(2500)
    convert_amazon_links_to_pick(page)

    # 初期化モーダルが邪魔になった場合に備えて閉じる
    try:
        page.click("#js-initializing-modal", timeout=1000)
    except Exception:
        pass
    dismiss_dialogs(page)

    # --- 投稿直前の最終確認(2026-10-23の事故対策) ---
    final_title = page.input_value('input[name="entry_title"]')
    final_body_len = page.evaluate(
        "() => window.CKEDITOR.instances['amebloeditor'].getData().length"
    )
    if final_title.strip() != title.strip():
        print(f"[abort] 投稿直前にタイトルが変化していました。期待値「{title}」/ 実際「{final_title}」。"
              "別記事の下書きが復元された可能性があるため投稿を中止します。")
        page.screenshot(path=os.path.join(BASE, "data", "ameba_fail.png"), full_page=True)
        ctx.close()
        sys.exit(1)
    if final_body_len < len(body) * 0.5 or final_body_len > len(body) * 1.5:
        print(f"[abort] 投稿直前に本文の長さが大きく変化していました(設定時 {len(body)} 文字 "
              f"→ 投稿直前 {final_body_len} 文字)。意図しない内容で投稿する事故を避けるため中止します。")
        page.screenshot(path=os.path.join(BASE, "data", "ameba_fail.png"), full_page=True)
        ctx.close()
        sys.exit(1)
    if expect_entry_id is not None:
        try:
            actual_entry_id = page.input_value('input[name="entry_id"]')
        except Exception:
            actual_entry_id = None
        if actual_entry_id != str(expect_entry_id):
            print(f"[abort] 投稿直前の隠しentry_idが期待値と異なります。期待値「{expect_entry_id}」/ "
                  f"実際「{actual_entry_id}」。新規記事として投稿されてしまう(重複作成)事故を避けるため中止します。")
            page.screenshot(path=os.path.join(BASE, "data", "ameba_fail.png"), full_page=True)
            ctx.close()
            sys.exit(1)

    result = click_submit_and_check(page, ctx, publish, title=title)
    if not result["ok"]:
        page.screenshot(path=os.path.join(BASE, "data", "ameba_fail.png"), full_page=True)
        ctx.close()
        sys.exit(1)

    print("URL:", page.url[:160])
    if expect_entry_id is not None:
        # 更新フロー: 投稿後のページで entry_id 欄を読み直しても、遷移先(一覧ページ)に
        # 残った無関係な値を拾うことがあるため信用しない(2026-10-23実測)。
        # 更新対象は expect_entry_id で確定しているので、そのまま報告する。
        eid = expect_entry_id
    else:
        # 一覧で実在を確認できた id を報告する。フォームの隠し entry_id は
        # 投稿後に 0 や無関係な値を残すことがある(2026-11-24実測)ため使わない。
        eid = result["entry_id"]
    print(f"entry_id={eid}")
    if eid:
        print(f"公開URL: https://ameblo.jp/sfd0501/entry-{eid}.html")


def fill_editor_and_submit(slug, publish, cvr=True, allow_duplicate=False):
    with open(os.path.join(POSTS, f"{slug}.md"), encoding="utf-8-sig") as f:
        meta, _ = parse_front_matter(f.read())
    title = meta.get("title", slug)

    with sync_playwright() as p:
        ctx = open_browser(p)
        page = ctx.new_page()
        page.on("dialog", lambda d: d.accept())

        # 新規投稿の前に同名記事が無いか確認する(2026-11-24の重複事故対策)。
        page.goto(ADMIN_LIST_URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2500)
        if "blog.ameba.jp/ucs/entry" not in page.url:
            print("ログインされていません。`python scripts/post-to-ameba.py --login` を実行してください。")
            ctx.close()
            sys.exit(1)
        existing = find_admin_entries_by_title(page, title)
        if existing and publish and not allow_duplicate:
            ids = ", ".join(e["entry_id"] for e in existing)
            print(f"[abort] 記事一覧に同名タイトル「{title}」が既にあります (entry_id: {ids})。"
                  "重複投稿を避けるため中止します。既存記事を更新する場合は --update-entry、"
                  "明示的に重複を作る場合のみ --allow-duplicate を使ってください。")
            ctx.close()
            sys.exit(1)
        if existing:
            print(f"[info] 同名タイトル既存: {len(existing)}件"
                  f" ({', '.join(e['entry_id'] for e in existing)})")

        print(f"Amebaエディタを開いています: {EDITOR_URL}")
        page.goto(EDITOR_URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(4000)
        if "blog.ameba.jp/ucs/entry" not in page.url:
            print("ログインされていません。`python scripts/post-to-ameba.py --login` を実行してください。")
            ctx.close()
            sys.exit(1)

        _fill_and_submit(page, ctx, slug, publish, cvr=cvr)
        ctx.close()


def update_existing_entry(entry_id, slug, expect_title, cvr=True):
    """既存の公開済みAmeba記事(entry_id)を、記事のレンダリング結果で上書きして再公開する。

    2026-10-23: Amazonアフィリエイトリンクのタグをameba-img-sub-22に書き換えるため追加。
    新規投稿用のURL(srventryinsertinput.do)ではなく、既存記事の編集URL
    (srventryupdateinput.do?id=...)を直接開く。CKEditorのsetData()は既存本文を
    丸ごと置き換えるため、noteのような「全選択→削除」の前処理は不要。
    """
    update_url = f"https://blog.ameba.jp/ucs/entry/srventryupdateinput.do?id={entry_id}"
    with sync_playwright() as p:
        ctx = open_browser(p)
        page = ctx.new_page()
        page.on("dialog", lambda d: d.accept())

        print(f"Amebaエディタ(既存記事)を開いています: {update_url}")
        page.goto(update_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(4000)
        if "blog.ameba.jp/ucs/entry" not in page.url:
            print("ログインされていません。`python scripts/post-to-ameba.py --login` を実行してください。")
            ctx.close()
            sys.exit(1)

        _fill_and_submit(page, ctx, slug, True, expect_title=expect_title, expect_entry_id=entry_id, cvr=cvr)
        ctx.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--slug", help="Article slug")
    parser.add_argument("--login", action="store_true", help="Login only")
    parser.add_argument("--publish", action="store_true", help="Publish directly")
    parser.add_argument("--save", action="store_true", help="Save as draft")
    parser.add_argument("--delete-entry", help="削除する公開済み記事の entry_id")
    parser.add_argument("--expect-title", help="--delete-entry/--update-entry 使用時、操作前に照合するタイトル(必須・誤操作防止。空タイトルは --expect-title '' で指定)")
    parser.add_argument("--update-entry", help="既存記事(entry_id)を本文で上書きして再公開する")
    parser.add_argument("--no-cvr", action="store_true",
                        help="コンバージョン率改善プランA (CTA/テキストリンクの自動挿入) を適用しない")
    parser.add_argument("--allow-duplicate", action="store_true",
                        help="同名タイトルが既に存在しても新規投稿する(通常は重複事故防止のため中止)")
    args = parser.parse_args()

    cvr = not args.no_cvr

    os.makedirs(PROFILE, exist_ok=True)

    if args.delete_entry:
        if args.expect_title is None:
            print("Error: --delete-entry には --expect-title が必須です(誤削除防止のため。空タイトルの場合は --expect-title '' )")
            sys.exit(1)
        delete_entry(args.delete_entry, args.expect_title)
        print(f"DELETED: {args.delete_entry}")
        return

    if args.update_entry:
        if args.expect_title is None:
            print("Error: --update-entry には --expect-title が必須です(誤更新防止のため)")
            sys.exit(1)
        if not args.slug:
            print("Error: --slug <slug> is required.")
            sys.exit(1)
        update_existing_entry(args.update_entry, args.slug, args.expect_title, cvr=cvr)
        return

    with sync_playwright() as p:
        if args.login:
            do_login(p)
            return
        if not args.slug:
            print("Error: --slug <slug> is required.")
            sys.exit(1)
        if not os.path.exists(os.path.join(POSTS, f"{args.slug}.md")):
            print(f"Error: Post file not found: {os.path.join(POSTS, args.slug + '.md')}")
            sys.exit(1)
    fill_editor_and_submit(args.slug, args.publish, cvr=cvr, allow_duplicate=args.allow_duplicate)


if __name__ == "__main__":
    main()