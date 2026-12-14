"""abu 上升三角整理向上突破 → TSP 近似选股策略 v0.1

重要前提: 本类"交织策略"在 abu 开源仓库(GitHub bbfamily/abu)中没有源码, 仅为 abuquant.com 网站展示页的组合策略; 其核心算法(缠论/谐波/波浪/形态识别)未开源。
本文件是用基础技术组件(均线/趋势线/K线形态)近似重建, 非原版复现, 与原策略存在口径与逻辑差异, 仅作技术形态标记研究。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_itl_triangle_up_v01",
    "name": "abu上升三角突破近似 v0.1",
    "description": "图形交织近似: 高点走平+低点抬高+收盘突破20日高点+放量, 标记买入命中行(非原版缠论谐波交织)",
    "tags": ['abu交织近似', '图形交织图形', '上升三角', '突破', '买入'],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "flat_pct", "label": "高点走平阈值(%)", "type": "float",
         "default": 2.0, "min": 0.5, "max": 10.0, "step": 0.5},
        {"id": "vol_mult", "label": "放量倍数", "type": "float",
         "default": 1.2, "min": 1.0, "max": 3.0, "step": 0.1},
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
    重要前提: abu 交织策略无开源源码, 核心为缠论/谐波/波浪/形态识别(未开源); 本策略仅用 HHV/LLV/量能近似, 非原版复现。
    1. hh20/hh10 = high.rolling_max(20/10).over(symbol), 高点走平: abs(hh20-hh10)/hh10 < flat_pct/100
    2. ll10 = low.rolling_min(10).over(symbol), 低点抬高: ll10 > ll10.shift(10).over(symbol)
    3. 突破: close > hh20.shift(1).over(symbol); 放量: volume > volume.rolling_mean(5).over(symbol)*vol_mult
    4. 命中行为技术标记, TSP 引擎在 as_of 日过滤展示; 不臆造成交价与收益
    5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    flat_pct = float(params.get("flat_pct", 2.0))
    vol_mult = float(params.get("vol_mult", 1.2))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open"); v = pl.col("volume")
    prev_c = c.shift(1).over(by)
    hh20 = h.rolling_max(window_size=20).over(by)
    hh10 = h.rolling_max(window_size=10).over(by)
    ll10 = lo.rolling_min(window_size=10).over(by)
    vol_ma5 = v.rolling_mean(window_size=5).over(by)
    flat_top = ((hh20 - hh10).abs() / hh10) < (flat_pct / 100.0)
    higher_low = ll10 > ll10.shift(10).over(by)
    breakout = c > hh20.shift(1).over(by)
    sig = flat_top & higher_low & breakout & (v > vol_ma5 * vol_mult)
    return df.filter(sig.fill_null(False))
