"""成妖 v0.1（trade-platform 策略转译）

来源: quant-platform-src/ifind-strategy/ifind_quant_strategy.py 第 496~517 行
      yaogu_signals。
提取信号: cy1 且近 10 日仅出现 1 次（妖股启动首次出现）。
转译说明: limit_up = C=H(容差1e-9) 且 涨幅>=9.9% 且 H>L*1.03;
          mx = MAX(上影+下影, 涨幅, 阳线实体+下影, 阳线实体+上影, 下影, 上影, 跳空)*1.2;
          cy1 = (5日涨幅>=25% 或 4日涨幅>=23% 或 H较3日前收盘>=23%)
                且近3日涨停>=2 且近4日 mx>=5 达4次; count_true -> 布尔转 int 的 rolling_sum。
风险提示: 仅技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "tp_yaogu_v01",
    "name": "成妖[妖股启动] v0.1",
    "description": "trade-platform 转译: 涨停/振幅/涨幅共振, 近10日仅1次的首发信号",
    "tags": ["trade-platform转译", "成妖", "涨停", "首次触发"],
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
MAX_HOLD_DAYS = 10

RULES = """
1. 下影=(MIN(C,O)-L)/L*100; 上影=(H-MAX(C,O))/MAX(C,O)*100; 阳幅=(C-O)/O*100
2. 涨幅=REF涨幅 C/REF(C,1)-1; 跳空=O/REF(C,1)-1 (首根K线均记 0)
3. mx=MAX(上影+下影, 涨幅, 阳幅+下影, 阳幅+上影, 下影, 上影, 跳空)*1.2
4. limit_up=C>=H-1e-9 且 涨幅>=9.9% 且 H>L*1.03
5. cy1=第6根起且(5日涨幅>=25% 或 4日涨幅>=23% 或 H相对3日前收盘涨幅>=23%)
        且近3根涨停>=2 且近4根 mx>=5 达4次
6. 买入=cy1 且近10根 cy1 恰好出现1次（首发）
7. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open")
    prev_c = c.shift(1).over(by)

    zf = ((c - prev_c) / prev_c * 100.0).fill_null(0.0)
    gk = ((o - prev_c) / prev_c * 100.0).fill_null(0.0)
    lower_sh = ((pl.min_horizontal([c, o]) - lo) / lo) * 100.0
    upper_sh = ((h - pl.max_horizontal([c, o])) / pl.max_horizontal([c, o])) * 100.0
    yang_h = ((c - o) / o) * 100.0
    mx = pl.max_horizontal([
        upper_sh + lower_sh, zf, yang_h + lower_sh,
        yang_h + upper_sh, lower_sh, upper_sh, gk,
    ]) * 1.2
    limit_up = (c >= h - 1e-9) & (zf >= 9.9) & (h > lo * 1.03)

    c5 = c.shift(5).over(by); c4 = c.shift(4).over(by); c3 = c.shift(3).over(by)
    z5 = ((c - c5) / c5 * 100.0)
    z4 = ((c - c4) / c4 * 100.0)
    h3 = ((h - c3) / c3 * 100.0)
    cond1 = ((z5 >= 25) | (z4 >= 23) | (h3 >= 23)).fill_null(False)
    cnt_lu = limit_up.cast(pl.Int8).rolling_sum(window_size=3, min_samples=1).over(by)
    cnt_mx = (mx >= 5).cast(pl.Int8).rolling_sum(window_size=4, min_samples=1).over(by)
    bar_i = pl.col("date").cum_count().over(by).cast(pl.Int64)

    cy1 = ((bar_i >= 6) & cond1 & (cnt_lu >= 2) & (cnt_mx >= 4)).fill_null(False)
    df = df.with_columns(cy1.alias("_cy1"))
    cnt_cy1 = pl.col("_cy1").cast(pl.Int8).rolling_sum(window_size=10, min_samples=1).over(by)
    return df.filter((pl.col("_cy1") & (cnt_cy1 == 1)).fill_null(False))
