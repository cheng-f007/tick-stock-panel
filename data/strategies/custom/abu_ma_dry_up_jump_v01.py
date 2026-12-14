"""abu 旱地拔葱买入点 → TSP 近似选股策略 v0.1

重要前提: 本类"交织策略"在 abu 开源仓库(GitHub bbfamily/abu)中没有源码, 仅为 abuquant.com 网站展示页的组合策略; 其核心算法(缠论/谐波/波浪/形态识别)未开源。
本文件是用基础技术组件(均线/趋势线/K线形态)近似重建, 非原版复现, 与原策略存在口径与逻辑差异, 仅作技术形态标记研究。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_ma_dry_up_jump_v01",
    "name": "abu旱地拔葱买入近似 v0.1",
    "description": "均线交织近似: 涨幅>5%且量>MA(V,5)*2且收盘上穿MA20, 标记买入命中行(非原版)",
    "tags": ['abu交织近似', '均线交织图形', '旱地拔葱', '放量', '买入'],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "pct_min", "label": "最小涨幅(%)", "type": "float",
         "default": 5.0, "min": 2.0, "max": 15.0, "step": 0.5},
        {"id": "vol_mult", "label": "放量倍数", "type": "float",
         "default": 2.0, "min": 1.2, "max": 5.0, "step": 0.2},
        {"id": "ma_win", "label": "均线窗口(日)", "type": "int",
         "default": 20, "min": 5, "max": 60, "step": 1},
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
    重要前提: abu 交织策略无开源源码, 旱地拔葱与形态反转中继交织判定未开源; 本策略用涨幅+放量+上穿 MA20 近似, 非原版复现。
    1. 涨幅: c/prev_c - 1 > pct_min/100
    2. 放量: volume > volume.rolling_mean(5).over(symbol)*vol_mult
    3. 上穿MA20: prev_c <= ma20.shift(1).over(by) 且 c > ma20
    4. 命中行为技术标记, 不臆造成交价与收益
    5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    pct_min = float(params.get("pct_min", 5.0))
    vol_mult = float(params.get("vol_mult", 2.0))
    ma_win = int(params.get("ma_win", 20))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open"); v = pl.col("volume")
    prev_c = c.shift(1).over(by)
    ma20 = c.rolling_mean(window_size=ma_win).over(by)
    vol_ma5 = v.rolling_mean(window_size=5).over(by)
    gain = c / prev_c - 1.0
    cross_up = (prev_c <= ma20.shift(1).over(by)) & (c > ma20)
    sig = (gain > pct_min / 100.0) & (v > vol_ma5 * vol_mult) & cross_up
    return df.filter(sig.fill_null(False))
