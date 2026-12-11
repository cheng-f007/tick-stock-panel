"""导出批量回测结果为 Excel — 总览 + 各策略净值 + 交易汇总."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent
SRC = ROOT / "data" / "backtest_batch"
OUT = ROOT / "data" / "回测报告_全策略_一年_5万.xlsx"

rows = []
equity_frames = []
trade_rows = []
for p in sorted(SRC.glob("*.json")):
    if p.name.startswith("_"):
        continue
    d = json.loads(p.read_text(encoding="utf-8"))
    st = d.get("stats") or {}
    info = d.get("strategy_info") or {}
    sid = info.get("id", p.stem)
    rows.append({
        "策略ID": sid,
        "策略名称": info.get("name", sid),
        "总收益率": st.get("total_return"),
        "年化收益": st.get("annual_return"),
        "最大回撤": st.get("max_drawdown"),
        "夏普比率": st.get("sharpe"),
        "索提诺": st.get("sortino"),
        "卡玛比率": st.get("calmar"),
        "胜率": st.get("win_rate"),
        "盈亏比": st.get("profit_factor"),
        "交易次数": st.get("n_trades"),
        "期末权益": st.get("final_equity"),
        "平均持仓天数": st.get("avg_holding_days"),
        "平均仓位": st.get("avg_exposure"),
        "执行后端": st.get("execution_backend"),
    })
    eq = d.get("equity_curve") or []
    if eq:
        e = pd.DataFrame(eq)
        # 统一取 date 与 equity/value 列
        cols = {c.lower(): c for c in e.columns}
        date_col = cols.get("date")
        val_col = cols.get("equity") or cols.get("value") or cols.get("total")
        if date_col and val_col:
            equity_frames.append(pd.DataFrame({
                "日期": e[date_col], "策略": sid, "权益": e[val_col],
            }))
    for t in (d.get("trades") or []):
        trade_rows.append({"策略": sid, **{k: t.get(k) for k in
                           ("date", "symbol", "side", "price", "quantity", "pnl", "reason")
                           if k in t}})

summary = pd.DataFrame(rows).sort_values("总收益率", ascending=False)
if "总收益率" in summary.columns:
    summary.insert(0, "收益排名", range(1, len(summary) + 1))

with pd.ExcelWriter(OUT, engine="openpyxl") as w:
    summary.to_excel(w, sheet_name="总览", index=False)
    if equity_frames:
        pd.concat(equity_frames, ignore_index=True).to_excel(w, sheet_name="净值曲线", index=False)
    if trade_rows:
        pd.DataFrame(trade_rows).to_excel(w, sheet_name="交易明细", index=False)

print("EXPORTED", OUT)
print("STRATEGIES", len(summary))
if len(summary):
    top = summary.iloc[0]
    print("BEST_BY_RETURN", top.get("策略ID"), top.get("总收益率"))
