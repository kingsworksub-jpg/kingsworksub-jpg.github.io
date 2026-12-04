# -*- coding: utf-8 -*-
"""公開済みのAmebaブログ記事をまとめて再同期し、Amazonリンクを
Ameba Pick形式(バッジ/画像カード)に揃え直す。

背景: `post-to-ameba.py` の `convert_amazon_links_to_pick()` は投稿・更新の都度
本文中のAmazonリンクをAmeba Pickの `pickCreative` アンカーに変換するが、この
ロジックは2026-10-11の実装開始以降、2026-11-05・11-14と複数回バグ修正・機能追加
(画像カード化、ASIN付きテキストリンクのPick化、figureへの自動ASIN割当、
CKEditorの`data-cke-saved-href`除去 等)されてきた。そのため、古い時点のロジックで
投稿・更新された記事は、現行ロジックなら綺麗なバッジになるはずの箇所が
生リンクのまま/変換漏れのまま残っている可能性がある。

このスクリプトは `scripts/post-platforms.json` に記録された全Ameba記事
(`ameba_entry` を持つもの)について、`post-to-ameba.py` の
`update_existing_entry()` を呼び、現在のMarkdown本文を現行の変換ロジックで
レンダリングし直してそのまま再公開する(本文・タイトルの変更はしない。
Amazonリンクの形式だけが現行ロジック基準に揃う)。

**このスクリプトは Playwright + Ameba へのログイン済みプロファイル
(data/ameba_user_data/) が必要で、ローカルのWindows環境
(C:\\Users\\norio\\my-github-blog) でのみ実行できる。**

使い方:
    python scripts/resync-ameba-pick-links.py --list              # 対象一覧を表示するだけ
    python scripts/resync-ameba-pick-links.py --apply              # 全件再同期
    python scripts/resync-ameba-pick-links.py --apply --only <slug1> <slug2>
    python scripts/resync-ameba-pick-links.py --apply --skip <slug1>   # 一部を除外して再同期
    python scripts/resync-ameba-pick-links.py --apply --sleep 20   # 1件ごとの待機秒数(既定15秒)
"""
import argparse
import json
import os
import subprocess
import sys
import time

BASE = r"C:\Users\norio\my-github-blog"
PLATFORMS_JSON = os.path.join(BASE, "scripts", "post-platforms.json")
POST_TO_AMEBA = os.path.join(BASE, "scripts", "post-to-ameba.py")


def load_targets():
    with open(PLATFORMS_JSON, encoding="utf-8") as f:
        data = json.load(f)
    targets = []
    for slug, info in data.items():
        entry_id = info.get("ameba_entry")
        if not entry_id:
            continue
        title = info.get("title")
        if not title:
            # post-platforms.json に title が無い場合はMarkdownのfront matterから読む。
            md_path = os.path.join(BASE, "content", "posts", f"{slug}.md")
            try:
                with open(md_path, encoding="utf-8-sig") as mf:
                    text = mf.read()
                if text.startswith("---"):
                    end = text.find("\n---", 3)
                    for line in text[3:end].split("\n"):
                        line = line.strip()
                        if line.startswith("title:"):
                            title = line.split(":", 1)[1].strip().strip('"').strip("'")
                            break
            except OSError:
                pass
        targets.append({"slug": slug, "entry_id": entry_id, "title": title or slug})
    targets.sort(key=lambda t: t["slug"])
    return targets


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="対象一覧を表示するだけ(何も更新しない)")
    ap.add_argument("--apply", action="store_true", help="実際に再同期を実行する")
    ap.add_argument("--only", nargs="*", help="このslugだけを対象にする")
    ap.add_argument("--skip", nargs="*", default=[], help="このslugを対象から除外する")
    ap.add_argument("--no-cvr", action="store_true", help="CVR最適化(CTA/テキストリンク挿入)を無効化")
    ap.add_argument("--sleep", type=float, default=15.0, help="1件ごとの待機秒数(既定15秒)")
    args = ap.parse_args()

    targets = load_targets()
    if args.only:
        only = set(args.only)
        targets = [t for t in targets if t["slug"] in only]
    if args.skip:
        skip = set(args.skip)
        targets = [t for t in targets if t["slug"] not in skip]

    print(f"対象: {len(targets)}件")
    for t in targets:
        print(f"  {t['slug']:<45} entry_id={t['entry_id']} title={t['title']}")

    if args.list or not args.apply:
        if not args.apply:
            print("\n(--apply を付けていないため何も更新していません。上の一覧を確認してから --apply を付けて再実行してください)")
        return

    # post-to-ameba.py をサブプロセスとして呼ぶ(同じプロセス内でPlaywrightの
    # sync_playwright() を複数回ネストしないため。1件ごとにブラウザを開き直す)。
    ok, failed = [], []
    for i, t in enumerate(targets, 1):
        print(f"\n[{i}/{len(targets)}] {t['slug']} (entry_id={t['entry_id']}) を再同期します…")
        cmd = [
            sys.executable, POST_TO_AMEBA,
            "--update-entry", str(t["entry_id"]),
            "--slug", t["slug"],
            "--expect-title", t["title"],
        ]
        if args.no_cvr:
            cmd.append("--no-cvr")
        result = subprocess.run(cmd, cwd=BASE)
        if result.returncode == 0:
            ok.append(t["slug"])
        else:
            print(f"  -> 失敗(exit={result.returncode}): {t['slug']}")
            failed.append(t["slug"])
        if i < len(targets):
            time.sleep(args.sleep)

    print(f"\n完了: 成功 {len(ok)}件 / 失敗 {len(failed)}件")
    if failed:
        print("失敗したslug:", ", ".join(failed))


if __name__ == "__main__":
    main()
