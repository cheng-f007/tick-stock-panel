"""abu 持有N天卖出 AbuFactorSellNDay → TSP 风控退出信号 v0.1

来源: abupy/FactorSellBu/ABuFactorSellNDay.py :: fit_day
提取逻辑: 每持有一天 keep_days+=1, keep_days >= sell_n 即卖出(默认 sell_n=1), 不问盈亏。
转译说明: TSP 无订单/持仓状态, 无法逐笔计时。以代理入场事件(收盘创 xd 日新低, 与 abu 均值回复买点同构)
          的 sell_n 个交易日之后标记退出行: exit = entry.shift(sell_n).over(symbol)。
          输出"持有N天到期"的命中行, 标注为风控退出信号(EXIT_SIGNALS), 非买入。
          同时设 MAX_HOLD_DAYS=sell_n 供引擎持有上限参考。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_nday_exit_v01",
    "name": "abu持有N天卖出 v0.1",
    "description": "abu风控转译: 代理买点后第sell_n个交易日标记时间到期退出, 输出卖出命中行",
    "tags": ["abu转译", "风控", "时间退出", "卖出"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "sell_n", "label": "持有天数(日)", "type": "int",
         "default": 5, "min": 1, "max": 30, "step": 1},
        {"id": "xd", "label": "代理买点新低窗口(日)", "type": "int",
         "default": 20, "min": 5, "max": 60, "step": 1},
    ],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 90
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = ["abu_nday_exit"]
STOP_LOSS = -0.08
MAX_HOLD_DAYS = 5

RULES = """
1. 代理买点 entry: close == rolling_min(close, xd).over(symbol) (收盘创 xd 日新低)
2. 时间到期退出: entry.shift(sell_n).over(symbol)  # 买点后第 sell_n 个交易日
3. 命中行输出为风控退出信号(EXIT_SIGNALS), 不产生买入信号; MAX_HOLD_DAYS 默认=sell_n
4. 降级: abu 逐笔 keep_days 计时, TSP 用"代理买点+固定偏移"近似, 非逐笔等价
5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    sell_n = int(params.get("sell_n", 5))
    xd = int(params.get("xd", 20))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close")
    entry = c == c.rolling_min(window_size=xd).over(by)
    sig = entry.shift(sell_n).over(by)
    return df.filter(sig.fill_null(False))
