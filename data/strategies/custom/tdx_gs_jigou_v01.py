"""GS 机构活跃度 v0.1（通达信公式转译）

来源: E:/Pycharm/gp_git/indicators/GS_机构活跃度_v0.1.txt
提取原公式"成妖"标记 (DRAWTEXT 第68行) 作为选股信号。
成妖 = COUNT(成妖1>0,10)=1 AND 成妖1>0; 成妖1 的三个OR涨幅 + 两个COUNT逐行保留。
MX 七层MAX嵌套与 *1.2 未改。
"""
import polars as pl

META = {
    "id": "tdx_gs_jigou_v01",
    "name": "GS机构活跃度[成妖] v0.1",
    "description": "通达信转译: MX机构活跃度七层最大值, 提取近10日首次成妖形态标记",
    "tags": ["通达信转译", "GS机构活跃度", "成妖", "形态"],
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
1. MX=MAX7(上下影和,涨幅,阳下影,阳上影,下影,上影,高开)*1.2; 影线取实体端(原式行为)
2. 成妖1=(5日涨幅>=25 OR 4日涨幅>=23 OR 3日最高>=23)
        AND COUNT(收=高 AND 涨幅>=9.9 AND 高>低*1.03, 3)>=2 AND COUNT(MX>=5,4)>=4
3. 成妖=COUNT(成妖1>0,10)=1 AND 成妖1>0 (近10日首次)
4. 风险提示: "成妖"是形态描述非买入信号, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open")
    prev_c = c.shift(1).over(by)

    lower = pl.min_horizontal(c, o)          # 下影值=IF(C<=O,C,O)
    lower_shadow = (lower - lo) / lo * 100.0
    change = (c - prev_c) / prev_c * 100.0
    gap = (o - prev_c) / prev_c * 100.0
    yang_h = (c - o) / o * 100.0
    upper = pl.max_horizontal(c, o)          # 上影值=IF(C>=O,C,O)
    upper_shadow = (h - upper) / upper * 100.0

    mx = (pl.max_horizontal(
              pl.max_horizontal(upper_shadow + lower_shadow, change),
              pl.max_horizontal(yang_h + lower_shadow, yang_h + upper_shadow),
              pl.max_horizontal(lower_shadow, upper_shadow), gap) * 1.2)

    df = df.with_columns([mx.alias("_mx"), change.alias("_chg")])

    rise5 = (c - c.shift(5).over(by)) / c.shift(5).over(by) * 100.0
    rise4 = (c - c.shift(4).over(by)) / c.shift(4).over(by) * 100.0
    high3 = (h - c.shift(3).over(by)) / c.shift(3).over(by) * 100.0
    limit_up_close = ((c == h) & (pl.col("_chg") >= 9.9) & (h > lo * 1.03))
    cnt_limit = limit_up_close.cast(pl.Int64).rolling_sum(window_size=3).over(by)
    cnt_mx = (pl.col("_mx") >= 5).cast(pl.Int64).rolling_sum(window_size=4).over(by)
    yaoyao1 = ((rise5 >= 25) | (rise4 >= 23) | (high3 >= 23)) & (cnt_limit >= 2) & (cnt_mx >= 4)

    df = df.with_columns([yaoyao1.cast(pl.Int64).alias("_yao1")])
    cnt_yao = pl.col("_yao1").rolling_sum(window_size=10).over(by)
    xg = (cnt_yao == 1) & (pl.col("_yao1") > 0)
    return df.filter(xg.fill_null(False))
