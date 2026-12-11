"""三指共振 v0.1（trade-platform 策略转译）

来源: quant-platform-src/ifind-strategy/ifind_quant_strategy.py 第 520~557 行
      resonance_signals。
提取信号: 每一行计算「近3日窗口内出现 main_buy 且 (sub1 或 sub2)」且 MA60 趋势过滤。
转译说明: 原代码 signal_in_window 只取最后一根K线, 此处改为逐行 rolling_sum(3)>0,
          保持"含当期最近3日"语义; 三指 = 主图 EMA20 上穿+放量、副图1 KDJ FAST/SLOW 金叉、
          副图2 主力量能 EMA5 上穿 EMA13; LONGCROSS/分时信号未在日线策略中实现。
风险提示: 仅技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "tp_resonance_v01",
    "name": "三指共振[3日窗口] v0.1",
    "description": "trade-platform 转译: 主图EMA20上穿/KDJ金叉/主力量能金叉 3日共振 + MA60过滤",
    "tags": ["trade-platform转译", "三指共振", "KDJ", "多指标共振"],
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
MAX_HOLD_DAYS = 10

RULES = """
1. 主图: vol_ma5=MA(V,5); zl_raw=((C-O)/O)*(V/vol_ma5)(O>0且vol_ma5>0否则0); zl_m=EMA(zl_raw,3)
   main_buy=C 上穿 EMA20 且 zl_m>0 且 V>vol_ma5
2. 副图1: RSV=(C-LLV(L,6))/(HHV(H,6)-LLV(L,6))*100(不可除则50); K=SMA(RSV,3,1); D=SMA(K,3,1)
   J=3K-2D; FAST=EMA(J,5); SLOW=EMA(FAST,9); sub1_buy=FAST 上穿 SLOW 且 FAST-SLOW>0
3. 副图2: zl_s=EMA(zl_raw,5); zl_ma=EMA(zl_s,13); sub2_buy=zl_s 上穿 zl_ma 且 zl_s>0
4. 趋势过滤: C>MA60
5. 买入=近3日(含当日)出现过 main_buy 且(近3日出现过 sub1_buy 或 sub2_buy)且趋势成立
   (原代码强共振 sub1&sub2 同时出现是上述条件的子集, 无需单列)
6. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def _sma(expr: pl.Expr, n: int, m: int, by: str) -> pl.Expr:
    return expr.ewm_mean(alpha=m / n, adjust=False).over(by)


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open")
    v = pl.col("volume")

    vol_ma5 = v.rolling_mean(window_size=5).over(by)
    zl_raw = (pl.when((o > 0) & (vol_ma5 > 0))
              .then((c - o) / o * (v / vol_ma5)).otherwise(0.0).fill_null(0.0))
    zl_m = zl_raw.ewm_mean(span=3, adjust=False).over(by)
    ema20 = c.ewm_mean(span=20, adjust=False).over(by)
    main_buy = (((c.shift(1).over(by) <= ema20.shift(1).over(by)) & (c > ema20))
                & (zl_m > 0)
                & (v > vol_ma5).fill_null(False)
                & (vol_ma5 > 0).fill_null(False))

    llv6 = lo.rolling_min(window_size=6, min_samples=1).over(by)
    hhv6 = h.rolling_max(window_size=6, min_samples=1).over(by)
    rsv = pl.when(hhv6 > llv6).then((c - llv6) / (hhv6 - llv6) * 100.0).otherwise(50.0)
    k = _sma(rsv, 3, 1, by)
    d = _sma(k, 3, 1, by)
    j = 3 * k - 2 * d
    fast = j.ewm_mean(span=5, adjust=False).over(by)
    slow = fast.ewm_mean(span=9, adjust=False).over(by)
    sub1_buy = (((fast.shift(1).over(by) <= slow.shift(1).over(by)) & (fast > slow))
                & ((fast - slow) > 0))

    zl_s = zl_raw.ewm_mean(span=5, adjust=False).over(by)
    zl_ma = zl_s.ewm_mean(span=13, adjust=False).over(by)
    sub2_buy = (((zl_s.shift(1).over(by) <= zl_ma.shift(1).over(by)) & (zl_s > zl_ma))
                & (zl_s > 0))

    ma60 = c.rolling_mean(window_size=60).over(by)
    trend_ok = (c > ma60).fill_null(False)

    df = df.with_columns([
        main_buy.fill_null(False).alias("_main"),
        sub1_buy.fill_null(False).alias("_sub1"),
        sub2_buy.fill_null(False).alias("_sub2"),
        trend_ok.alias("_trend"),
    ])
    m_win = pl.col("_main").cast(pl.Int8).rolling_sum(window_size=3, min_samples=1).over(by) > 0
    s1_win = pl.col("_sub1").cast(pl.Int8).rolling_sum(window_size=3, min_samples=1).over(by) > 0
    s2_win = pl.col("_sub2").cast(pl.Int8).rolling_sum(window_size=3, min_samples=1).over(by) > 0
    buy = (m_win & (s1_win | s2_win) & pl.col("_trend"))
    return df.filter(buy.fill_null(False))
