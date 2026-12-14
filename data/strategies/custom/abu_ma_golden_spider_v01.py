"""abu 金蜘蛛买入点 → TSP 近似选股策略 v0.1

重要前提: 本类"交织策略"在 abu 开源仓库(GitHub bbfamily/abu)中没有源码, 仅为 abuquant.com 网站展示页的组合策略; 其核心算法(缠论/谐波/波浪/形态识别)未开源。
本文件是用基础技术组件(均线/趋势线/K线形态)近似重建, 非原版复现, 与原策略存在口径与逻辑差异, 仅作技术形态标记研究。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_ma_golden_spider_v01",
    "name": "abu金蜘蛛买入近似 v0.1",
    "description": "均线交织近似: MA5/10/20/30/60粘合+多头排列+站上MA60+放量, 标记买入命中行(非原版)",
    "tags": ['abu交织近似', '均线交织图形', '金蜘蛛', '粘合', '买入'],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "cluster_pct", "label": "均线粘合阈值(%)", "type": "float",
         "default": 3.0, "min": 1.0, "max": 10.0, "step": 0.5},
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
    重要前提: abu 交织策略无开源源码, 金蜘蛛与形态反转中继交织的缠论/谐波未开源; 本策略用多均线粘合近似, 非原版复现。
    1. ma5/10/20/30/60 = close.rolling_mean(window_size=N).over(symbol)
    2. 粘合: (max(ma5..ma60)-min(ma5..ma60))/close < cluster_pct/100 (pl.max_horizontal/min_horizontal)
    3. 多头排列: ma5>ma10>ma20 且 close>ma60; 放量: volume>volume.rolling_mean(5).over(symbol)*vol_mult
    4. 命中行为技术标记, 不臆造成交价与收益
    5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    cluster_pct = float(params.get("cluster_pct", 3.0))
    vol_mult = float(params.get("vol_mult", 1.2))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open"); v = pl.col("volume")
    prev_c = c.shift(1).over(by)
    ma5 = c.rolling_mean(window_size=5).over(by)
    ma10 = c.rolling_mean(window_size=10).over(by)
    ma20 = c.rolling_mean(window_size=20).over(by)
    ma30 = c.rolling_mean(window_size=30).over(by)
    ma60 = c.rolling_mean(window_size=60).over(by)
    spread = pl.max_horizontal(ma5, ma10, ma20, ma30, ma60) - pl.min_horizontal(ma5, ma10, ma20, ma30, ma60)
    vol_ma5 = v.rolling_mean(window_size=5).over(by)
    cluster = (spread / c) < (cluster_pct / 100.0)
    sig = cluster & (ma5 > ma10) & (ma10 > ma20) & (c > ma60) & (v > vol_ma5 * vol_mult)
    return df.filter(sig.fill_null(False))
