"""通道顶底 v0.1（trade-platform 策略转译）

来源: quant-platform-src/ifind-strategy/ifind_quant_strategy.py 第 462~493 行
      channel_signals(klines, dark5)；暗盘资金取 compute_dark_money 的 5 日和。
提取信号: 买入 = 通道底(turn_up 且 bb<0.5) 或 通道升(turn_up 且 dd 成立、
          前一日 dd 不成立、且放量 V>MA(V,5))。卖出事件(通道顶/通道下)见 RULES。
转译说明: ff=LLV(L,10), gg=HHV(H,25) -> rolling_min/max(min_samples=1) 与
          原平台可用样本起算一致; bb=EMA(EMA(raw,4),3); aa=bb>=REF(bb,1);
          turn_up=aa 当日成立且前三日均不成立。dark5=暗盘资金5日和(卖出佐证)。
风险提示: 仅技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "tp_channel_v01",
    "name": "通道顶底[底/升] v0.1",
    "description": "trade-platform 转译: 通道底与通道升两类买点, 暗盘资金5日和作辅助",
    "tags": ["trade-platform转译", "通道顶底", "LLV/HHV", "暗盘资金"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 120
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = []
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 12

RULES = """
1. ff=LLV(L,10); gg=HHV(H,25); raw=IF(gg>ff,(C-ff)/(gg-ff)*4,2)
2. cc=EMA(raw,4); bb=EMA(cc,3); aa=bb>=REF(bb,1)
3. turn_up=当日 aa 且前三日 aa 均不成立; turn_down=前三日 aa 成立且当日不成立(卖出侧)
4. 通道底买入: turn_up 且 bb<0.5
5. 通道升买入: turn_up 且 dd 且前一日 dd 不成立 且 V>MA(V,5)
   dd=C>MA20 且 C>MA5; ee=C<MA10 且 C<MA5(卖出侧)
6. 暗盘资金: denom=(H-L)*6-abs(C-O), var1=IF(denom>0,amount/denom,0);
   按阴阳分支算 dm, dark5=SUM(dm,5); 卖出事件: turn_down 且 dark5<0 且 ee 且 bb>1
7. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open")
    v = pl.col("volume"); amt = pl.col("amount")

    # 暗盘资金 5 日和（卖出侧佐证，保留计算口径）
    denom = (h - lo) * 6.0 - (c - o).abs()
    var1 = pl.when(denom > 0).then(amt / denom).otherwise(0.0).fill_null(0.0)
    dm = (pl.when(c > o).then(var1 * (h - lo) - var1 * ((h - c) + (o - lo)))
           .when(c < o).then(var1 * ((h - o) + (c - lo)) - var1 * (h - lo))
           .otherwise(amt / 1.5 - amt / 2.0))
    dark5 = dm.rolling_sum(window_size=5, min_samples=1).over(by)

    ff = lo.rolling_min(window_size=10, min_samples=1).over(by)
    gg = h.rolling_max(window_size=25, min_samples=1).over(by)
    raw = pl.when(gg > ff).then((c - ff) / (gg - ff) * 4.0).otherwise(2.0)
    bb = raw.ewm_mean(span=4, adjust=False).over(by).ewm_mean(span=3, adjust=False).over(by)
    aa = (bb >= bb.shift(1).over(by)).fill_null(False)

    ma5 = c.rolling_mean(window_size=5).over(by)
    ma10 = c.rolling_mean(window_size=10).over(by)
    ma20 = c.rolling_mean(window_size=20).over(by)
    vol_ma5 = v.rolling_mean(window_size=5).over(by)
    dd = (c > ma20).fill_null(False) & (c > ma5).fill_null(False)
    dd_prev = ((c.shift(1).over(by) > ma20.shift(1).over(by)).fill_null(False)
               & (c.shift(1).over(by) > ma5.shift(1).over(by)).fill_null(False))
    vol_big = (v > vol_ma5).fill_null(False)
    bar_i = pl.col("date").cum_count().over(by).cast(pl.Int64)

    df = df.with_columns([
        dark5.alias("_dark5"), bb.alias("_bb"), aa.alias("_aa"),
        dd.alias("_dd"), dd_prev.alias("_dd_prev"), vol_big.alias("_vol_big"),
        bar_i.alias("_i"),
    ])

    a = pl.col("_aa")
    turn_up = ((pl.col("_i") >= 4) & a
               & (~a.shift(1).over(by)).fill_null(False)
               & (~a.shift(2).over(by)).fill_null(False)
               & (~a.shift(3).over(by)).fill_null(False))
    buy = ((turn_up & (pl.col("_bb") < 0.5))
           | (turn_up & pl.col("_dd") & (~pl.col("_dd_prev")) & pl.col("_vol_big")))
    return df.filter(buy.fill_null(False))
