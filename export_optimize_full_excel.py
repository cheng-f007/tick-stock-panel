"""导出全量优化补全结果 (min_trades_total=0) 为 Excel — 覆盖全部策略。

读 data/optimize_full/ + 登录 API 获取完整策略清单:
  - 有参数策略: 展示优化结果 (最优参数/收益/稳健性)
  - 无参数策略: 明确标注"无参数, 不适用参数优化", 保证报告覆盖所有策略
输出 data/优化报告_全量收益最大化_一年.xlsx。
"""
import json
import urllib.error
import urllib.request
from http.cookiejar import CookieJar
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent
SRC = ROOT / "data" / "optimize_full"
OUT = ROOT / "data" / "优化报告_全量收益最大化_一年.xlsx"
BASE = "http://127.0.0.1:3019"
PWD_FILE = ROOT / "data" / "security_fix_backup_20261211" / "_generated_password.txt"

# 登录并获取完整策略清单 (含每个策略的 params 与中文名)；无密码模式跳过登录。
cj = CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
if PWD_FILE.exists():
    pwd = PWD_FILE.read_text().strip()
    login_req = urllib.request.Request(
        f"{BASE}/api/auth/login",
        data=json.dumps({"password": pwd}).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    try:
        with opener.open(login_req, timeout=30) as r:
            json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code != 409:
            raise
with opener.open(f"{BASE}/api/strategies", timeout=30) as r:
    doc = json.loads(r.read().decode("utf-8"))
strategies = doc.get("strategies", doc) if isinstance(doc, dict) else doc
meta_by_id = {}
for s in strategies:
    if isinstance(s, dict) and s.get("id"):
        meta_by_id[s["id"]] = {"name": s.get("name", ""), "params": s.get("params") or []}

# 读取优化结果
results = {}
for p in sorted(SRC.glob("*.json")):
    if p.name.startswith("_"):
        continue
    d = json.loads(p.read_text(encoding="utf-8"))
    results[p.stem] = d

rows = []
for sid in sorted(meta_by_id):
    info = meta_by_id[sid]
    name = info["name"]
    has_params = bool(info["params"])
    d = results.get(sid)
    if not has_params:
        rows.append({
            "策略ID": sid, "策略名称": name, "状态": "无参数, 不适用参数优化",
            "网格组合数": 0, "完成组合数": 0, "最优收益(段内)": None,
            "最优参数": "", "收敛标签": "", "参数高原判定": None,
            "平台稳健性": None, "stage2评估数": 0, "耗时ms": None,
        })
        continue
    if not d:
        rows.append({
            "策略ID": sid, "策略名称": name, "状态": "有参数但缺优化结果(未完成)",
            "网格组合数": None, "完成组合数": 0, "最优收益(段内)": None,
            "最优参数": "", "收敛标签": "", "参数高原判定": None,
            "平台稳健性": None, "stage2评估数": 0, "耗时ms": None,
        })
        continue
    final = next((e for e in d.get("events", []) if "best_params" in e), None)
    if not final:
        rows.append({
            "策略ID": sid, "策略名称": name, "状态": "无结果/中断",
            "网格组合数": d.get("grid_size"), "完成组合数": 0, "最优收益(段内)": None,
            "最优参数": "", "收敛标签": "", "参数高原判定": None,
            "平台稳健性": None, "stage2评估数": 0, "耗时ms": None,
        })
        continue
    bp = final.get("best_params") or {}
    score = final.get("best_score")
    nc = final.get("n_completed")
    plateau = final.get("plateau") or {}
    stage2 = final.get("stage2") or {}
    conv = final.get("convergence") or {}
    if bp:
        status = "有最优参数"
    elif nc == 0:
        status = "零交易(该年度无信号, 无法优化)"
    else:
        status = "无有效结果"
    rows.append({
        "策略ID": sid, "策略名称": name, "状态": status,
        "网格组合数": final.get("n_combinations"), "完成组合数": nc,
        "最优收益(段内)": score,
        "最优参数": json.dumps(bp, ensure_ascii=False) if bp else "",
        "收敛标签": conv.get("label") if isinstance(conv, dict) else "",
        "参数高原判定": plateau.get("is_plateau") if isinstance(plateau, dict) else None,
        "平台稳健性": plateau.get("score") if isinstance(plateau, dict) else None,
        "stage2评估数": stage2.get("evaluated"),
        "耗时ms": final.get("elapsed_ms"),
    })

df = pd.DataFrame(rows)
if "最优收益(段内)" in df.columns:
    df = df.sort_values(["状态", "最优收益(段内)"], ascending=[True, False], na_position="last")

with pd.ExcelWriter(OUT, engine="openpyxl") as w:
    df.to_excel(w, sheet_name="全策略优化总览", index=False)
    note = pd.DataFrame({
        "说明": [
            "优化目标: total_return 最大化; 周期 2025-12-11~2026-12-11; 初始资金 50000; max_positions=10; holding_days=5; price_basis=qfq",
            "稳健优化: 4 段 OOS 验证; min_trades_total=0 (关闭交易数门槛以覆盖全部有参数策略)",
            "覆盖策略总数: %d (有参数 %d / 无参数 %d); 无参数策略无法做参数优化, 已明确标注" % (
                len(df), sum(bool(meta_by_id[i]['params']) for i in meta_by_id),
                sum(not bool(meta_by_id[i]['params']) for i in meta_by_id)),
            "状态为'零交易(该年度无信号, 无法优化)'的策略: 该年度所有参数组合均无成交, 无法产出有意义的最优参数 — 属策略有效性问题, 非优化失败",
            "新转译的 tp_* 策略与部分内置策略 params=[] 无参数, 不在参数优化范围; 分时主图(tp_intraday_main_v01)为分钟策略, 需分钟数据方可评估",
            "所有结果仅供研究, 未应用到任何策略配置; 历史表现不代表未来收益; 不构成投资建议",
        ]
    })
    note.to_excel(w, sheet_name="说明", index=False)

print("EXPORTED", OUT)
print("ROWS", len(df))
if "状态" in df:
    print(df["状态"].value_counts().to_string())
