#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""星幕 (LuminaPlay) 规则包生成器。

用法：
    python scripts/gen_rules.py            # 全量生成（含 drpy 体检，约 2-3 分钟）
    python scripts/gen_rules.py --no-drpy  # 只生成 CMS 采集源规则

产出：
    plugins/*.json          公开规则（CMS 采集 / DRPY JS），随仓库推送
    plugins_adult/*.json    成人向规则，已在 .gitignore 排除，仅本地使用

Kazumi XPath 规则不在本仓库维护，客户端直接订阅 Predidit/KazumiRules。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
CACHE = Path(tempfile.gettempdir()) / "lumina_rules_cache"
CACHE.mkdir(parents=True, exist_ok=True)

ALL_CATEGORIES = ["movie", "tv", "anime", "variety"]

# ---------------------------------------------------------------------------
# 1. 标准苹果CMS采集源
#    以下均已实测：?ac=detail&wd= 返回 JSON，vod_play_url 是直链 m3u8，
#    cms_json 引擎可直接播放（无需二级解析）
# ---------------------------------------------------------------------------
CMS_SOURCES = [
    # name, api
    ("非凡资源", "https://cj.ffzyapi.com/api.php/provide/vod"),
    ("红牛资源", "https://www.hongniuzy2.com/api.php/provide/vod"),
    ("极速资源", "https://jszyapi.com/api.php/provide/vod/from/jsm3u8/at/json"),
    ("电影天堂", "http://caiji.dyttzyapi.com/api.php/provide/vod"),
    ("魔都资源", "https://www.mdzyapi.com/api.php/provide/vod"),
    ("速播资源", "https://subocaiji.com/api.php/provide/vod"),
    ("U酷资源", "https://api.ukuapi88.com/api.php/provide/vod"),
    ("豪华资源", "https://hhzyapi.com/api.php/provide/vod"),
    ("光速资源", "https://api.guangsuapi.com/api.php/provide/vod"),
    ("金鹰资源", "https://jyzyapi.com/provide/vod/from/jinyingm3u8/at/json"),
    ("iKun资源", "https://ikunzyapi.com/api.php/provide/vod"),
    ("猫眼资源", "https://api.maoyanapi.top/api.php/provide/vod"),
    ("最大资源", "https://api.zuidapi.com/api.php/provide/vod"),
    ("最大点播", "https://zuidazy.me/api.php/provide/vod"),
    ("360资源", "https://360zyzz.com/api.php/provide/vod"),
    ("暴风资源", "https://bfzyapi.com/api.php/provide/vod"),
    ("魔都动漫", "https://caiji.moduapi.cc/api.php/provide/vod"),
    ("如意资源", "https://cj.rycjapi.com/api.php/provide/vod"),
    ("优质资源", "https://api.yzzy-api.com/inc/apijson.php"),
]

# 成人向（独立规则包）
ADULT_SOURCES = [
    ("番号资源", "http://fhapi9.com/api.php/provide/vod"),
    ("鲨鱼资源", "https://shayuapi.com/api.php/provide/vod"),
    ("桃花资源", "https://thzy1.me/api.php/provide/vod"),
    ("杏吧资源", "https://xingba222.com/api.php/provide/vod"),
]

# ---------------------------------------------------------------------------
# 2. DRPY JS 规则（gaotianliuyun/gao）
#    下载 js/ 下全部 .js，解析 host 做可达性体检，只保留活着的
#    注：Kazumi XPath 规则不在此仓库生成，请直接订阅 Predidit/KazumiRules
# ---------------------------------------------------------------------------
GAO_RAW = "https://raw.githubusercontent.com/gaotianliuyun/gao/master/"
GAO_JS_JSON = GAO_RAW + "js.json"


def stable_id(prefix: str, key: str) -> str:
    return prefix + hashlib.sha256(key.encode("utf-8")).hexdigest()[:10]


def write_plugin(folder: Path, manifest: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{manifest['id']}.json"
    path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def cms_manifest(name: str, api: str, priority: int) -> dict:
    return {
        "id": stable_id("cms_", api),
        "name": name,
        "version": "1.0.0",
        "apiLevel": 1,
        "engine": "cms_json",
        "categories": ALL_CATEGORIES,
        "author": "community",
        "description": "标准苹果CMS JSON 采集源",
        "baseUrl": api,
        "priority": priority,
        "headers": {"User-Agent": UA},
        "playHeaders": {"User-Agent": UA},
        "config": {
            "sourceFormat": "cms_json",
            "searchPath": "?ac=detail&wd=@keyword",
            "detailPath": "?ac=detail&ids=@id",
            "preferredRoutes": ["m3u8", "mp4"],
        },
    }


def drpy_manifest(title: str, host: str, script: str, priority: int) -> dict:
    return {
        "id": stable_id("drpy_", host + "|" + title + "|" + script),
        "name": title,
        "version": "1.0.0",
        "apiLevel": 1,
        "engine": "js_rule",
        "categories": ALL_CATEGORIES,
        "author": "gaotianliuyun/gao",
        "description": "DRPY2 跨平台 JS 规则（脚本内嵌，无需联网拉取）",
        "baseUrl": host,
        "priority": priority,
        "playHeaders": {"Referer": host + ("/" if not host.endswith("/") else "")},
        "config": {"jsMode": "drpy", "script": script},
    }


def curl(url: str, dest: Path, timeout: int = 25, write_out: bool = True) -> bool:
    cmd = ["curl.exe", "-s", "-L", "--max-time", str(timeout), "-A", UA]
    if write_out:
        cmd += ["-o", str(dest)]
    cmd.append(url)
    subprocess.run(cmd, capture_output=True, text=True)
    return dest.exists() and dest.stat().st_size > 0


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def reachable(host: str, timeout: int = 8) -> bool:
    r = subprocess.run(
        ["curl.exe", "-s", "-o", os.devnull, "-w", "%{http_code}",
         "--max-time", str(timeout), "-A", UA, "-L", host],
        capture_output=True,
        text=True,
    )
    code = (r.stdout or "").strip()
    return code.isdigit() and 200 <= int(code) < 400


def extract_rule_meta(txt: str) -> tuple[str, str]:
    def field(*keys: str) -> str:
        for k in keys:
            m = re.search(
                rf"""(?:^|[\s,{{])["']?{k}["']?\s*:\s*['"]([^'"]*)['"]""", txt
            )
            if m and m.group(1).strip():
                return m.group(1).strip()
        return ""

    return field("title", "name"), field("host", "url", "baseUrl")


def gen_drpy(folder: Path) -> int:
    cfg_path = CACHE / "gao_js.json"
    if not curl(GAO_JS_JSON, cfg_path):
        print("  ❌ 拉取 gao js.json 失败，跳过 DRPY")
        return 0
    cfg = json.loads(read_text(cfg_path))

    targets: dict[str, str] = {}
    for site in cfg.get("sites", []):
        ext = str(site.get("ext") or "")
        api = str(site.get("api") or "")
        rel = ext if ext.lower().endswith(".js") else (
            api if api.lower().endswith(".js") else ""
        )
        if rel.startswith("./js/") and rel not in targets:
            targets[rel] = str(site.get("name") or "").strip()

    print(f"  gao js.json 中 js 规则 {len(targets)} 条，开始下载…")

    def fetch(rel: str) -> tuple[str, Path]:
        dest = CACHE / re.sub(r"[^\w.-]", "_", rel)
        if not (dest.exists() and dest.stat().st_size > 0):
            curl(GAO_RAW + quote(rel[2:]), dest, timeout=15)
        return rel, dest

    with ThreadPoolExecutor(max_workers=12) as ex:
        downloaded = list(ex.map(fetch, targets))

    rules = []
    for rel, dest in downloaded:
        if not (dest.exists() and dest.stat().st_size > 0):
            continue
        txt = read_text(dest)
        if not re.search(r"\bvar\s+rule\s*=", txt):
            continue
        title, host = extract_rule_meta(txt)
        rules.append(
            {
                "title": title or targets[rel] or rel,
                "host": host,
                "script": txt,
            }
        )

    hosts = sorted({r["host"] for r in rules if r["host"]})
    print(f"  含 var rule {len(rules)} 条，待体检 host {len(hosts)} 个…")
    alive: dict[str, bool] = {}
    with ThreadPoolExecutor(max_workers=16) as ex:
        for h, ok in zip(hosts, ex.map(reachable, hosts)):
            alive[h] = ok

    good = [r for r in rules if r["host"] and alive.get(r["host"])]
    good.sort(key=lambda x: x["title"])
    for i, r in enumerate(good):
        write_plugin(
            folder, drpy_manifest(r["title"], r["host"], r["script"], 130 + i)
        )
    print(f"  ✅ DRPY 存活 {len(good)} / {len(rules)}")
    return len(good)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-drpy", action="store_true", help="跳过 DRPY 体检")
    args = parser.parse_args()

    main_dir = ROOT / "plugins"
    adult_dir = ROOT / "plugins_adult"

    print("[1/3] 生成 CMS 采集源规则")
    for i, (name, api) in enumerate(CMS_SOURCES):
        write_plugin(main_dir, cms_manifest(name, api, 100 + i))
    print(f"  ✅ {len(CMS_SOURCES)} 条")

    print("[2/3] 生成成人向规则包（本地专用，已在 .gitignore 排除）")
    for i, (name, api) in enumerate(ADULT_SOURCES):
        write_plugin(adult_dir, cms_manifest(name, api, 200 + i))
    print(f"  ✅ {len(ADULT_SOURCES)} 条")

    print("[3/3] 生成 DRPY JS 规则")
    drpy_count = 0 if args.no_drpy else gen_drpy(main_dir)

    total = len(CMS_SOURCES) + drpy_count
    print(f"\n完成：公开规则 {total} 条，本地成人规则 {len(ADULT_SOURCES)} 条")
    print("下一步：python scripts/build_index.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
