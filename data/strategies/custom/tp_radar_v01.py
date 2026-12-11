"""顶底雷达 v0.1（trade-platform 策略转译）

来源: quant-platform-src/ifind-strategy/ifind_quant_strategy.py 第 420~459 行
      compute_radar / radar_signals。
提取信号: 4 个买入信号任一命中即选股（买点雷达 / RSI6上穿25 / RSI6上穿20+
          散户低位+买点雷达 / 主力金叉散户）。卖出信号(RSI6下穿85)见 RULES。
转译说明: RSI 用通达信 SMA(X,N,1) -> ewm_mean(alpha=1/N, adjust=False);
          AR = SUM(H-O,26)/MAX(SUM(O-L,26),1e-9)*100; zl/sh 为 EMA 派生;
          连续3日缩量 = V[i]<V[i-1]<V[i-2]<V[i-3]; i>50 用分组累计计数实现。
风险提示: 仅技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "tp_radar_v01",
    "name": "顶底雷达[四类买点] v0.1",
    "description": "trade-platform 转译: 买点雷达/RSI上穿/主力金叉散户 四信号取并集",
    "tags": ["trade-platform转译", "顶底雷达", "RSI", "主力散户"],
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
1. RSI(N): 涨跌量取 max(C-REF(C,1),0) / abs(C-REF(C,1)), 各自 SMA(X,N,1) -> alpha=1/N; 分母<=0 时记 50
2. 买点雷达: 分组第 51 根起, RSI7<20 且 RSI13<25 且 AR<70 且连续3日缩量
   AR=SUM(H-O,26)/MAX(SUM(O-L,26),1e-9)*100; 缩量=V<REF(V,1)<REF(V,2)<REF(V,3)
3. RSI6 上穿 25 (底)
4. RSI6 上穿 20 且 SH<-20 且 买点雷达 (底); SH=EMA(((C-MA11)/MA11)*480,7)*5
5. 主力金叉散户: ZL 上穿 SH 且 ZL<-10; ZL=EMA(((C-MA7)/MA7)*480,2)*5
6. 买入=上述四信号任一; 卖出事件=RSI6 下穿 85 (本策略仅输出买入行)
7. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def _sma(expr: pl.Expr, n: int, m: int, by: str) -> pl.Expr:
    """通达信 SMA(X,N,M) -> 递推 alpha=M/N"""
    return expr.ewm_mean(alpha=m / n, adjust=False).over(by)


def _rsi(c: pl.Expr, prev_c: pl.Expr, period: int, by: str) -> pl.Expr:
    up = (c - prev_c).clip(lower_bound=0).fill_null(0)
    abschg = (c - prev_c).abs().fill_null(0)
    sg = _sma(up, period, 1, by)
    sl = _sma(abschg, period, 1, by)
    return pl.when(sl > 0).then(sg / sl * 100.0).otherwise(50.0)


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open")
    v = pl.col("volume")
    prev_c = c.shift(1).over(by)

    ar = ((h - o).rolling_sum(window_size=26).over(by)
          / (o - lo).rolling_sum(window_size=26).over(by).clip(lower_bound=1e-9) * 100.0)
    ma7 = c.rolling_mean(window_size=7).over(by)
    ma11 = c.rolling_mean(window_size=11).over(by)
    raw_zl = pl.when(ma7.is_not_null() & (ma7 != 0)).then((c - ma7) / ma7 * 480.0).otherwise(0.0).fill_null(0.0)
    raw_sh = pl.when(ma11.is_not_null() & (ma11 != 0)).then((c - ma11) / ma11 * 480.0).otherwise(0.0).fill_null(0.0)
    zl = raw_zl.ewm_mean(span=2, adjust=False).over(by) * 5.0
    sh = raw_sh.ewm_mean(span=7, adjust=False).over(by) * 5.0
    shrink = ((v < v.shift(1).over(by))
              & (v.shift(1).over(by) < v.shift(2).over(by))
              & (v.shift(2).over(by) < v.shift(3).over(by)))
    bar_i = pl.col("date").cum_count().over(by).cast(pl.Int64) - 1

    df = df.with_columns([
        _rsi(c, prev_c, 6, by).alias("_rsi6"),
        _rsi(c, prev_c, 7, by).alias("_varb"),
        _rsi(c, prev_c, 13, by).alias("_varc"),
        ar.alias("_ar"), zl.alias("_zl"), sh.alias("_sh"),
        shrink.alias("_shrink"), bar_i.alias("_i"),
    ])

    buy_radar = ((pl.col("_i") > 50)
                 & (pl.col("_varb") < 20) & (pl.col("_varc") < 25)
                 & (pl.col("_ar") < 70).fill_null(False)
                 & pl.col("_shrink").fill_null(False))
    r6 = pl.col("_rsi6")
    c25 = ((r6.shift(1).over(by) <= 25) & (r6 > 25))
    c20 = ((r6.shift(1).over(by) <= 20) & (r6 > 20))
    zl_cross = ((pl.col("_zl").shift(1).over(by) <= pl.col("_sh").shift(1).over(by))
                & (pl.col("_zl") > pl.col("_sh")))
    buy = (buy_radar
           | c25
           | (c20 & (pl.col("_sh") < -20) & buy_radar)
           | (zl_cross & (pl.col("_zl") < -10)))
    return df.filter(buy.fill_null(False))
