#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把手写的 JS 规则脚本打包成星幕插件 JSON（脚本内嵌到 config.script）。

用法：
    python scripts/add_js_rule.py scripts/sources/hanjuquan.js \
        --name 韩迷影视 --host https://www.hanjuquan.com

生成 plugins/js_<slug>.json，随后跑 build_index.py 更新索引。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALL_CATEGORIES = ["movie", "tv", "anime", "variety"]
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("script", help="手写 JS 规则文件路径")
    parser.add_argument("--name", required=True, help="展示名称")
    parser.add_argument("--host", required=True, help="站点根地址")
    parser.add_argument("--slug", default="", help="id 后缀，默认取脚本文件名")
    parser.add_argument("--categories", default=",".join(ALL_CATEGORIES))
    parser.add_argument("--priority", type=int, default=105)
    parser.add_argument("--adult", action="store_true", help="写入 plugins_adult/")
    args = parser.parse_args()

    script_path = Path(args.script)
    if not script_path.is_absolute():
        script_path = ROOT / script_path
    script = script_path.read_text(encoding="utf-8")
    if not re.search(r"\basync\s+function\s+search\b", script):
        raise SystemExit(f"{script_path.name} 里没找到 async function search，不像标准 JS 规则")

    slug = args.slug or re.sub(r"[^\w]", "_", script_path.stem)
    host = args.host.rstrip("/")
    plugin_id = "js_" + slug + "_" + hashlib.sha256(host.encode()).hexdigest()[:6]

    manifest = {
        "id": plugin_id,
        "name": args.name,
        "version": "1.0.0",
        "apiLevel": 1,
        "engine": "js_rule",
        "categories": [c for c in args.categories.split(",") if c],
        "author": "handwritten",
        "description": f"手写标准 JS 规则（{host}）",
        "baseUrl": host,
        "priority": args.priority,
        "headers": {"User-Agent": UA},
        "playHeaders": {"User-Agent": UA, "Referer": host + "/"},
        "config": {"jsMode": "standard", "script": script},
    }

    folder = ROOT / ("plugins_adult" if args.adult else "plugins")
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"{plugin_id}.json"
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"已生成 {out.relative_to(ROOT)}")
    print("下一步：python scripts/build_index.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
