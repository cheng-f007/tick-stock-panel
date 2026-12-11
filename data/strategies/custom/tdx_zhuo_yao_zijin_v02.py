"""捉妖·资金动能 v0.2 —— 副图指标转译为选股策略（★主力爆发信号提取）

来源: E:/Pycharm/gp_git/indicators/捉妖_资金动能_v0.2.txt
提取原公式 ZY1_买 = CROSS(动能,均势) AND 动能>0 (第25行★主力爆发) 作为选股条件。
从指标提取买入信号, 非完整画线复现; 判定逻辑与阈值未改。
"""
import polars as pl

META = {
    "id": "tdx_zhuo_yao_zijin_v02",
    "name": "捉妖·资金动能[主力爆发] v0.2",
    "description": "通达信副图指标转译: 资金动能EMA5上穿EMA13且动能>0",
    "tags": ["通达信转译", "资金动能", "指标提取", "短线"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [],
    "scoring": {"change_pct": 0.6, "vol_ratio_5d": 0.4},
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
1. 资金动能原始=(收-开)/开*量/流通股本*1000, 动能=EMA(原始,5), 均势=EMA(动能,13)
2. 买入信号=动能上穿均势 且 动能>0, 即原公式★主力爆发
3. 本策略仅提取买入信号, 副图柱线/趋势线/★恐慌出逃卖出标记不在此复现
4. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    df = df.sort(["symbol", "date"])
    by = "symbol"
    raw = ((pl.col("close") - pl.col("open")) / pl.col("open")
           * pl.col("volume") / pl.col("float_shares") * 1000.0)
    df = df.with_columns([raw.alias("_raw")]).with_columns([
        pl.col("_raw").ewm_mean(span=5, adjust=False).over(by).alias("_mom"),
    ]).with_columns([
        pl.col("_mom").ewm_mean(span=13, adjust=False).over(by).alias("_eq"),
    ])
    buy = ((pl.col("_mom").shift(1).over(by) <= pl.col("_eq").shift(1).over(by))
           & (pl.col("_mom") > pl.col("_eq")) & (pl.col("_mom") > 0))
    return df.filter(buy.fill_null(False))
