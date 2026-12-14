"""abu 升趋势向下破位风险 → TSP 近似选股策略 v0.1

重要前提: 本类"交织策略"在 abu 开源仓库(GitHub bbfamily/abu)中没有源码, 仅为 abuquant.com 网站展示页的组合策略; 其核心算法(缠论/谐波/波浪/形态识别)未开源。
本文件是用基础技术组件(均线/趋势线/K线形态)近似重建, 非原版复现, 与原策略存在口径与逻辑差异, 仅作技术形态标记研究。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_itl_trend_break_risk_v01",
    "name": "abu升趋势破位风险近似 v0.1",
    "description": "图形交织近似: MA20>MA60升势下收盘跌破MA20及10日低点, 标记破位风险命中行(非原版)",
    "tags": ['abu交织近似', '图形交织图形', '破位风险', '风控'],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "fast", "label": "快线窗口(日)", "type": "int",
         "default": 20, "min": 5, "max": 60, "step": 1},
        {"id": "slow", "label": "慢线窗口(日)", "type": "int",
         "default": 60, "min": 20, "max": 120, "step": 1},
        {"id": "low_win", "label": "低点窗口(日)", "type": "int",
         "default": 10, "min": 5, "max": 30, "step": 1},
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
    重要前提: abu 交织策略无开源源码, 核心缠论/谐波/波浪未开源; 本策略用均线+低点近似破位风险, 非原版复现。
    1. ma20/ma60 = close.rolling_mean(fast/slow).over(symbol); 升势: ma20 > ma60
    2. 破位: close < ma20 且 close < low.rolling_min(low_win).over(symbol).shift(1).over(symbol)
    3. 本策略标记为风险提示命中行(非买入信号); 真实破位结合缠论中枢判定, 此处仅近似
    4. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    fast = int(params.get("fast", 20))
    slow = int(params.get("slow", 60))
    low_win = int(params.get("low_win", 10))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open"); v = pl.col("volume")
    prev_c = c.shift(1).over(by)
    ma_f = c.rolling_mean(window_size=fast).over(by)
    ma_s = c.rolling_mean(window_size=slow).over(by)
    ll = lo.rolling_min(window_size=low_win).over(by)
    sig = (ma_f > ma_s) & (c < ma_f) & (c < ll.shift(1).over(by))
    return df.filter(sig.fill_null(False))
