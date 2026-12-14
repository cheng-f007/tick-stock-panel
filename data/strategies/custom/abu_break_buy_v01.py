"""abu 突破买入择时 → TSP 选股策略 v0.1

来源: abupy/FactorBuyBu/ABuFactorBuyBreak.py :: AbuFactorBuyBreak.fit_day
提取逻辑: 忽略前 xd-1 天; 当日 close == 最近 xd 日 close 的最大值(向上突破新高)时 buy_tomorrow。
转译说明: TSP 无订单/持仓状态, 用 close == rolling_max(xd) 标记突破命中行;
          abu 用 >= 语义的 max(取等于最大值), 此处等价用 == rolling_max; 前 xd-1 天由 null 自然剔除。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_break_buy_v01",
    "name": "abu突破买入 v0.1",
    "description": "abu择时转译: 收盘价创xd日新高(向上突破)标记买入命中",
    "tags": ["abu转译", "突破", "新高", "买入"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "xd", "label": "突破周期(日)", "type": "int",
         "default": 20, "min": 5, "max": 120, "step": 1},
    ],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 90
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = []
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 15

RULES = """
1. 忽略每个标的的前 xd-1 个交易日(窗口不足不产生信号)
2. 突破命中: close == rolling_max(close, xd)  # 当日收盘达到 xd 日内最高
3. abu 原逻辑 today.close == 过去xd日close.max(), 用 == rolling_max 等价转译
4. 命中行为买入信号候选行, TSP 引擎在 as_of 日过滤展示; 不臆造成交价与收益
5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    xd = int(params.get("xd", 20))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close")
    hh = c.rolling_max(window_size=xd).over(by)
    sig = c == hh
    return df.filter(sig.fill_null(False))
