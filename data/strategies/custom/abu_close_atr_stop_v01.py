"""abu 利润保护止盈 AbuFactorCloseAtrNStop → TSP 风控退出信号 v0.1

来源: abupy/FactorSellBu/ABuFactorCloseAtrNStop.py :: fit_day
提取逻辑: 从买入日到今天的最大收盘 max_close; 若 (max_close-buy_price)*方向 > atr21 (已有一定盈利)
          且 (max_close-today.close)*方向 > atr21*close_atr_n (从高点回撤足够) => 止盈退出(利润保护)。
转译说明: TSP 无订单/买价状态。用代理: 代理买入价 entry = close.shift(hold_n), 持有期内最大收盘
          max_close = rolling_max(close, hold_n+1); ATR21 用 TrueRange 的 rolling_mean(21); 方向 call=+1。
          输出"回撤止盈"命中行, 标注为风控退出信号(EXIT_SIGNALS), 非买入。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_close_atr_stop_v01",
    "name": "abu利润保护止盈 v0.1",
    "description": "abu风控转译: 已有盈利且从持有期高点回撤超close_atr_n倍ATR21标记利润保护退出",
    "tags": ["abu转译", "风控", "ATR", "止盈", "卖出"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "close_atr_n", "label": "回撤ATR倍数", "type": "float",
         "default": 3.0, "min": 0.5, "max": 10.0, "step": 0.5},
        {"id": "hold_n", "label": "代理持有期(日)", "type": "int",
         "default": 10, "min": 3, "max": 30, "step": 1},
    ],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 120
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = ["abu_close_atr_stop_exit"]
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 15

RULES = """
1. prevC = close.shift(1).over(symbol); TR = max(H-L, |H-prevC|, |L-prevC|); atr21 = TR.rolling_mean(21).over(symbol)
2. 代理买入价 entry = close.shift(hold_n).over(symbol); 持有期最高 max_close = rolling_max(close, hold_n+1).over(symbol)
3. 已有盈利: (max_close - entry)*方向(call=+1) > atr21
4. 高点回撤: (max_close - close)*方向 > close_atr_n*atr21(默认3倍); 两条件同时成立标记退出命中行
5. 输出为风控退出信号(EXIT_SIGNALS), 不产生买入信号
6. 降级: abu 按真实订单买入日与方向逐笔计算 max_close, TSP 用固定回溯窗口代理, 非逐笔等价
7. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    close_n = float(params.get("close_atr_n", 3.0))
    hold_n = int(params.get("hold_n", 10))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low")
    prev_c = c.shift(1).over(by)
    tr = pl.max_horizontal(h - lo, (h - prev_c).abs(), (lo - prev_c).abs())
    atr21 = tr.rolling_mean(window_size=21).over(by)
    entry = c.shift(hold_n).over(by)
    max_close = c.rolling_max(window_size=hold_n + 1).over(by)
    had_profit = (max_close - entry) > atr21
    pullback = (max_close - c) > close_n * atr21
    sig = had_profit & pullback
    return df.filter(sig.fill_null(False))
