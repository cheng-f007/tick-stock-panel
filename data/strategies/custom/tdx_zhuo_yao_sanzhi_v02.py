"""捉妖·三指共振选股 v0.2（通达信公式转译）

来源: E:/Pycharm/gp_git/indicators/捉妖_三指共振选股_v0.2.txt
逐行语义映射, 严格档/容错档两档共振与位置/过热过滤全部保留。
EMA->ewm_mean(span=N,adjust=False); SMA(X,N,M)->ewm_mean(alpha=M/N,adjust=False)
CROSS->shift比较; CAPITAL->float_shares; REF->shift
"""
import polars as pl

META = {
    "id": "tdx_zhuo_yao_sanzhi_v02",
    "name": "捉妖·三指共振 v0.2",
    "description": "通达信转译: 趋势突破站稳+KDJ动量金叉+资金动能金叉, 严格/容错两档共振, 含位置与过热过滤",
    "tags": ["通达信转译", "三指共振", "防假突破", "短线"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {
        "price_min": 3, "price_max": 200,
        "market_cap_min": 20e8, "amount_min": 0.5e8,
        "exclude_st": True, "exclude_new_days": 60,
    },
    "params": [],
    "scoring": {"change_pct": 0.4, "vol_ratio_5d": 0.3, "momentum_5d": 0.3},
    "order_by": "score", "descending": True, "limit": 100,
}

EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 80
REQUIRED_FEATURES = {"float_shares"}
ENTRY_SIGNALS = []
EXIT_SIGNALS = []
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 10

RULES = """
1. 趋势条件: 昨日收盘上穿EMA20 + 今日仍站上EMA20 + 3日资金动能>0 + 成交量>MA(V,5)
2. 动量条件: KDJ(6,3,3)的J值经EMA5/EMA9金叉且差>0; 容错档允许已金叉未当日交叉
3. 资金条件: 资金动能EMA5上穿EMA13且>0; 容错档允许已上穿未当日交叉
4. 严格档=趋势+动量成立+资金成立; 容错档=趋势+(动量成立或接近)+(资金成立或接近)+至少一个当日成立
5. 位置过滤: 60日位置比<70; 5日涨幅<25
6. 风险提示: 个人研究用技术标记, 不构成投资建议; 防假突破只延后确认, 不消除风险
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df

    df = df.sort(["symbol", "date"])
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); v = pl.col("volume")
    by = "symbol"

    # --- 1. 趋势条件 ---
    mid = c.ewm_mean(span=20, adjust=False).over(by)
    raw = ((c - lo) * 0 + (c - pl.col("open")) / pl.col("open") * v / pl.col("float_shares") * 1000.0)
    mom3 = raw.ewm_mean(span=3, adjust=False).over(by)
    cross_mid = (c.shift(1).over(by) <= mid.shift(1).over(by)) & (c > mid)
    trend = (cross_mid.shift(1).over(by)) & (c > mid) & (mom3 > 0) & (v > v.rolling_mean(window_size=5).over(by))

    # --- 2. 动量条件 KDJ ---
    llv6 = lo.rolling_min(window_size=6).over(by)
    hhv6 = h.rolling_max(window_size=6).over(by)
    rsv = (c - llv6) / (hhv6 - llv6) * 100.0
    k = rsv.ewm_mean(alpha=1/3, adjust=False).over(by)
    d = k.ewm_mean(alpha=1/3, adjust=False).over(by)
    j = 3 * k - 2 * d
    fast = j.ewm_mean(span=5, adjust=False).over(by)
    slow = fast.ewm_mean(span=9, adjust=False).over(by)
    diff = fast - slow
    cross_fast = (fast.shift(1).over(by) <= slow.shift(1).over(by)) & (fast > slow)
    mom_ok = cross_fast & (diff > 0)
    mom_near = (~mom_ok) & (fast > slow) & (diff > 0)

    # --- 3. 资金条件 ---
    mom5 = raw.ewm_mean(span=5, adjust=False).over(by)
    eq13 = mom5.ewm_mean(span=13, adjust=False).over(by)
    cross_fund = (mom5.shift(1).over(by) <= eq13.shift(1).over(by)) & (mom5 > eq13)
    fund_ok = cross_fund & (mom5 > 0)
    fund_near = (~fund_ok) & (mom5 > eq13) & (mom5 > 0)

    # --- 4. 位置过滤 ---
    llv60 = lo.rolling_min(window_size=60).over(by)
    hhv60 = h.rolling_max(window_size=60).over(by)
    pos = (c - llv60) / (hhv60 - llv60) * 100.0
    rise5 = (c - c.shift(5).over(by)) / c.shift(5).over(by) * 100.0
    guard = (pos < 70) & (rise5 < 25)

    # --- 5. 两档共振 ---
    strict = trend & mom_ok & fund_ok
    tolerant = trend & (mom_ok | mom_near) & (fund_ok | fund_near) & (mom_ok | fund_ok)
    xg = ((strict | tolerant) & guard).fill_null(False)
    return df.filter(xg)
