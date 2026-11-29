# -*- coding: utf-8 -*-
import sys, os, pathlib, re
sys.path.append(r"C:\Users\norio\my-github-blog\scripts")
import importlib.util

spec = importlib.util.spec_from_file_location("og_image_generator", r"C:\Users\norio\my-github-blog\scripts\og-image-generator.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

POSTS = pathlib.Path(r"C:\Users\norio\my-github-blog\content\posts")
OUT = pathlib.Path(r"C:\Users\norio\my-github-blog\static\images\og")
f = POSTS / "indirect-lighting-room-2026.md"
txt = f.read_text(encoding="utf-8")
title = re.search(r'title:\s*"([^"]+)"', txt).group(1)
mod.render(title, "interior", "kingsworksub-jpg", OUT / "indirect-lighting-room-2026.jpg")
print("DONE")
