"""abu 倾盆大雨 → TSP 近似风控退出信号 v0.1

重要前提: 本类"交织策略"在 abu 开源仓库(GitHub bbfamily/abu)中没有源码, 仅为 abuquant.com 网站展示页的组合策略; 其核心算法(缠论/谐波/波浪/形态识别)未开源。
本文件是用基础技术组件(均线/趋势线/K线形态)近似重建, 非原版复现, 与原策略存在口径与逻辑差异, 仅作技术形态标记研究。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_kc_dn_down_pour_v01",
    "name": "abu倾盆大雨卖出近似 v0.1",
    "description": "K线交织近似(卖出信号): 今开>昨收且今收<昨开且跌幅>2%, 输出退出命中行(非原版)",
    "tags": ['abu交织近似', 'K线交织图形', '倾盆大雨', '卖出信号', '风控'],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "drop_pct", "label": "跌幅阈值(%)", "type": "float",
         "default": 2.0, "min": 1.0, "max": 10.0, "step": 0.5},
    ],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 120
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = ['down_pour_exit']
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 15

RULES = """
    重要前提: abu 交织策略无开源源码, 倾盆大雨与波浪/缠论/谐波交织判定未开源; 本策略用两根K线形态近似, 非原版复现。
    1. 今开>昨收: open > close.shift(1).over(by)
    2. 今收<昨开: close < open.shift(1).over(by)
    3. 跌幅: close/prev_c - 1 < -drop_pct/100
    4. 本策略输出卖出/风控退出命中行(EXIT_SIGNALS), 不产生买入信号
    5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    drop_pct = float(params.get("drop_pct", 2.0))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open"); v = pl.col("volume")
    prev_c = c.shift(1).over(by)
    sig = ((o > prev_c) & (c < o.shift(1).over(by))
           & ((c / prev_c - 1.0) < (-drop_pct / 100.0)))
    return df.filter(sig.fill_null(False))
