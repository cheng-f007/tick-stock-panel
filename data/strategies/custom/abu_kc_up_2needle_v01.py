"""abu 双针探底 → TSP 近似选股策略 v0.1

重要前提: 本类"交织策略"在 abu 开源仓库(GitHub bbfamily/abu)中没有源码, 仅为 abuquant.com 网站展示页的组合策略; 其核心算法(缠论/谐波/波浪/形态识别)未开源。
本文件是用基础技术组件(均线/趋势线/K线形态)近似重建, 非原版复现, 与原策略存在口径与逻辑差异, 仅作技术形态标记研究。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_kc_up_2needle_v01",
    "name": "abu双针探底近似 v0.1",
    "description": "K线交织近似: 连续2日下影>2倍实体且低价接近(差<2%), 标记买入命中行(非原版)",
    "tags": ['abu交织近似', 'K线交织图形', '双针探底', '下影线', '买入'],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "shadow_mult", "label": "下影/实体倍数", "type": "float",
         "default": 2.0, "min": 1.0, "max": 5.0, "step": 0.5},
        {"id": "price_pct", "label": "低价接近阈值(%)", "type": "float",
         "default": 2.0, "min": 0.5, "max": 8.0, "step": 0.5},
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
    重要前提: abu 交织策略无开源源码, 双针探底与波浪/缠论/谐波交织判定未开源; 本策略用双下影线近似, 非原版复现。
    1. 下影线 = min(open,close)-low; 实体 = abs(close-open)
    2. 连续2日(t与t-1)下影线 > shadow_mult*实体
    3. 低价接近: abs(low-low.shift(1).over(by))/low.shift(1).over(by) < price_pct/100
    4. 命中行为技术标记, 不臆造成交价与收益
    5. 风险提示: 个人研究用技术标记, 不成立投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    shadow_mult = float(params.get("shadow_mult", 2.0))
    price_pct = float(params.get("price_pct", 2.0))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open"); v = pl.col("volume")
    prev_c = c.shift(1).over(by)
    body0 = (c - o).abs()
    body1 = (c.shift(1).over(by) - o.shift(1).over(by)).abs()
    lower0 = pl.min_horizontal(o, c) - lo
    lower1 = pl.min_horizontal(o.shift(1).over(by), c.shift(1).over(by)) - lo.shift(1).over(by)
    two_needle = (lower0 > shadow_mult * body0) & (lower1 > shadow_mult * body1)
    near_low = ((lo - lo.shift(1).over(by)).abs() / lo.shift(1).over(by)) < (price_pct / 100.0)
    sig = two_needle & near_low
    return df.filter(sig.fill_null(False))
