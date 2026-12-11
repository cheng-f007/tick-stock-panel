"""GS 主升选股 v0.2（通达信公式转译）

来源: E:/Pycharm/gp_git/indicators/GS主升选股_v0.2.txt
提取原公式 GS上穿 (攻击线/趋势上穿生命线, DRAWICON 第110行) 的持股状态作为选股信号。
15层递归交叉状态机逐层转译, 阈值 (0.98/1.02) 与阴阳形态判定未改。
GS均线组合含 DRAWNULL 兜底, TSP 中 MA 恒有值, 直接用 GS均线组合。
"""
import polars as pl

META = {
    "id": "tdx_gs_zhusheng_v02",
    "name": "GS主升选股[上穿] v0.2",
    "description": "通达信转译: 15层递归交叉状态机, 提取攻击线趋势上穿生命线的持股信号",
    "tags": ["通达信转译", "GS主升", "状态机", "持股"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 60
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = []
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 15

RULES = """
1. 生命线=(MA3+MA7+MA13+MA27)/4; 攻击线=(H+L+2O+6C)/10
2. 阴形/阳形四分支判定逐行保留 (第20~28行)
3. 15层递归: 每层攻击线上穿生命线且阴形记生命线*0.98; 下穿且阳形记*1.02; 否则沿用上层
4. GS趋势=第15层结果; 买入信号=GS趋势上穿生命线
5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open")
    prev_c = c.shift(1).over(by); prev_h = h.shift(1).over(by); prev_l = lo.shift(1).over(by)

    life = ((c.rolling_mean(window_size=3).over(by) + c.rolling_mean(window_size=7).over(by)
             + c.rolling_mean(window_size=13).over(by) + c.rolling_mean(window_size=27).over(by)) / 4.0)
    attack = (h + lo + 2 * o + 6 * c) / 10.0

    # 阴形 X_5 / 阳形 X_6
    yin = ((c < o)
           | ((c < prev_h) & (c > o))
           | ((c >= o) & (h - c >= c - o) & (c / prev_c < 1.02))
           | ((c == o) & (h - c >= c - lo) & (c / prev_c < 1.05)))
    yang = (((c > o) & (c / prev_c > 0.94))
            | ((c > prev_l) & (c < o))
            | ((c <= o) & (c - lo >= o - c) & (c / prev_c > 0.98))
            | ((c == o) & (c - lo >= h - c) & (c / prev_c > 0.95)))

    df = df.with_columns([
        life.alias("_life"), attack.alias("_attack"),
        yin.alias("_yin"), yang.alias("_yang"),
    ])

    # 15 层递归: 每层基于上一层的合成线
    prev_line = pl.col("_attack")
    for i in range(1, 16):
        col_buy = f"_buy{i}"; col_sell = f"_sell{i}"; col_line = f"_line{i}"
        df = df.with_columns([
            (((prev_line.shift(1).over(by) <= pl.col("_life").shift(1).over(by))
              & (prev_line > pl.col("_life"))) & pl.col("_yin")).alias(col_buy),
            (((pl.col("_life").shift(1).over(by) <= prev_line.shift(1).over(by))
              & (pl.col("_life") > prev_line)) & pl.col("_yang")).alias(col_sell),
        ])
        df = df.with_columns([
            pl.when(pl.col(col_buy)).then(pl.col("_life") * 0.98)
              .when(pl.col(col_sell)).then(pl.col("_life") * 1.02)
              .otherwise(prev_line).alias(col_line),
        ])
        prev_line = pl.col(col_line)

    # GS趋势 = 第15层; 买入 = 上穿生命线
    df = df.with_columns([
        (((pl.col("_line15").shift(1).over(by) <= pl.col("_life").shift(1).over(by))
          & (pl.col("_line15") > pl.col("_life")))).alias("_xg"),
    ])
    return df.filter(pl.col("_xg").fill_null(False))
