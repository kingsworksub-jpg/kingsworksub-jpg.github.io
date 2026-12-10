# -*- coding: utf-8 -*-
"""Re-sync published Hatena entries so Amazon links render as badges and images load.

For each entry in the AtomPub collection:
  * inline-style Amazon CTA links (hatena_badges.inline_badges)
  * rewrite root-relative src/href to absolute URLs (fixes the old LMMS images)
and PUT the entry back unchanged otherwise (same title, same draft state).

    python fix-hatena-design.py                 # dry run: report what would change
    python fix-hatena-design.py --apply         # update every changed entry
    python fix-hatena-design.py --apply --only ENTRY_ID
    python fix-hatena-design.py --apply --limit 5

Originals of changed entries are written to
$TMP/opencode/hatena_backup/<entry_id>.html before the PUT, so a bad run can be reverted.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).parent))
from hatena_badges import inline_badges  # noqa: E402
from hatena_api import load_env, request, list_entries  # noqa: E402

BACKUP_DIR = Path(os.environ.get("TMP", r"C:\Users\norio\AppData\Local\Temp")) / "opencode" / "hatena_backup"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--only", help="entry id (last part of the edit URL) to update")
    ap.add_argument("--limit", type=int, help="stop after N changed entries")
    args = ap.parse_args()

    env = load_env()
    user, domain, key = env["HATENA_ID"], env["HATENA_BLOG_DOMAIN"], env["HATENA_API_KEY"]
    base = f"https://blog.hatena.ne.jp/{user}/{domain}/atom/entry"

    total = changed = failed = 0
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    for e in list_entries(base, user, key):
        total += 1
        eid = e["edit"].rsplit("/", 1)[-1]
        if args.only and eid != args.only:
            continue
        if e["type"] != "text/html" or not e["html"]:
            print(f"skip  (type={e['type']}): {e['title'][:40]}")
            continue
        new = inline_badges(e["html"])
        if new == e["html"]:
            continue
        pills = new.count('font-size:0.9rem;line-height:1.5')
        smalls = new.count('font-size:0.7rem')
        fixed_rel = len(re.findall(r'\b(?:src|href)="/(?!/)', e["html"])) - len(
            re.findall(r'\b(?:src|href)="/(?!/)', new))
        if not args.apply:
            print(f"WOULD update pills={pills} small={smalls} rel={fixed_rel}: {e['title'][:44]} [{eid}]")
            changed += 1
            if args.limit and changed >= args.limit:
                break
            continue

        (BACKUP_DIR / f"{eid}.html").write_text(e["html"], encoding="utf-8")
        xml = ('<?xml version="1.0" encoding="utf-8"?>\n'
               '<entry xmlns="http://www.w3.org/2005/Atom" xmlns:app="http://www.w3.org/2007/app">\n'
               f'  <title>{escape(e["title"])}</title>\n'
               f'  <author><name>{escape(user)}</name></author>\n'
               f'  <content type="text/html"><![CDATA[{new}]]></content>\n'
               f'  <updated>{datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}</updated>\n'
               f'  <app:control><app:draft>{"yes" if e["draft"] else "no"}</app:draft></app:control>\n'
               '</entry>\n')
        try:
            status, _ = request(e["edit"], user, key, "PUT", xml.encode("utf-8"))
            print(f"UPDATED {status}: pills={pills} small={smalls} rel={fixed_rel}: {e['title'][:44]} -> {e['url']}")
            changed += 1
        except Exception as ex:
            print(f"FAILED: {e['title'][:40]}: {ex}", file=sys.stderr)
            failed += 1
        if args.limit and changed >= args.limit:
            break
        time.sleep(1.0)
    print(f"\nentries seen: {total}, {'updated' if args.apply else 'would update'}: {changed}, failed: {failed}")
    if changed and not args.apply:
        print(f"backup dir (on --apply): {BACKUP_DIR}")


if __name__ == "__main__":
    main()
