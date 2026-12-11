"""多维起爆·主升起爆选股 v0.2（通达信公式转译 — 部分）

来源: E:/Pycharm/gp_git/indicators/多维起爆选股_v0.2.txt
⚠️ 降级说明: 原公式"逆势买点"依赖 INDEXC (大盘指数收盘), TSP 策略帧无此字段。
   本转译只保留"量能买点"与"均线黏合发散买点"两条, 逆势买点分支暂缺。
   这与原公式 XG = 量能 OR 逆势 OR 发散 不完全等价, 属于已知差异, 需用户知情。
   其余阈值与判定逻辑逐行映射, 未改。
"""
import polars as pl

META = {
    "id": "tdx_duowei_qibao_v02",
    "name": "多维起爆·主升[部分] v0.2",
    "description": "通达信转译(部分): 量能买点+均线黏合发散买点; 逆势买点因缺大盘指数数据暂缺",
    "tags": ["通达信转译", "多维起爆", "部分转译", "短线"],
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
1. 量能买点: 10日内>=3次缩量(量<前5日均量*0.6) + 当日放量>前5日均量*2 + 阳线 + 收盘破20日高
2. 发散买点: 四均线带宽<10 + 收在MA20上 + DIF上行 + (DIF金叉DEA 或 MA5金叉MA10)
3. 基础过滤: 20日低不破 + MA60走平(>=10日前*0.99) + 60日低位<35% + MA20乖离<15% + 站上MA60
4. 涨幅过滤: 5日涨幅<20
5. ⚠️ 逆势买点(原公式依赖INDEXC大盘指数)因TSP策略帧无大盘数据暂缺, 本策略不等价于原公式完整XG
6. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); v = pl.col("volume")

    ma5 = c.rolling_mean(window_size=5).over(by)
    ma10 = c.rolling_mean(window_size=10).over(by)
    ma20 = c.rolling_mean(window_size=20).over(by)
    ma60 = c.rolling_mean(window_size=60).over(by)
    vma5_prev = v.rolling_mean(window_size=5).shift(1).over(by)
    hh20_prev = h.rolling_max(window_size=20).shift(1).over(by)

    # 买点一: 量能买点
    shrink = v < vma5_prev * 0.6
    shrink_cnt = shrink.cast(pl.Int64).rolling_sum(window_size=10).over(by)
    vol_buy = ((shrink_cnt >= 3) & (v > vma5_prev * 2) & (c > pl.col("open")) & (c > hh20_prev))

    # 买点二: 均线黏合发散 (逆势买点 INDEXC 缺失, 不转译)
    band = ((pl.max_horizontal(ma5, ma10, ma20, ma60) - pl.min_horizontal(ma5, ma10, ma20, ma60))
            / c * 100.0)
    dif = c.ewm_mean(span=12, adjust=False).over(by) - c.ewm_mean(span=26, adjust=False).over(by)
    dea = dif.ewm_mean(span=9, adjust=False).over(by)
    dif_up = dif > dif.shift(1).over(by)
    cross_dif = (dif.shift(1).over(by) <= dea.shift(1).over(by)) & (dif > dea)
    cross_ma = (ma5.shift(1).over(by) <= ma10.shift(1).over(by)) & (ma5 > ma10)
    fan_buy = (band < 10) & (c > ma20) & dif_up & (cross_dif | cross_ma)

    # 过滤
    rise5 = (c - c.shift(5).over(by)) / c.shift(5).over(by) * 100.0
    high_filter = rise5 < 20
    ma60_flat = ma60 >= ma60.shift(10).over(by) * 0.99
    ll20_prev = lo.rolling_min(window_size=20).shift(1).over(by)
    base_ok = (lo >= ll20_prev) & ma60_flat
    ll60 = lo.rolling_min(window_size=60).over(by)
    bias20 = (c - ma20) / ma20 * 100.0
    low_ok = (((c - ll60) / ll60 * 100.0) < 35) & (bias20 < 15)
    trend_ok = (ma60 >= ma60.shift(5).over(by)) & (c > ma60)

    xg = ((vol_buy | fan_buy) & base_ok & low_ok & trend_ok & high_filter)
    return df.filter(xg.fill_null(False))
