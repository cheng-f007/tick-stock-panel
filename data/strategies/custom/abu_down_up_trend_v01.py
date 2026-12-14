"""abu 长线下跌+短线突破反转买入 AbuDownUpTrend → TSP 选股策略 v0.1

来源: abupy/FactorBuyBu/ABuFactorBuyTrend.py :: AbuDownUpTrend.fit_day
提取逻辑: 1) 长周期(past_factor*xd)为下跌趋势 is_down_trend(down_deg_threshold=-3);
          2) 今日 close 为最近 xd 日内最高, 且短周期(xd)为上涨趋势; 3) 满足则 buy_tomorrow(反转)。
转译说明: 与 abu_trend_updown_v01 镜像。用滚动窗口线性回归斜率角度近似 is_down_trend/is_up_trend
          (口径同 abu calc_regress_deg 的 zoom+rad2deg); 长窗角度 < down_deg_threshold 判下跌,
          短窗角度 > -down_deg_threshold 判上涨; 收盘创 xd 日新高。口径差异: 滚动窗口 vs 全序列拟合。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_down_up_trend_v01",
    "name": "abu长跌短涨反转买入 v0.1",
    "description": "abu择时转译: 长窗斜率向下+短窗斜率向上+收盘创xd日新高, 三条件共振标记反转买入",
    "tags": ["abu转译", "趋势", "反转", "买入"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "xd", "label": "短周期(日)", "type": "int",
         "default": 20, "min": 5, "max": 60, "step": 1},
        {"id": "past_factor", "label": "长线倍数", "type": "int",
         "default": 4, "min": 2, "max": 6, "step": 1},
        {"id": "down_deg_threshold", "label": "下跌角度阈值(度)", "type": "float",
         "default": -3.0, "min": -30.0, "max": 0.0, "step": 0.5},
    ],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 150
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = []
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 15

RULES = """
1. 位置索引 idx = 每个 symbol 内从0递增; long_n = xd*past_factor(默认20*4=80)
2. 滚动OLS斜率角度(同 calc_regress_deg 口径): deg = slope*(n-1)/rolling_max(close,n)*180/pi
   slope=(sum_iy - x_mean*sum_y)/Sxx, sum_iy=rolling_sum(idx*close)-(idx-n+1)*rolling_sum(close), Sxx=n(n^2-1)/12
3. 长线下跌: deg_long < down_deg_threshold(默认-3); 短线上涨: deg_short > -down_deg_threshold
4. 短周期新高: close == rolling_max(close, xd); 三条件同时成立标记反转买入
5. 口径差异: abu 全历史序列一次拟合, TSP 滚动窗口近似; 本策略为 abu_trend_updown_v01 的镜像
6. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def _regress_deg(e: pl.Expr, n: int, by: str) -> pl.Expr:
    idx = pl.col("_idx")
    sum_y = e.rolling_sum(window_size=n).over(by)
    sum_ixy = (idx * e).rolling_sum(window_size=n).over(by)
    x_mean = (n - 1) / 2.0
    sxx = n * (n * n - 1) / 12.0
    sum_iy = sum_ixy - (idx - n + 1) * sum_y
    slope = (sum_iy - x_mean * sum_y) / sxx
    ymax = e.rolling_max(window_size=n).over(by)
    return slope * (n - 1) / ymax * (180.0 / 3.141592653589793)


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    xd = int(params.get("xd", 20))
    past_factor = int(params.get("past_factor", 4))
    thr = float(params.get("down_deg_threshold", -3.0))
    long_n = xd * past_factor
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close")
    df = df.with_columns((c.cum_count().over(by) - 1).cast(pl.Float64).alias("_idx"))
    deg_long = _regress_deg(c, long_n, by)
    deg_short = _regress_deg(c, xd, by)
    is_long_down = deg_long < thr
    is_short_up = deg_short > -thr
    at_xd_high = c == c.rolling_max(window_size=xd).over(by)
    sig = is_long_down & is_short_up & at_xd_high
    return df.filter(sig.fill_null(False))
