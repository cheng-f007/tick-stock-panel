"""abu 塔形底|圆底 → TSP 近似选股策略 v0.1

重要前提: 本类"交织策略"在 abu 开源仓库(GitHub bbfamily/abu)中没有源码, 仅为 abuquant.com 网站展示页的组合策略; 其核心算法(缠论/谐波/波浪/形态识别)未开源。
本文件是用基础技术组件(均线/趋势线/K线形态)近似重建, 非原版复现, 与原策略存在口径与逻辑差异, 仅作技术形态标记研究。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_kc_up_tower_v01",
    "name": "abu塔形底近似 v0.1",
    "description": "K线交织近似: 前段下跌>3%后近3日横盘(振幅<2%)今收阳且高于昨收, 标记买入命中行(非原版)",
    "tags": ['abu交织近似', 'K线交织图形', '塔形底', '反转', '买入'],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "drop_pct", "label": "前段跌幅(%)", "type": "float",
         "default": 3.0, "min": 1.0, "max": 10.0, "step": 0.5},
        {"id": "amp_pct", "label": "横盘振幅(%)", "type": "float",
         "default": 2.0, "min": 0.5, "max": 5.0, "step": 0.5},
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
    重要前提: abu 交织策略无开源源码, 塔形底与波浪/缠论/谐波交织判定未开源; 本策略用下跌+横盘+收阳近似, 非原版复现。
    1. 前段下跌(t-8→t-3 五日): close.shift(3)/close.shift(8)-1 < -drop_pct/100 (over symbol)
    2. 横盘(t-3,t-2,t-1): (max(high.shift(1..3))-min(low.shift(1..3)))/close.shift(1) < amp_pct/100
    3. 今收阳且>昨收: close>open 且 close>close.shift(1)
    4. offsets 为近似约定, 原版形态识别未开源, 存在口径差异
    5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    drop_pct = float(params.get("drop_pct", 3.0))
    amp_pct = float(params.get("amp_pct", 2.0))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open"); v = pl.col("volume")
    prev_c = c.shift(1).over(by)
    drop = (c.shift(3).over(by) / c.shift(8).over(by) - 1.0) < (-drop_pct / 100.0)
    hi3 = pl.max_horizontal(h.shift(1).over(by), h.shift(2).over(by), h.shift(3).over(by))
    lo3 = pl.min_horizontal(lo.shift(1).over(by), lo.shift(2).over(by), lo.shift(3).over(by))
    flat = ((hi3 - lo3) / c.shift(1).over(by)) < (amp_pct / 100.0)
    sig = drop & flat & (c > o) & (c > prev_c)
    return df.filter(sig.fill_null(False))
