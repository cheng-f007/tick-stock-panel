"""abu 单日跌幅n倍ATR止损 AbuFactorPreAtrNStop → TSP 风控退出信号 v0.1

来源: abupy/FactorSellBu/ABuFactorPreAtrNStop.py :: fit_day
提取逻辑: (today.pre_close - today.close)*方向 > today.atr21 * pre_atr_n => 单日大跌止损 sell_tomorrow。
          (默认 pre_atr_n=1.5, call 方向=+1, 即今收较昨收跌幅超过 1.5 倍 ATR21 即止损)
转译说明: TSP 无订单方向状态, 按 call=+1; prevC=close.shift(1).over(symbol);
          ATR21 用 TrueRange=max(H-L,|H-prevC|,|L-prevC|) 的 rolling_mean(21)。
          输出"触发单日跌幅止损"的命中行, 标注为风控退出信号(EXIT_SIGNALS), 非买入。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_pre_atr_stop_v01",
    "name": "abu单日跌幅ATR止损 v0.1",
    "description": "abu风控转译: 当日收盘较昨收跌幅超过pre_atr_n倍ATR21标记退出, 输出卖出命中行",
    "tags": ["abu转译", "风控", "ATR", "止损", "卖出"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "pre_atr_n", "label": "单日跌幅ATR倍数", "type": "float",
         "default": 1.5, "min": 0.5, "max": 8.0, "step": 0.5},
    ],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 60
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = ["abu_pre_atr_stop_exit"]
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 10

RULES = """
1. prevC = close.shift(1).over(symbol); TR = max(H-L, |H-prevC|, |L-prevC|)
2. atr21 = TR.rolling_mean(21).over(symbol)
3. 单日跌幅 = (prevC - close)*方向(call=+1); 止损: 单日跌幅 > pre_atr_n*atr21(默认1.5倍)
4. 命中行输出为风控退出信号(EXIT_SIGNALS), 不产生买入信号
5. 降级: abu 按订单方向, TSP 固定 call=+1; 用 close.shift(1) 代替 pre_close 字段
6. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    pre_n = float(params.get("pre_atr_n", 1.5))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low")
    prev_c = c.shift(1).over(by)
    tr = pl.max_horizontal(h - lo, (h - prev_c).abs(), (lo - prev_c).abs())
    atr21 = tr.rolling_mean(window_size=21).over(by)
    drop = prev_c - c
    sig = drop > pre_n * atr21
    return df.filter(sig.fill_null(False))
