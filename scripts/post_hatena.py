"""Post a blog entry to Hatena Blog using Python (cross-platform alternative to post-to-hatena.sh)."""

from __future__ import annotations

import sys
import os
import re
from pathlib import Path
import xml.etree.ElementTree as ET

# Import hatena_api helpers
sys.path.append(str(Path(__file__).parent))
from hatena_api import load_env, request
from hatena_banner import inline_banners
from hatena_figures import inline_figures


def extract_post_content(html_path: Path) -> str:
    text = html_path.read_text(encoding="utf-8")
    start_marker = '<div class="post-content md-content">'
    idx = text.find(start_marker)
    if idx == -1:
        raise ValueError(f"Start marker not found in {html_path}")
    
    content = text[idx + len(start_marker):]
    # Track div nesting to find matching closing div
    depth = 1
    i = 0
    res = []
    while i < len(content) and depth > 0:
        if content.startswith("<div", i):
            depth += 1
            res.append("<div")
            i += 4
        elif content.startswith("</div>", i):
            depth -= 1
            if depth == 0:
                break
            res.append("</div>")
            i += 6
        else:
            res.append(content[i])
            i += 1
            
    body_html = "".join(res)
    
    # Rewrite root-relative links/src to absolute
    site_origin = "https://kingsworksub-jpg.github.io"
    body_html = re.sub(r'(src|href)=["\']/(?![/])', rf'\1="{site_origin}/', body_html)
    
    # Apply banner and figure processing
    body_html = inline_banners(body_html)
    body_html = inline_figures(body_html)
    
    return body_html


def main():
    if len(sys.argv) < 3:
        print("Usage: python post_hatena.py <slug> <title> [draft/publish]")
        sys.exit(1)
        
    slug = sys.argv[1]
    title = sys.argv[2]
    mode = sys.argv[3] if len(sys.argv) > 3 else "publish"
    
    html_path = Path("public") / "posts" / slug / "index.html"
    if not html_path.exists():
        print(f"Error: {html_path} does not exist. Run 'hugo' first.")
        sys.exit(1)
        
    body_html = extract_post_content(html_path)
    
    env = load_env()
    user = env["HATENA_ID"]
    domain = env["HATENA_BLOG_DOMAIN"]
    key = env["HATENA_API_KEY"]
    
    endpoint = f"https://blog.hatena.ne.jp/{user}/{domain}/atom/entry"
    draft_flag = "yes" if mode == "draft" else "no"
    
    entry_xml = f'''<?xml version="1.0" encoding="utf-8"?>
<entry xmlns="http://www.w3.org/2005/Atom" xmlns:app="http://www.w3.org/2007/app">
  <title>{title}</title>
  <author><name>{user}</name></author>
  <content type="text/html"><![CDATA[{body_html}]]></content>
  <app:control><app:draft>{draft_flag}</app:draft></app:control>
</entry>'''

    print(f"Posting '{title}' to Hatena ({domain})...")
    status, response_bytes = request(endpoint, user, key, method="POST", body=entry_xml.encode("utf-8"))
    print(f"HTTP status: {status}")
    
    response_str = response_bytes.decode("utf-8")
    if status != 201:
        print("Post failed:", response_str)
        sys.exit(1)
        
    print("Posted successfully!")


if __name__ == "__main__":
    main()
