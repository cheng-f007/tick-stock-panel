"""捉妖·双信号共振选股 v0.2（通达信公式转译）

来源: E:/Pycharm/gp_git/indicators/捉妖_双信号共振选股_v0.2.txt
转译原则: 逐行语义映射, 阈值与判定逻辑未改。
函数映射:
  EMA(X,N)  -> ewm_mean(span=N, adjust=False)
  CROSS(A,B)-> A.shift(1)<=B.shift(1) AND A>B
  CAPITAL   -> float_shares
注意: TSP 的 filter() 只接收单日数据, 含 EMA/ROLLING 的公式必须用 filter_history。
"""
import polars as pl

META = {
    "id": "tdx_zhuo_yao_shuang_v02",
    "name": "捉妖·双信号共振 v0.2",
    "description": "通达信转译: 资金动能EMA5金叉EMA13且>0, 与站上EMA20+动能>0+放量 双信号同日共振",
    "tags": ["通达信转译", "资金动能", "双信号共振", "短线"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {
        "price_min": 3, "price_max": 200,
        "market_cap_min": 20e8, "amount_min": 0.5e8,
        "exclude_st": True, "exclude_new_days": 60,
    },
    "params": [],
    "scoring": {"change_pct": 0.5, "vol_ratio_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}

EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 80
REQUIRED_FEATURES = {"float_shares"}
ENTRY_SIGNALS = []
EXIT_SIGNALS = []
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 10

RULES = """
1. 指标一: (收-开)/开*量/流通股本*1000 的 EMA5 上穿 EMA13, 且 EMA5>0
2. 指标二: 收盘上穿 EMA20, 且 3日动能>0, 且 成交量>MA(V,5)
3. 两指标同日成立才算共振入选; 阈值与通达信原公式 v0.2 完全一致
4. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df

    df = df.sort(["symbol", "date"])
    c = pl.col("close")
    o = pl.col("open")
    v = pl.col("volume")

    # 公式原始值: (CLOSE-OPEN)/OPEN*VOL/CAPITAL*1000 (第 11/18 行)
    raw = ((c - o) / o) * (v / pl.col("float_shares")) * 1000.0
    df = df.with_columns([raw.alias("_raw")]).with_columns([
        pl.col("_raw").ewm_mean(span=5, adjust=False).over("symbol").alias("_mom1"),
        pl.col("_raw").ewm_mean(span=3, adjust=False).over("symbol").alias("_mom2"),
        c.ewm_mean(span=20, adjust=False).over("symbol").alias("_mid"),
        v.rolling_mean(window_size=5).over("symbol").alias("_volma5"),
    ]).with_columns([
        pl.col("_mom1").ewm_mean(span=13, adjust=False).over("symbol").alias("_eq1"),
    ])

    # 指标一: CROSS(动能1,均势1) AND 动能1>0
    buy1 = ((pl.col("_mom1").shift(1).over("symbol") <= pl.col("_eq1").shift(1).over("symbol"))
            & (pl.col("_mom1") > pl.col("_eq1")) & (pl.col("_mom1") > 0))
    # 指标二: CROSS(C,EMA20) AND 动能2>0 AND VOL>MA(V,5)
    buy2 = ((c.shift(1).over("symbol") <= pl.col("_mid").shift(1).over("symbol"))
            & (c > pl.col("_mid")) & (pl.col("_mom2") > 0)
            & (v > pl.col("_volma5")))

    return df.filter((buy1 & buy2).fill_null(False))
