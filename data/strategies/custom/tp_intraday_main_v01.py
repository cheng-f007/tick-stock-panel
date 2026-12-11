"""分时主图终极优化版 v0.1（trade-platform 策略转译，单独开发）

来源: quant-platform-src/ifind-strategy/ifind_quant_strategy.py 第 560~620 行
      intraday_signals()；与平台 intradayService.js 逐条一致。
      server/src/services/intradayService.js 第 118~170 行同源。

分时主图依赖当日分钟动态行情（累计成交量/额、昨收），日线帧不可用，
故单独用 minute_filter 后端开发，输入为当日分钟K窗口。

提取信号（每标的返回一行 + 信号标记）:
  1. 支撑 = L1 + P1*0.5/9, 阻力 = L1 + P1*8/9
     （L1=min(昨收, 最低价), H1=max(昨收, 最高价), P1=H1-L1）
  2. 均价线 = 累计额/(累计量*100)；主力资金线 = EXPMA(收盘/均价, 20)
  3. 拉 = CROSS(主力, 1.02)，冲 = CROSS(主力, 1.04)
  4. 买入 = LONGCROSS(支撑, 收盘, 2)（跌破支撑连续2分钟后收回）
     卖出 = LONGCROSS(收盘, 阻力, 2)（突破阻力连续2分钟后回落）
  5. 资金流向四分类 A1=(分钟量/价)/3, A1>40 为大单

转译口径: EMA->ewm_mean(span=N,adjust=False); CROSS->shift 比较;
          LONGCROSS->A<B 连续 N 周期后 A>=B；累计量额用 cum_sum。
昨收口径: 优先 daily_history 最后一根日线的 prev_close/close；缺失时用
          当日首分钟 open 兜底（实盘应有日线数据，回测需同步日线窗口）。

风险提示: 分时信号为盘中动态标记，仅技术参考，不构成投资建议；
          使用时需过滤未完成分钟，历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "tp_intraday_main_v01",
    "name": "分时主图终极优化版 v0.1",
    "description": "trade-platform 转译: 支撑阻力+EXPMA资金线+拉冲+LONGCROSS买卖, 分钟级独立策略",
    "tags": ["trade-platform转译", "分时主图", "分钟策略", "资金流"],
    "asset_types": ["stock"],
    "timeframes": ["1m"],
    "daily_history_bars": 2,  # 注入日线窗口取昨收
    "params": [],
    "scoring": {},
    "basic_filter": {"enabled": False},
}
EXECUTION_BACKEND = "minute_filter"
ENTRY_SIGNALS = []
EXIT_SIGNALS = []
BIG_ORDER_THRESHOLD = 40.0

RULES = """
1. H1=max(昨收,当日最高), L1=min(昨收,当日最低), P1=H1-L1
2. 阻力=L1+P1*8/9, 支撑=L1+P1*0.5/9 (保留2位)
3. 累计量=cum_sum(volume), 累计额=cum_sum(amount); 均价=累计额/(累计量*100)
4. 主力资金线=EXPMA(收盘/均价,20); 拉=CROSS(主力,1.02); 冲=CROSS(主力,1.04)
5. 买入=LONGCROSS(支撑,收盘,2) 即支撑<收盘连续2分钟后收盘<=支撑转收回;
   卖出=LONGCROSS(收盘,阻力,2) 即收盘<阻力连续2分钟后收盘>=阻力
