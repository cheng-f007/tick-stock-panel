"""abu 毒蜘蛛卖出点 → TSP 近似风控退出信号 v0.1

重要前提: 本类"交织策略"在 abu 开源仓库(GitHub bbfamily/abu)中没有源码, 仅为 abuquant.com 网站展示页的组合策略; 其核心算法(缠论/谐波/波浪/形态识别)未开源。
本文件是用基础技术组件(均线/趋势线/K线形态)近似重建, 非原版复现, 与原策略存在口径与逻辑差异, 仅作技术形态标记研究。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_kcma_poison_spider_v01",
    "name": "abu毒蜘蛛卖出近似 v0.1",
    "description": "均线交织K线近似(卖出信号): MA5下穿MA20且当日跌幅>3%, 输出退出命中行(非原版)",
    "tags": ['abu交织近似', '均线交织K线', '毒蜘蛛', '卖出信号', '风控'],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "pct_min", "label": "最小跌幅(%)", "type": "float",
         "default": 3.0, "min": 1.0, "max": 10.0, "step": 0.5},
    ],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 120
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = ['poison_spider_exit']
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 15

RULES = """
    重要前提: abu 交织策略无开源源码, 毒蜘蛛为均线交织4根K线信号未开源; 本策略用 MA5下穿MA20+跌幅近似, 非原版复现。
    1. ma5/ma20 = close.rolling_mean(5/20).over(symbol)
    2. 下穿: ma5.shift(1).over(by)>=ma20.shift(1).over(by) 且 ma5<ma20
    3. 跌幅: close/prev_c - 1 < -pct_min/100
    4. 本策略输出卖出/风控退出命中行(EXIT_SIGNALS), 不产生买入信号
    5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    pct_min = float(params.get("pct_min", 3.0))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open"); v = pl.col("volume")
    prev_c = c.shift(1).over(by)
    ma5 = c.rolling_mean(window_size=5).over(by)
    ma20 = c.rolling_mean(window_size=20).over(by)
    cross_dn = (ma5.shift(1).over(by) >= ma20.shift(1).over(by)) & (ma5 < ma20)
    sig = cross_dn & ((c / prev_c - 1.0) < (-pct_min / 100.0))
    return df.filter(sig.fill_null(False))
