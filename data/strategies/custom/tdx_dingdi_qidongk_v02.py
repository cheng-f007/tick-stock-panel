"""顶底风向标·启动K v0.2（通达信公式转译）

来源: E:/Pycharm/gp_git/indicators/顶底风向标_启动K_v0.2.txt
提取原公式"启动K"(庄家进场 = BARSLASTCOUNT(信号触发日)=1, 即9因子共振首次出现)。
9个子因子 AA1~AA9 + AA10/AA11 逐行转译, 参数与阈值未改。
函数映射: EMA->ewm_mean(span); SMA(X,N,M)->ewm_mean(alpha=M/N); HHV/LLV->rolling_max/min;
  BARSLASTCOUNT(X)=1 -> 当日真且前一日假 (信号首次出现)。
"""
import polars as pl

META = {
    "id": "tdx_dingdi_qidongk_v02",
    "name": "顶底风向标·启动K v0.2",
    "description": "通达信转译: MACD/KD/RSI/顶底风向标/龙凤相聚/BBI/MTM/多空主力/主力散户 九因子共振首次出现",
    "tags": ["通达信转译", "顶底风向标", "启动K", "多因子共振"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 80
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = []
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 10

RULES = """
1. MACD(8,13,5): DIFF=EMA(C,8)-EMA(C,13), DEA=EMA(DIFF,5), AA1=DIFF>DEA
2. KD(8,3,3): RSV, K=SMA(RSV,3,1), D=SMA(K,3,1), AA2=K>D
3. RSI双周期(5/13): AA3=CBA1>CBA2
4. 顶底风向标(13)+龙凤相聚: AA4=龙凤相聚1>龙凤相聚2
5. BBI: AA5=C>BBI; MTM双周期: AA6=MMS>MMM
6. 多空主力: AA7=多方主力>空方主力; 主力散户: AA9=主力>散户
7. 信号触发日=AA1..AA9 AND AA10 AND AA11 全部成立; 启动K=首次出现(昨日未成立)
8. 风险提示: 启动K不等于必然上涨, 不构成投资建议; 历史表现不代表未来收益
"""


def _sma(expr: pl.Expr, n: int, m: int, by: str) -> pl.Expr:
    return expr.ewm_mean(alpha=m / n, adjust=False).over(by)


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low")
    prev_c = c.shift(1).over(by)

    # 1. MACD(8,13,5)
    dif = c.ewm_mean(span=8, adjust=False).over(by) - c.ewm_mean(span=13, adjust=False).over(by)
    dea = dif.ewm_mean(span=5, adjust=False).over(by)
    aa1 = dif > dea

    # 2. KD(8,3,3)
    llv8 = lo.rolling_min(window_size=8).over(by)
    hhv8 = h.rolling_max(window_size=8).over(by)
    rsv = (c - llv8) / (hhv8 - llv8) * 100.0
    k = _sma(rsv, 3, 1, by)
    d = _sma(k, 3, 1, by)
    aa2 = k > d

    # 3. RSI 双周期 (5/13)
    up = (c - prev_c).clip(lower_bound=0)
    abschg = (c - prev_c).abs()
    cba1 = _sma(up, 5, 1, by) / _sma(abschg, 5, 1, by) * 100.0
    cba2 = _sma(up, 13, 1, by) / _sma(abschg, 13, 1, by) * 100.0
    aa3 = cba1 > cba2

    # 4. 顶底风向标(13) + 龙凤相聚
    hhv13 = h.rolling_max(window_size=13).over(by)
    llv13 = lo.rolling_min(window_size=13).over(by)
    fxb = -(hhv13 - c) / (hhv13 - llv13) * 100.0
    lf1 = _sma(fxb, 3, 1, by)
    lf2 = _sma(lf1, 3, 1, by)
    aa4 = lf1 > lf2

    # 5. BBI
    bbi = (c.rolling_mean(window_size=3).over(by) + c.rolling_mean(window_size=6).over(by)
           + c.rolling_mean(window_size=12).over(by) + c.rolling_mean(window_size=24).over(by)) / 4.0
    aa5 = c > bbi

    # 6. MTM 双周期
    mtm = c - prev_c
    mms = 100 * mtm.ewm_mean(span=5, adjust=False).over(by).ewm_mean(span=3, adjust=False).over(by) \
        / (abschg.ewm_mean(span=5, adjust=False).over(by).ewm_mean(span=3, adjust=False).over(by))
    mmm = 100 * mtm.ewm_mean(span=13, adjust=False).over(by).ewm_mean(span=8, adjust=False).over(by) \
        / (abschg.ewm_mean(span=13, adjust=False).over(by).ewm_mean(span=8, adjust=False).over(by))
    aa6 = mms > mmm

    # 7. 多空主力
    mav = (c * 2 + h + lo) / 4.0
    sk = mav.ewm_mean(span=13, adjust=False).over(by) - mav.ewm_mean(span=34, adjust=False).over(by)
    sd = sk.ewm_mean(span=5, adjust=False).over(by)
    long_force = (2 * (sk - sd)) * 3.8
    short_force = (-2 * (sk - sd)) * 3.8
    aa7 = long_force > short_force

    # 8. 主力/散户 (XYZ2 恒等于1, 省略)
    xyz3 = (2 * c + h + lo) / 4.0
    llv34 = lo.rolling_min(window_size=34).over(by)
    hhv34 = h.rolling_max(window_size=34).over(by)
    zhuli = ((xyz3 - llv34) / (hhv34 - llv34) * 100.0).ewm_mean(span=13, adjust=False).over(by)
    sanhu = (0.667 * zhuli.shift(1).over(by) + 0.333 * zhuli).ewm_mean(span=2, adjust=False).over(by)
    aa9 = zhuli > sanhu

    # 9. 组合判定
    aa10 = aa7 & aa9
    aa11 = aa10 & aa1 & aa2 & aa3 & aa4 & aa5 & aa6
    trigger = aa1 & aa2 & aa3 & aa4 & aa5 & aa6 & aa7 & aa9 & aa10 & aa11

    # 启动K = 首次出现 (BARSLASTCOUNT=1)
    first = trigger & (~trigger.shift(1).over(by)).fill_null(True)
    return df.filter(first.fill_null(False))
