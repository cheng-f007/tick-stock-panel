"""捉妖·主力捉妖 v0.2 —— 主图指标转译为选股策略（★买信号提取）

来源: E:/Pycharm/gp_git/indicators/捉妖_主力捉妖_v0.2.txt
提取 ZY3_买 = CROSS(C,中轨) AND 资金>0 AND 放量 (第30行★买) 作为选股条件。
从指标提取买入信号, 非完整画线复现; 判定逻辑与阈值未改。
"""
import polars as pl

META = {
    "id": "tdx_zhuo_yao_zhuli_v02",
    "name": "捉妖·主力捉妖[买] v0.2",
    "description": "通达信主图指标转译: 收盘上穿EMA20且资金动能>0且成交量>MA(V,5)",
    "tags": ["通达信转译", "主力捉妖", "指标提取", "短线"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [],
    "scoring": {"change_pct": 0.5, "vol_ratio_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 40
REQUIRED_FEATURES = {"float_shares"}
ENTRY_SIGNALS = []
EXIT_SIGNALS = []
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 10

RULES = """
1. 中轨=EMA(CLOSE,20), 上轨=中轨+2*STD(CLOSE,20), 下轨=中轨-2*STD(CLOSE,20)
2. 资金原始=(收-开)/开*量/流通股本*1000, 资金=EMA(原始,3)
3. 买入信号=收盘上穿中轨 AND 资金>0 AND 量>MA(V,5), 即原公式★买
4. 本策略仅提取买入信号, 通道填充/★卖/主力进场离场标记不在此复现
5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); o = pl.col("open"); v = pl.col("volume")
    mid = c.ewm_mean(span=20, adjust=False).over(by)
    raw = (c - o) / o * v / pl.col("float_shares") * 1000.0
    mom = raw.ewm_mean(span=3, adjust=False).over(by)
    volma5 = v.rolling_mean(window_size=5).over(by)
    buy1 = (c.shift(1).over(by) <= mid.shift(1).over(by)) & (c > mid)
    buy = buy1 & (mom > 0) & (v > volma5)
    return df.filter(buy.fill_null(False))
