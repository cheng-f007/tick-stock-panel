"""把转译好的 GP 指标包导入 TSP 图表指标库。

用法:
    PYTHONPATH= backend/.venv/Scripts/python.exe import_gp_indicators.py [指标包JSON路径]

默认读取 data/indicators_gp_converted.json。导入后指标出现在前端图表
「指标管理」中，需手动勾选才会显示；本脚本只入库，不修改 views 默认显示。
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = "http://127.0.0.1:3019"
PACKAGE_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "gp_indicators_package.json"


def fetch_library() -> dict:
    with urllib.request.urlopen(f"{BASE}/api/chart-indicators/library", timeout=30) as r:
        return json.load(r)


def import_package(package: dict, revision: str, selected: list[str], overwrite: list[str] | None = None) -> dict:
    body = json.dumps(
        {
            "package": package,
            "selected": selected,
            "overwrite": overwrite or [],
            "revision": revision,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE}/api/chart-indicators/import",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def main() -> None:
    if not PACKAGE_PATH.is_file():
        print(f"指标包不存在: {PACKAGE_PATH}")
        sys.exit(1)
    package = json.loads(PACKAGE_PATH.read_text(encoding="utf-8"))
    defs = package.get("definitions", [])
    print(f"指标包: {PACKAGE_PATH.name} | 定义数: {len(defs)}")

    lib = fetch_library()
    revision = lib["revision"]
    existing = {d["id"] for d in lib["library"]["definitions"]}
    selected = [d["id"] for d in defs]
    overwrite = [i for i in selected if i in existing]
    print(f"当前库 revision: {revision[:12]}... | 现有定义: {len(existing)} | 替换: {len(overwrite)}")

    result = import_package(package, revision, selected, overwrite)
    result_defs = result.get("library", {}).get("definitions", [])
    print(f"导入成功! 库现有定义数: {len(result_defs)}")
    print("GP指标已入库:", [d["id"] for d in defs])
    print("提示: 前端需在图表指标管理中勾选才会显示。")


if __name__ == "__main__":
    main()
