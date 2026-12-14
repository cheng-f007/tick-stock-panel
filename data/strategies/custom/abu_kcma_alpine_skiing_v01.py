"""abu 高山滑雪买入点 → TSP 近似选股策略 v0.1

重要前提: 本类"交织策略"在 abu 开源仓库(GitHub bbfamily/abu)中没有源码, 仅为 abuquant.com 网站展示页的组合策略; 其核心算法(缠论/谐波/波浪/形态识别)未开源。
本文件是用基础技术组件(均线/趋势线/K线形态)近似重建, 非原版复现, 与原策略存在口径与逻辑差异, 仅作技术形态标记研究。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_kcma_alpine_skiing_v01",
    "name": "abu高山滑雪买入近似 v0.1",
    "description": "均线交织K线近似: 多头排列(MA5>MA10>MA20)且连续3日小阳线, 标记买入命中行(非原版)",
    "tags": ['abu交织近似', '均线交织K线', '高山滑雪', '多头排列', '买入'],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "pct_max", "label": "小阳线涨幅上限(%)", "type": "float",
         "default": 3.0, "min": 1.0, "max": 8.0, "step": 0.5},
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
MAX_HOLD_DAYS = 15

RULES = """
    重要前提: abu 交织策略无开源源码, 高山滑雪为均线交织1根K线信号未开源; 本策略用多头排列+连续小阳线近似, 非原版复现。
    1. ma5/ma10/ma20 = close.rolling_mean(5/10/20).over(symbol); 多头排列: ma5>ma10>ma20
    2. 连续3日(t,t-1,t-2): close>open 且 涨幅=c/prev_c-1 < pct_max/100 (均 over symbol)
    3. 命中行为技术标记, 不臆造成交价与收益
    4. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    pct_max = float(params.get("pct_max", 3.0))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open"); v = pl.col("volume")
    prev_c = c.shift(1).over(by)
    ma5 = c.rolling_mean(window_size=5).over(by)
    ma10 = c.rolling_mean(window_size=10).over(by)
    ma20 = c.rolling_mean(window_size=20).over(by)
    align = (ma5 > ma10) & (ma10 > ma20)
    g0 = (c > o) & ((c / prev_c - 1.0) < pct_max / 100.0)
    g1 = ((c.shift(1).over(by) > o.shift(1).over(by))
          & ((c.shift(1).over(by) / c.shift(2).over(by) - 1.0) < pct_max / 100.0))
    g2 = ((c.shift(2).over(by) > o.shift(2).over(by))
          & ((c.shift(2).over(by) / c.shift(3).over(by) - 1.0) < pct_max / 100.0))
    sig = align & g0 & g1 & g2
    return df.filter(sig.fill_null(False))
