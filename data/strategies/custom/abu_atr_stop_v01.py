"""abu n倍ATR止盈止损 AbuFactorAtrNStop → TSP 风控退出信号 v0.1

来源: abupy/FactorSellBu/ABuFactorAtrNStop.py :: fit_day
提取逻辑: profit=(today.close - order.buy_price)*方向; stop_base=atr21+atr14;
          止盈 profit > stop_win_n*stop_base; 止损 profit < -stop_loss_n*stop_base => sell_tomorrow。
转译说明: TSP 无订单/买价状态。以"entry_lookback 日前收盘价"作为代理买入价(近似一段持有期的成本),
          方向按 call=+1; profit = close - 代理买入价; ATR 用 TrueRange=max(H-L,|H-prevC|,|L-prevC|)
          的 rolling_mean(14/21)。输出"触发止盈/止损"的命中行, 标注为风控退出信号(EXIT_SIGNALS), 非买入。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_atr_stop_v01",
    "name": "abu ATR止盈止损 v0.1",
    "description": "abu风控转译: 收益相对代理成本超过±n倍(ATR14+ATR21)标记退出(止盈/止损), 输出卖出命中行",
    "tags": ["abu转译", "风控", "ATR", "止盈止损", "卖出"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "stop_loss_n", "label": "止损ATR倍数", "type": "float",
         "default": 2.0, "min": 0.5, "max": 8.0, "step": 0.5},
        {"id": "stop_win_n", "label": "止盈ATR倍数", "type": "float",
         "default": 3.0, "min": 0.5, "max": 10.0, "step": 0.5},
        {"id": "entry_lookback", "label": "代理成本回溯(日)", "type": "int",
         "default": 10, "min": 3, "max": 30, "step": 1},
    ],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 120
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = ["abu_atr_stop_exit"]
STOP_LOSS = -0.06
MAX_HOLD_DAYS = 15

RULES = """
1. prevC = close.shift(1).over(symbol); TR = max(H-L, |H-prevC|, |L-prevC|) (pl.max_horizontal)
2. atr14 = TR.rolling_mean(14).over(symbol); atr21 = TR.rolling_mean(21).over(symbol); base = atr14+atr21
3. 代理买入价 entry = close.shift(entry_lookback).over(symbol); profit = (close - entry)*方向(call=+1)
4. 止盈: profit > stop_win_n*base; 止损: profit < -stop_loss_n*base; 任一成立标记退出命中行
5. 本策略输出卖出/风控退出信号(EXIT_SIGNALS), 不产生买入信号; 单独运行命中行供风控标注
6. 降级: abu 依赖真实订单 buy_price 与方向, TSP 用回溯收盘价作代理成本, 非逐笔等价
7. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    loss_n = float(params.get("stop_loss_n", 2.0))
    win_n = float(params.get("stop_win_n", 3.0))
    lookback = int(params.get("entry_lookback", 10))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low")
    prev_c = c.shift(1).over(by)
    tr = pl.max_horizontal(h - lo, (h - prev_c).abs(), (lo - prev_c).abs())
    atr14 = tr.rolling_mean(window_size=14).over(by)
    atr21 = tr.rolling_mean(window_size=21).over(by)
    base = atr14 + atr21
    entry = c.shift(lookback).over(by)
    profit = c - entry
    sig = (profit > win_n * base) | (profit < -loss_n * base)
    return df.filter(sig.fill_null(False))
