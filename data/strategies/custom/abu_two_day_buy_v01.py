"""abu 两日连续上涨加速买入 AbuTwoDayBuy → TSP 选股策略 v0.1

来源: abupy/FactorBuyBu/ABuFactorBuyDemo.py :: AbuTwoDayBuy.fit_day
提取逻辑: today.p_change > 0 且 0 < yesterday.p_change < today.p_change => 连续两天上涨且今日涨幅
          大于昨日(加速上涨) buy_tomorrow。该类被 @AbuLeastPolyWrap 包装(依赖大盘多项式走势过滤)。
转译说明: TSP 无大盘包装器/裁判依赖, 降级为纯两日涨幅形态; p_change 用
          (close-prev_close)/prev_close*100 自包含计算。自变量均在 symbol 组内 shift。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_two_day_buy_v01",
    "name": "abu两日加速上涨买入 v0.1",
    "description": "abu择时转译: 连续两日上涨且今日涨幅大于昨日(加速)标记买入",
    "tags": ["abu转译", "两日", "动量", "买入"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 30
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = []
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 10

RULES = """
1. pct = (close - close.shift(1).over(symbol)) / close.shift(1).over(symbol) * 100
2. 今涨: pct > 0; 昨涨且弱于今: 0 < pct.shift(1).over(symbol) < pct
3. 两条件同时成立标记买入命中行
4. 降级: abu 原类被 AbuLeastPolyWrap 包装(大盘多项式走势过滤), TSP 无大盘基准, 仅保留两日涨幅核心形态
5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close")
    prev_c = c.shift(1).over(by)
    pct = (c - prev_c) / prev_c * 100.0
    yest = pct.shift(1).over(by)
    sig = (pct > 0) & (yest > 0) & (yest < pct)
    return df.filter(sig.fill_null(False))
