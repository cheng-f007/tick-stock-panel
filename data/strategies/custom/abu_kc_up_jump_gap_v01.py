"""abu 高开跳空缺口 → TSP 近似选股策略 v0.1

重要前提: 本类"交织策略"在 abu 开源仓库(GitHub bbfamily/abu)中没有源码, 仅为 abuquant.com 网站展示页的组合策略; 其核心算法(缠论/谐波/波浪/形态识别)未开源。
本文件是用基础技术组件(均线/趋势线/K线形态)近似重建, 非原版复现, 与原策略存在口径与逻辑差异, 仅作技术形态标记研究。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_kc_up_jump_gap_v01",
    "name": "abu高开跳空近似 v0.1",
    "description": "K线交织近似: 今开>昨高*1.01且收阳, 标记买入命中行(非原版)",
    "tags": ['abu交织近似', 'K线交织图形', '高开跳空', '缺口', '买入'],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "gap_pct", "label": "跳空阈值(%)", "type": "float",
         "default": 1.0, "min": 0.2, "max": 5.0, "step": 0.2},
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
    重要前提: abu 交织策略无开源源码, 高开跳空与波浪/缠论/谐波交织判定未开源; 本策略用开盘跳空+收阳近似, 非原版复现。
    1. 跳空: open > high.shift(1).over(by)*(1+gap_pct/100)
    2. 收阳: close > open
    3. 命中行为技术标记, 不臆造成交价与收益
    4. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    gap_pct = float(params.get("gap_pct", 1.0))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open"); v = pl.col("volume")
    prev_c = c.shift(1).over(by)
    sig = (o > h.shift(1).over(by) * (1.0 + gap_pct / 100.0)) & (c > o)
    return df.filter(sig.fill_null(False))
