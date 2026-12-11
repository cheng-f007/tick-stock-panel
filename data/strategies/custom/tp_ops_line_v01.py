"""主力操盘线 v0.1（trade-platform 策略转译）

来源: quant-platform-src/ifind-strategy/ifind_quant_strategy.py 第 355~394 行
      compute_ops_series / ops_signals。
提取信号: 原平台"操盘线买入" = X_36 上穿 X_3；卖出事件(X_3 上穿 X_36)见 RULES 说明。
转译说明: X_3 = (MA3+MA7+MA13+MA27)/4, 不足 27 根时用 EMA(C,5) 兜底;
          X_4 = (H+L+2O+6C)/10; X_5/X_6 阴阳形态四分支逐条保留;
          10 层缠绕递归(0.98 / 1.02)逐层转译, 各层 CROSS 按 shift 比较实现。
          EMA -> ewm_mean(span=N, adjust=False), MA -> rolling_mean(window_size=N)。
风险提示: 仅技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "tp_ops_line_v01",
    "name": "主力操盘线[上穿] v0.1",
    "description": "trade-platform 转译: X_36 上穿 X_3, 10 层缠绕递归 + 阴阳形态分支",
    "tags": ["trade-platform转译", "操盘线", "状态机", "上穿"],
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
MAX_HOLD_DAYS = 15

RULES = """
1. X_1=(MA3+MA7+MA13+MA27)/4; X_2=EMA(C,5); X_3=X_1 若有值否则 X_2
2. X_4=(H+L+2O+6C)/10; X_5 阴形四分支 / X_6 阳形四分支逐条保留
3. 第 1~10 层: 若 X(上一层)上穿 X_3 且阴形, 记 X_3*0.98; 若 X_3 上穿 X(上一层)且阳形, 记 X_3*1.02; 否则沿用上一层
4. 买入=X_36(第10层)上穿 X_3; 卖出事件=X_3 上穿 X_36(本策略仅输出买入行, 卖出见此规则)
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
    x2 = c.ewm_mean(span=5, adjust=False).over(by)
    x3 = pl.when(life.is_not_null()).then(life).otherwise(x2)
    attack = (h + lo + 2 * o + 6 * c) / 10.0

    yin = ((c < o)
           | ((c < prev_h) & (c > o))
           | ((c >= o) & (h - c >= c - o) & (c / prev_c < 1.02))
           | ((c == o) & (h - c >= c - lo) & (c / prev_c < 1.05)))
    yang = (((c > o) & (c / prev_c > 0.94))
            | ((c > prev_l) & (c < o))
            | ((c <= o) & (c - lo >= o - c) & (c / prev_c > 0.98))
            | ((c == o) & (c - lo >= h - c) & (c / prev_c > 0.95)))

    df = df.with_columns([
        x3.alias("_x3"), x2.alias("_x2"), attack.alias("_attack"),
        yin.alias("_yin"), yang.alias("_yang"),
    ])

    prev_line = pl.col("_attack")
    for i in range(1, 11):
        buy_i = f"_buy{i}"; sell_i = f"_sell{i}"; line_i = f"_line{i}"
        df = df.with_columns([
            (((prev_line.shift(1).over(by) <= pl.col("_x3").shift(1).over(by))
              & (prev_line > pl.col("_x3"))) & pl.col("_yin")).alias(buy_i),
            (((pl.col("_x3").shift(1).over(by) <= prev_line.shift(1).over(by))
              & (pl.col("_x3") > prev_line)) & pl.col("_yang")).alias(sell_i),
        ])
        df = df.with_columns([
            pl.when(pl.col(buy_i)).then(pl.col("_x3") * 0.98)
              .when(pl.col(sell_i)).then(pl.col("_x3") * 1.02)
              .otherwise(prev_line).alias(line_i),
        ])
        prev_line = pl.col(line_i)

    buy = ((pl.col("_line10").shift(1).over(by) <= pl.col("_x3").shift(1).over(by))
           & (pl.col("_line10") > pl.col("_x3")))
    return df.filter(buy.fill_null(False))
