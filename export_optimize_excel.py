"""导出批量优化结果为 Excel — 目标 total_return 最大化, 一年周期."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent
SRC = ROOT / "data" / "optimize_batch"
OUT = ROOT / "data" / "优化报告_收益最大化_一年.xlsx"

rows = []
for p in sorted(SRC.glob("*.json")):
    if p.name.startswith("_"):
        continue
    d = json.loads(p.read_text(encoding="utf-8"))
    final = next((e for e in d.get("events", []) if "best_params" in e), None)
    if not final:
        rows.append({"策略ID": p.stem, "状态": "无结果/中断", "组合数": d.get("grid_size")})
        continue
    bp = final.get("best_params") or {}
    score = final.get("best_score")
    plateau = final.get("plateau") or {}
    stage2 = final.get("stage2") or {}
    rows.append({
        "策略ID": p.stem,
        "状态": "有最优" if bp else "组合被过滤(交易数不足)",
        "网格组合数": final.get("n_combinations"),
        "完成组合数": final.get("n_completed"),
        "最优收益(段内)": score,
        "最优参数": json.dumps(bp, ensure_ascii=False) if bp else "",
        "参数高原判定": plateau.get("is_plateau") if isinstance(plateau, dict) else None,
        "平台稳健性": plateau.get("score") if isinstance(plateau, dict) else None,
        "stage2评估数": stage2.get("evaluated"),
        "耗时ms": final.get("elapsed_ms"),
    })

df = pd.DataFrame(rows)
if "最优收益(段内)" in df.columns:
    df = df.sort_values("最优收益(段内)", ascending=False, na_position="last")

with pd.ExcelWriter(OUT, engine="openpyxl") as w:
    df.to_excel(w, sheet_name="优化总览", index=False)

print("EXPORTED", OUT)
print("ROWS", len(df))
print("HAS_RESULT", (df["状态"] == "有最优").sum() if "状态" in df else 0)
