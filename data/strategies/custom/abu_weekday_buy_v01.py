"""abu 周几效应(日胜率均值回复)买入 AbuFactorBuyWD → TSP 选股策略 v0.1

来源: abupy/FactorBuyBu/ABuFactorBuyWD.py :: AbuFactorBuyWD.fit_day
提取逻辑: 昨天下跌(p_change<0), 今天开盘 < 昨天收盘(open 跌), 且今天是"高胜率周几" => buy_today。
          abu 的"高胜率周几"由 _make_buy_date 在 dw_period(默认40)窗口内按周胜率>=buy_dw(0.55)与
          平均涨幅阈值 buy_dwm(0.618)动态计算, 且买在"高胜日的前一周几"。
转译说明: 动态周胜率依赖历史滚动统计与"前一周几"映射, TSP 降级为按参数指定目标周几(默认周五=4);
          保留核心形态: 昨跌 + 今开低于昨收 + 指定周几。周几用 date.cast(Date).dt.weekday()-1 (0=周一)。
          昨跌用 (close.shift(1)-close.shift(2))/close.shift(2) < 0 自包含计算。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_weekday_buy_v01",
    "name": "abu周几效应买入 v0.1",
    "description": "abu择时转译: 昨天下跌+今日开盘低于昨收+目标周几(动态胜率周几降级为指定)标记买入",
    "tags": ["abu转译", "周几效应", "均值回复", "买入"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "buy_weekday", "label": "目标周几(0=周一..4=周五)", "type": "int",
         "default": 4, "min": 0, "max": 4, "step": 1},
    ],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 60
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = []
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 10

RULES = """
1. wd = date.cast(Date).dt.weekday()-1  # 0=周一 ... 4=周五
2. 昨跌: (close.shift(1).over(symbol) - close.shift(2).over(symbol)) / close.shift(2).over(symbol) < 0
3. 今开跌: open < close.shift(1).over(symbol)  # 今日开盘低于昨日收盘
4. 周几命中: wd == buy_weekday(默认4=周五)
5. 三条件同时成立标记买入命中行
6. 降级: abu 在 dw_period 窗口按周胜率>=buy_dw(0.55)与均涨阈值动态选周几并买前一周几; TSP 用参数指定周几
7. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    buy_wd = int(params.get("buy_weekday", 4))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close")
    prev1 = c.shift(1).over(by)
    prev2 = c.shift(2).over(by)
    yest_down = (prev1 - prev2) / prev2 < 0
    open_down = pl.col("open") < prev1
    wd = pl.col("date").cast(pl.Date).dt.weekday() - 1
    sig = yest_down & open_down & (wd == buy_wd)
    return df.filter(sig.fill_null(False))
