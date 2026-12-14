"""abu 降楔型整理向上突破 → TSP 近似选股策略 v0.1

重要前提: 本类"交织策略"在 abu 开源仓库(GitHub bbfamily/abu)中没有源码, 仅为 abuquant.com 网站展示页的组合策略; 其核心算法(缠论/谐波/波浪/形态识别)未开源。
本文件是用基础技术组件(均线/趋势线/K线形态)近似重建, 非原版复现, 与原策略存在口径与逻辑差异, 仅作技术形态标记研究。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_itl_wedge_dn_break_v01",
    "name": "abu下降楔形突破近似 v0.1",
    "description": "图形交织近似: 近10日振幅收敛(小于前10日)+收盘突破10日高点, 标记买入命中行(非原版)",
    "tags": ['abu交织近似', '图形交织图形', '下降楔形', '突破', '买入'],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "win", "label": "振幅/高点窗口(日)", "type": "int",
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
    重要前提: abu 交织策略无开源源码, 核心缠论/谐波/波浪未开源; 本策略用日均振幅收敛近似楔形, 非原版复现。
    1. amp = (high-low)/close; amp10 = amp.rolling_mean(win).over(symbol); 收敛: amp10 < amp10.shift(win).over(symbol)
    2. hh10 = high.rolling_max(win).over(symbol); 突破: close > hh10.shift(1).over(symbol)
    3. 楔形斜率/趋势线未精确建模, 仅以振幅收敛+高点突破近似, 存在口径差异
    4. 命中行为技术标记, 不臆造成交价与收益
    5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    win = int(params.get("win", 10))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open"); v = pl.col("volume")
    prev_c = c.shift(1).over(by)
    amp = (h - lo) / c
    amp10 = amp.rolling_mean(window_size=win).over(by)
    hh10 = h.rolling_max(window_size=win).over(by)
    converge = amp10 < amp10.shift(win).over(by)
    breakout = c > hh10.shift(1).over(by)
    sig = converge & breakout
    return df.filter(sig.fill_null(False))
