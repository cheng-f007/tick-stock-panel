"""abu 长线上涨+短线下跌(均值回复)买入 AbuUpDownTrend → TSP 选股策略 v0.1

来源: abupy/FactorBuyBu/ABuFactorBuyTrend.py :: AbuUpDownTrend.fit_day
提取逻辑: 1) 长周期(past_factor*xd 日)为上涨趋势 is_up_trend(up_deg_threshold=3);
          2) 今日 close 为最近 xd 日内最低, 且短周期(xd 日)为下跌趋势; 3) 满足则 buy_tomorrow。
          abu 的 is_up_trend/is_down_trend 基于 AbuTLine + calc_regress_deg(OLS 斜率转角度)。
转译说明: 用"滚动窗口线性回归斜率角度"近似 is_up_trend/is_down_trend: 对窗口内 close 按位置 x=0..n-1
          做 OLS, 斜率按 abu 口径 zoom(= (n-1)/窗口内最大close) 后 rad2deg; 长窗角度 > up_deg_threshold
          判为上涨, 短窗角度 < -up_deg_threshold 判为下跌。口径差异: abu 用全历史序列单点拟合, TSP 用
          滚动窗口拟合且 zoom 用窗口内 max; 长线窗口=xd*past_factor, 故预热需 >=80 日。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_trend_updown_v01",
    "name": "abu长涨短调买入 v0.1",
    "description": "abu择时转译: 长窗线性回归斜率向上+短窗斜率向下+收盘创xd日新低, 三者共振标记买入",
    "tags": ["abu转译", "趋势", "均值回复", "买入"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "xd", "label": "短周期(日)", "type": "int",
         "default": 20, "min": 5, "max": 60, "step": 1},
        {"id": "past_factor", "label": "长线倍数", "type": "int",
         "default": 4, "min": 2, "max": 6, "step": 1},
        {"id": "up_deg_threshold", "label": "趋势角度阈值(度)", "type": "float",
         "default": 3.0, "min": 0.0, "max": 30.0, "step": 0.5},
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
2. 滚动OLS斜率: 对窗口 n 内 close 与 x=0..n-1 做最小二乘; Sxx=n(n^2-1)/12 为常数
   sum_iy = rolling_sum(idx*close) - (idx-n+1)*rolling_sum(close); slope=(sum_iy - x_mean*sum_y)/Sxx
3. zoom 角度(近似 abu calc_regress_deg): deg = slope * (n-1)/rolling_max(close,n) * 180/pi
4. 长线上涨: deg_long > up_deg_threshold(默认3); 短线下跌: deg_short < -up_deg_threshold
5. 短周期新低: close == rolling_min(close, xd); 三条件同时成立标记买入
6. 口径差异: abu 全历史序列一次拟合, TSP 滚动窗口拟合且 zoom 用窗口内 max; 近似非等价
7. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def _regress_deg(e: pl.Expr, n: int, by: str) -> pl.Expr:
    """滚动窗口线性回归斜率角度(近似 abu calc_regress_deg)。依赖外部列 _idx。"""
    idx = pl.col("_idx")
    sum_y = e.rolling_sum(window_size=n).over(by)
    sum_ixy = (idx * e).rolling_sum(window_size=n).over(by)
    x_mean = (n - 1) / 2.0
    sxx = n * (n * n - 1) / 12.0
    sum_iy = sum_ixy - (idx - n + 1) * sum_y
    slope = (sum_iy - x_mean * sum_y) / sxx
    ymax = e.rolling_max(window_size=n).over(by)
    zoom = (n - 1) / ymax
    deg = slope * zoom * (180.0 / 3.141592653589793)
    return deg


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    xd = int(params.get("xd", 20))
    past_factor = int(params.get("past_factor", 4))
    thr = float(params.get("up_deg_threshold", 3.0))
    long_n = xd * past_factor
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close")
    df = df.with_columns((c.cum_count().over(by) - 1).cast(pl.Float64).alias("_idx"))
    deg_long = _regress_deg(c, long_n, by)
    deg_short = _regress_deg(c, xd, by)
    is_long_up = deg_long > thr
    is_short_down = deg_short < -thr
    at_xd_low = c == c.rolling_min(window_size=xd).over(by)
    sig = is_long_up & is_short_down & at_xd_low
    return df.filter(sig.fill_null(False))
