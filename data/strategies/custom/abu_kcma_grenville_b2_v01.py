"""abu 葛兰威尔第②买入点 → TSP 近似选股策略 v0.1

重要前提: 本类"交织策略"在 abu 开源仓库(GitHub bbfamily/abu)中没有源码, 仅为 abuquant.com 网站展示页的组合策略; 其核心算法(缠论/谐波/波浪/形态识别)未开源。
本文件是用基础技术组件(均线/趋势线/K线形态)近似重建, 非原版复现, 与原策略存在口径与逻辑差异, 仅作技术形态标记研究。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_kcma_grenville_b2_v01",
    "name": "abu葛兰威尔②买入近似 v0.1",
    "description": "均线交织K线近似: 收盘在MA20上方且最低回踩获支撑且收阳且MA20上行, 标记买入命中行(非原版)",
    "tags": ['abu交织近似', '均线交织K线', '葛兰威尔②', '回踩', '买入'],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "ma_win", "label": "均线窗口(日)", "type": "int",
         "default": 20, "min": 5, "max": 60, "step": 1},
        {"id": "slope_win", "label": "均线斜率回溯(日)", "type": "int",
         "default": 3, "min": 2, "max": 10, "step": 1},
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
    重要前提: abu 交织策略无开源源码, 葛兰威尔②为均线交织5根K线信号未开源; 本策略用 MA20 回踩获支撑近似, 非原版复现。
    1. ma20 = close.rolling_mean(ma_win).over(symbol)
    2. close>ma20 且 low<=ma20(回踩获支撑) 且 close>open(收阳)
    3. MA20上行: ma20 > ma20.shift(slope_win).over(by)
    4. 命中行为技术标记, 不臆造成交价与收益
    5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    ma_win = int(params.get("ma_win", 20))
    slope_win = int(params.get("slope_win", 3))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open"); v = pl.col("volume")
    prev_c = c.shift(1).over(by)
    ma20 = c.rolling_mean(window_size=ma_win).over(by)
    sig = ((c > ma20) & (lo <= ma20) & (c > o)
           & (ma20 > ma20.shift(slope_win).over(by)))
    return df.filter(sig.fill_null(False))