6. 资金流 A1=(分钟量/收盘)/3, A1>40 且价涨=大买, A1>40 价跌=大卖, 其余小买/小卖
7. 昨收取日线窗口最后一根 prev_close/close; 缺失用首分钟 open 兜底
8. 风险提示: 分时信号为盘中动态标记, 仅技术参考, 不构成投资建议; 历史表现不代表未来收益
"""


def _resolve_prev_close(daily, symbols):
    """从注入的日线窗口取每标的昨收 {symbol: float}。兼容 prev_close/close。"""
    out = {}
    if daily is None or daily.is_empty():
        return out
    try:
        d = daily.sort(["symbol", "date"]) if "date" in daily.columns else daily
        for sym in symbols:
            sub = d.filter(pl.col("symbol") == sym)
            if sub.is_empty():
                continue
            if "prev_close" in sub.columns:
                val = sub["prev_close"].drop_nulls()
                if len(val):
                    out[sym] = float(val[-1])
                    continue
            if "close" in sub.columns:
                val = sub["close"].drop_nulls()
                if len(val):
                    out[sym] = float(val[-1])
    except Exception:
        return out
    return out


def filter_minute_history(df: pl.DataFrame, params: dict, daily=None) -> pl.DataFrame:
    if df.is_empty() or "datetime" not in df.columns:
        return df
    df = df.sort(["symbol", "datetime"])
    by = "symbol"
    symbols = df["symbol"].unique().to_list()
    prev_map = _resolve_prev_close(daily, symbols)

    c = pl.col("close")
    h = pl.col("high")
    lo = pl.col("low")
    v = pl.col("volume")
    amt = pl.col("amount")

    # 昨收: 注入优先, 否则用首分钟 open 兜底
    prev_expr = pl.col("open").first().over(by)
    df = df.with_columns(prev_expr.alias("_prev_close"))
    if prev_map:
        pc_series = df["symbol"].map_elements(lambda s: prev_map.get(s), return_dtype=pl.Float64)
        # 用映射值覆盖（非空处）
        df = df.with_columns(
            pl.when(pl.Series("_pc_override", pc_series).is_not_null())
              .then(pl.Series("_pc_override", pc_series))
              .otherwise(pl.col("_prev_close"))
              .alias("_prev_close")
        )

    # H1/L1/P1 与支撑阻力（按标的分组聚合全局高低）
    df = df.with_columns([
        pl.max_horizontal(pl.col("_prev_close"), h).alias("_hi"),
        pl.min_horizontal(pl.col("_prev_close"), lo).alias("_low"),
    ])
    df = df.with_columns([
        pl.col("_hi").max().over(by).alias("_H1"),
        pl.col("_low").min().over(by).alias("_L1"),
    ])
    df = df.with_columns((pl.col("_H1") - pl.col("_L1")).alias("_P1"))
    df = df.with_columns([
        (pl.col("_L1") + pl.col("_P1") * 8 / 9).round(2).alias("_resistance"),
        (pl.col("_L1") + pl.col("_P1") * 0.5 / 9).round(2).alias("_support"),
    ])

    # 累计量额 -> 均价 -> 主力资金线 EXPMA20
    cum_v = v.cum_sum().over(by)
    cum_a = amt.cum_sum().over(by)
    df = df.with_columns([
        cum_v.alias("_cum_v"), cum_a.alias("_cum_a"),
    ])
    avg = pl.when(pl.col("_cum_v") * 100 > 0)
    avg = avg.then(pl.col("_cum_a") / (pl.col("_cum_v") * 100)).otherwise(pl.col("_prev_close"))
    df = df.with_columns(avg.alias("_avg"))
    ratio = pl.when(pl.col("_avg") > 0).then(c / pl.col("_avg")).otherwise(1.0)
    df = df.with_columns(ratio.alias("_ratio"))
    df = df.with_columns(
        pl.col("_ratio").ewm_mean(span=20, adjust=False).over(by).alias("_main_fund")
    )

    # CROSS(主力,阈值): 前值<=阈值 且 当期>阈值
    df = df.with_columns([
        ((pl.col("_main_fund").shift(1).over(by) <= 1.02)
         & (pl.col("_main_fund") > 1.02)).alias("_pull"),
        ((pl.col("_main_fund").shift(1).over(by) <= 1.04)
         & (pl.col("_main_fund") > 1.04)).alias("_rush"),
    ])

    # LONGCROSS(A,B,N): A<B 连续 N 周期后当期 A>=B。
    # 买入: LONGCROSS(支撑,收盘,2) -> 支撑<收盘连续2分钟后 支撑>=收盘
    buy_lc = (
        (pl.col("_support").shift(1).over(by) < c.shift(1).over(by))
        & (pl.col("_support").shift(2).over(by) < c.shift(2).over(by))
        & (pl.col("_support") >= c)
    )
    # 卖出: LONGCROSS(收盘,阻力,2) -> 收盘<阻力连续2分钟后 收盘>=阻力
    sell_lc = (
        (c.shift(1).over(by) < pl.col("_resistance").shift(1).over(by))
        & (c.shift(2).over(by) < pl.col("_resistance").shift(2).over(by))
        & (c >= pl.col("_resistance"))
    )
    df = df.with_columns([buy_lc.alias("_buy"), sell_lc.alias("_sell")])

    # 资金流四分类（累计比例，仅作标记统计，不影响选股）
    a1 = (v / c) / 3
    up = c > c.shift(1).over(by)
    df = df.with_columns(a1.alias("_a1"), up.fill_null(False).alias("_up"))

    # 每标的一行: 返回当日是否出现买/卖/拉/冲 任一信号 + 关键数值
    hit = pl.col("_buy") | pl.col("_sell") | pl.col("_pull") | pl.col("_rush")
    out = df.filter(hit.fill_null(False)).group_by(by).agg([
        pl.col("close").last().alias("close"),
        pl.col("datetime").last().alias("last_datetime"),
        pl.col("_buy").any().alias("sig_buy"),
        pl.col("_sell").any().alias("sig_sell"),
        pl.col("_pull").any().alias("sig_pull"),
        pl.col("_rush").any().alias("sig_rush"),
        pl.col("_support").last().alias("support"),
        pl.col("_resistance").last().alias("resistance"),
        pl.col("_main_fund").last().alias("main_fund"),
    ])
    # 无信号的标的也返回一行（close/last_datetime 齐备，信号列 False），便于选股框架统一处理
    all_syms = df.group_by(by).agg([
        pl.col("close").last().alias("close"),
        pl.col("datetime").last().alias("last_datetime"),
    ])
    out = all_syms.join(out.select([by, "sig_buy", "sig_sell", "sig_pull", "sig_rush",
                                    "support", "resistance", "main_fund"]),
                        on=by, how="left")
    sig_cols = ["sig_buy", "sig_sell", "sig_pull", "sig_rush"]
    for col in sig_cols:
        out = out.with_columns(pl.col(col).fill_null(False).alias(col))
    # 默认选中当日出现任意信号的标的（买卖/拉冲）
    any_sig = out["sig_buy"] | out["sig_sell"] | out["sig_pull"] | out["sig_rush"]
    return out.filter(any_sig)
