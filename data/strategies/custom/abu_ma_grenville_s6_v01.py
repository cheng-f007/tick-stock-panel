"""abu 葛兰威尔第⑥卖出点 → TSP 近似风控退出信号 v0.1

重要前提: 本类"交织策略"在 abu 开源仓库(GitHub bbfamily/abu)中没有源码, 仅为 abuquant.com 网站展示页的组合策略; 其核心算法(缠论/谐波/波浪/形态识别)未开源。
本文件是用基础技术组件(均线/趋势线/K线形态)近似重建, 非原版复现, 与原策略存在口径与逻辑差异, 仅作技术形态标记研究。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_ma_grenville_s6_v01",
    "name": "abu葛兰威尔⑥卖出近似 v0.1",
    "description": "均线交织近似(卖出信号): 昨收在MA20上方今收跌破且MA20走平/下行, 输出退出命中行(非原版)",
    "tags": ['abu交织近似', '均线交织图形', '葛兰威尔⑥', '卖出信号', '风控'],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "ma_win", "label": "均线窗口(日)", "type": "int",
         "default": 20, "min": 5, "max": 60, "step": 1},
        {"id": "flat_win", "label": "走平回溯(日)", "type": "int",
         "default": 3, "min": 2, "max": 10, "step": 1},
    ],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 120
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = ['grenville_s6_exit']
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 15

RULES = """
    重要前提: abu 交织策略无开源源码, 葛兰威尔⑥与谐波理论交织判定未开源; 本策略用 MA20 跌破近似, 非原版复现。
    1. ma20 = close.rolling_mean(ma_win).over(symbol)
    2. 昨收>=MA20昨值: close.shift(1).over(by) >= ma20.shift(1).over(by)
    3. 今收<MA20: close < ma20; MA20走平或下行: ma20 <= ma20.shift(flat_win).over(by)
    4. 本策略输出卖出/风控退出命中行(EXIT_SIGNALS), 不产生买入信号; 单独运行仅供风控标注
    5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    ma_win = int(params.get("ma_win", 20))
    flat_win = int(params.get("flat_win", 3))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open"); v = pl.col("volume")
    prev_c = c.shift(1).over(by)
    ma20 = c.rolling_mean(window_size=ma_win).over(by)
    sig = ((prev_c >= ma20.shift(1).over(by)) & (c < ma20)
           & (ma20 <= ma20.shift(flat_win).over(by)))
    return df.filter(sig.fill_null(False))
