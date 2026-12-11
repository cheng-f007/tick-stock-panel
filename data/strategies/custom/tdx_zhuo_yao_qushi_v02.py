"""捉妖·趋势共振 v0.2 —— 副图指标转译为选股策略（★起爆信号提取）

来源: E:/Pycharm/gp_git/indicators/捉妖_趋势共振_v0.2.txt
提取原公式 ZY2_买 = CROSS(快线,慢线) AND 差>0 (第28行★起爆) 作为选股条件。
从指标提取买入信号, 非完整画线复现; SMA(X,N,M) 用 alpha=M/N 的递推折算。
"""
import polars as pl

META = {
    "id": "tdx_zhuo_yao_qushi_v02",
    "name": "捉妖·趋势共振[起爆] v0.2",
    "description": "通达信副图指标转译: KDJ(6,3,3)的J值经EMA5/EMA9金叉且差>0",
    "tags": ["通达信转译", "趋势共振", "指标提取", "KDJ", "短线"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 40
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = []
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 10

RULES = """
1. RSV=(收-LLV(低,6))/(HHV(高,6)-LLV(低,6))*100; K=SMA(RSV,3,1); D=SMA(K,3,1); J=3K-2D
2. 快线=EMA(J,5); 慢线=EMA(快线,9); 差=快线-慢线
3. 买入信号=快线上穿慢线 且 差>0, 即原公式★起爆
4. 本策略仅提取买入信号, 能量柱/★风险卖出标记不在此复现
5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low")
    llv6 = lo.rolling_min(window_size=6).over(by)
    hhv6 = h.rolling_max(window_size=6).over(by)
    rsv = (c - llv6) / (hhv6 - llv6) * 100.0
    k = rsv.ewm_mean(alpha=1/3, adjust=False).over(by)
    d = k.ewm_mean(alpha=1/3, adjust=False).over(by)
    j = 3 * k - 2 * d
    fast = j.ewm_mean(span=5, adjust=False).over(by)
    slow = fast.ewm_mean(span=9, adjust=False).over(by)
    diff = fast - slow
    buy = ((fast.shift(1).over(by) <= slow.shift(1).over(by)) & (fast > slow)) & (diff > 0)
    return df.filter(buy.fill_null(False))
