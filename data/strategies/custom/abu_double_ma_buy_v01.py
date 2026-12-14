"""abu 动态自适应双均线金叉买入 → TSP 选股策略 v0.1

来源: abupy/FactorBuyBu/ABuFactorBuyDM.py :: AbuDoubleMaBuy.fit_day
提取逻辑: slow_yesterday >= fast_yesterday 且 fast_today > slow_today => 快线上穿慢线(金叉) buy_tomorrow。
转译说明: abu 默认 fast=5/slow=60 且含"动态自适应"月度调参(_dynamic_calc_fast/slow 依赖大盘基准
          benchmark 与多项式拟合/pct_change 重采样), TSP 无基准序列故降级为固定周期双均线金叉;
          MA 口径: rolling_mean(window_size=N).over("symbol")。金叉两条件均在同一 symbol 组内 shift。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_double_ma_buy_v01",
    "name": "abu双均线金叉买入 v0.1",
    "description": "abu择时转译: 快线上穿慢线金叉标记买入, 固定周期(动态自适应降级)",
    "tags": ["abu转译", "双均线", "金叉", "买入"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "fast", "label": "快线周期", "type": "int",
         "default": 5, "min": 2, "max": 60, "step": 1},
        {"id": "slow", "label": "慢线周期", "type": "int",
         "default": 60, "min": 10, "max": 250, "step": 1},
    ],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 120
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = []
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 20

RULES = """
1. fast_ma = rolling_mean(close, fast).over(symbol); slow_ma = rolling_mean(close, slow).over(symbol)
2. 金叉条件: slow_ma.shift(1) >= fast_ma.shift(1) 且 fast_ma > slow_ma (均在 symbol 组内)
3. abu 原逻辑使用 min_periods=1 的 MA 与 xd=slow+1 预热; TSP 用满窗 MA, 前 slow 日无信号(等价预热)
4. 降级: abu 的月度动态快/慢线依赖大盘基准多项式拟合, TSP 无基准数据, 采用固定参数 fast/slow
5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    fast = int(params.get("fast", 5))
    slow = int(params.get("slow", 60))
    if fast >= slow:
        fast, slow = 5, 60
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close")
    f = c.rolling_mean(window_size=fast).over(by)
    s = c.rolling_mean(window_size=slow).over(by)
    sig = (s.shift(1).over(by) >= f.shift(1).over(by)) & (f > s)
    return df.filter(sig.fill_null(False))
