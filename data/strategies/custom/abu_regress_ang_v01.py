"""abu 线性回归角度选股 AbuPickRegressAngMinMax → TSP 选股策略 v0.1

来源: abupy/PickStockBu/ABuPickRegressAngMinMax.py :: fit_pick
提取逻辑: ang = ABuRegUtil.calc_regress_deg(kl_pd.close); 若 threshold_ang_min < ang < threshold_ang_max 则选中。
          abu 的 calc_regress_deg: x=arange(len), y 按 zoom_factor=x.max()/y.max() 缩放后 OLS,
          取斜率弧度 np.rad2deg 转角度(接近视觉感受的角度)。
转译说明: 用滚动窗口 window(默认60)内 close 对时间做 OLS 斜率, 按 abu 口径 zoom=(n-1)/窗口内max(close)
          后 rad2deg 得近似角度; 开区间阈值判定。口径差异: abu 对全历史序列一次拟合且 zoom 用全序列 max,
          TSP 为滚动窗口近似(斜率符号与量纲一致, 数值非严格等价)。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_regress_ang_v01",
    "name": "abu回归角度选股 v0.1",
    "description": "abu选股转译: 收盘价对时间线性回归斜率角度落在角度上下限开区间内则选中",
    "tags": ["abu转译", "选股", "回归角度", "趋势"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "threshold_ang_min", "label": "最小角度(度)", "type": "float",
         "default": 0.0, "min": -90.0, "max": 90.0, "step": 1.0},
        {"id": "threshold_ang_max", "label": "最大角度(度)", "type": "float",
         "default": 90.0, "min": -90.0, "max": 90.0, "step": 1.0},
        {"id": "window", "label": "拟合窗口(日)", "type": "int",
         "default": 60, "min": 10, "max": 120, "step": 5},
    ],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 120
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = []
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 20

RULES = """
1. 位置索引 idx = 每个 symbol 内从0递增; window 默认60
2. 滚动OLS斜率: Sxx=n(n^2-1)/12; sum_iy=rolling_sum(idx*close)-(idx-n+1)*rolling_sum(close);
   slope=(sum_iy - x_mean*sum_y)/Sxx, x_mean=(n-1)/2
3. zoom 角度(近似 calc_regress_deg): ang = slope * (n-1)/rolling_max(close,n) * 180/pi
4. 选中条件: threshold_ang_min < ang < threshold_ang_max (严格开区间)
5. 口径差异: abu 全序列一次拟合+全序列 max 缩放; TSP 滚动窗口近似, 数值非严格等价但符号/量纲一致
6. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    amin = float(params.get("threshold_ang_min", 0.0))
    amax = float(params.get("threshold_ang_max", 90.0))
    window = int(params.get("window", 60))
    if amin >= amax:
        amin, amax = 0.0, 90.0
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close")
    df = df.with_columns((c.cum_count().over(by) - 1).cast(pl.Float64).alias("_idx"))
    idx = pl.col("_idx")
    n = window
    sum_y = c.rolling_sum(window_size=n).over(by)
    sum_ixy = (idx * c).rolling_sum(window_size=n).over(by)
    x_mean = (n - 1) / 2.0
    sxx = n * (n * n - 1) / 12.0
    sum_iy = sum_ixy - (idx - n + 1) * sum_y
    slope = (sum_iy - x_mean * sum_y) / sxx
    ymax = c.rolling_max(window_size=n).over(by)
    ang = slope * (n - 1) / ymax * (180.0 / 3.141592653589793)
    sig = (ang > amin) & (ang < amax)
    return df.filter(sig.fill_null(False))
