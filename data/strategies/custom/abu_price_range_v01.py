"""abu 价格区间选股 AbuPickStockPriceMinMax → TSP 选股策略 v0.1

来源: abupy/PickStockBu/ABuPickStockPriceMinMax.py :: fit_pick
提取逻辑: kl_pd.close.max() < threshold_price_max 且 kl_pd.close.min() > threshold_price_min,
          即标的在整个考察周期内收盘价全程落在 (min, max) 开区间内则选中(@reversed_result 按原样)。
转译说明: abu 对"整段历史"判定; TSP 用滚动窗口 window(默认60=LOOKBACK)的 rolling_min/rolling_max
          近似"近期全程落在区间内", 引擎在 as_of 日过滤, 等价于对最近 window 日判定。严格不等号保留。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_price_range_v01",
    "name": "abu价格区间选股 v0.1",
    "description": "abu选股转译: 考察窗口内收盘全程位于价格上下限开区间内则选中",
    "tags": ["abu转译", "选股", "价格区间"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "threshold_price_min", "label": "价格下限(开区间)", "type": "float",
         "default": 5.0, "min": 1.0, "max": 500.0, "step": 1.0},
        {"id": "threshold_price_max", "label": "价格上限(开区间)", "type": "float",
         "default": 100.0, "min": 5.0, "max": 1000.0, "step": 5.0},
        {"id": "window", "label": "考察窗口(日)", "type": "int",
         "default": 60, "min": 10, "max": 120, "step": 5},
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
1. cmin = rolling_min(close, window).over(symbol); cmax = rolling_max(close, window).over(symbol)
2. 选中条件: cmax < threshold_price_max 且 cmin > threshold_price_min (严格开区间, 同 abu)
3. abu 判定作用于全历史 kl_pd; TSP 用滚动窗口 window(默认60)近似, 引擎在 as_of 日取当日命中行
4. 该策略为选股(非择时): 命中表示"价格带合格", 实际买点需结合其他择时策略
5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    pmin = float(params.get("threshold_price_min", 5.0))
    pmax = float(params.get("threshold_price_max", 100.0))
    window = int(params.get("window", 60))
    if pmin >= pmax:
        pmin, pmax = 5.0, 100.0
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close")
    cmin = c.rolling_min(window_size=window).over(by)
    cmax = c.rolling_max(window_size=window).over(by)
    sig = (cmax < pmax) & (cmin > pmin)
    return df.filter(sig.fill_null(False))
