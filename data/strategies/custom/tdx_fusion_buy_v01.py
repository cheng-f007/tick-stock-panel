"""通达信 10 公式融合买入信号 v0.1

来源: indicators/ 下 10 个 TXT 公式的买入信号汇总 (用户要求的融合信号)
融合机制: 9 个可转译公式的买入信号等权投票, >=min_votes 票输出买入。
排除: 分时主图(依赖 DYNAINFO 分钟动态行情, 日线策略帧无此数据, 暂不参与融合)。
降级参与: 多维起爆(逆势买点因缺 INDEXC 暂缺, 以量能+发散两买点参与投票)。
"""
import polars as pl

META = {
    "id": "tdx_fusion_buy_v01",
    "name": "通达信融合买入 v0.1",
    "description": "10公式买入信号等权投票: >=阈值票共振输出买入, 默认5/9票",
    "tags": ["通达信融合", "多信号投票", "买入"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "min_votes", "label": "最少买入票数(共9票)", "type": "int",
         "default": 4, "min": 1, "max": 9, "step": 1},
    ],
    "scoring": {"change_pct": 0.4, "vol_ratio_5d": 0.3, "momentum_5d": 0.3},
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
1. 9个公式买入信号等权投票(每个1票), 达到 min_votes(默认4) 票则入选
2. 语义完全一致的信号(5票): 双信号共振/资金动能/趋势共振/主力捉妖/三指共振(严格档)
3. 降级近似的信号(3票): 多维起爆(缺INDEXC, 仅量能+发散)/GS主升(EMA20近似生命线)/GS机构活跃度(MX简化)
4. 顶底风向标用9因子核心子集(去掉RSI/龙凤/MTM/主力散户, 保留MACD/KD/BBI/多空主力)
5. 不参与: 分时主图(分钟DYNAINFO, 日线不可用)
6. ⚠️ 因含降级信号, 融合结果与逐公式独立运行不完全等价; 降级信号不影响前5票的一致性
7. 风险提示: 多信号共振不等于必然上涨, 不构成投资建议; 历史表现不代表未来收益
"""


def _sma(e: pl.Expr, n: int, m: int, by: str) -> pl.Expr:
    return e.ewm_mean(alpha=m / n, adjust=False).over(by)


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    min_votes = int(params.get("min_votes", 5))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low")
    o = pl.col("open"); v = pl.col("volume")
    prev_c = c.shift(1).over(by)
    raw = ((c - o) / o) * (v / pl.col("float_shares")) * 1000.0

    votes = []

    # 1 双信号共振
    m1 = raw.ewm_mean(span=5, adjust=False).over(by)
    e1 = m1.ewm_mean(span=13, adjust=False).over(by)
    m2 = raw.ewm_mean(span=3, adjust=False).over(by)
    mid20 = c.ewm_mean(span=20, adjust=False).over(by)
    vma5 = v.rolling_mean(window_size=5).over(by)
    b1 = ((m1.shift(1).over(by) <= e1.shift(1).over(by)) & (m1 > e1) & (m1 > 0))
    b2 = ((c.shift(1).over(by) <= mid20.shift(1).over(by)) & (c > mid20) & (m2 > 0) & (v > vma5))
    votes.append((b1 & b2).cast(pl.Int64))

    # 2 三指共振(简化为严格档核心, 容错逻辑见单独策略)
    rsv6 = (c - lo.rolling_min(window_size=6).over(by)) / (h.rolling_max(window_size=6).over(by) - lo.rolling_min(window_size=6).over(by)) * 100
    k6 = _sma(rsv6, 3, 1, by); d6 = _sma(k6, 3, 1, by); j6 = 3*k6 - 2*d6
    f6 = j6.ewm_mean(span=5, adjust=False).over(by); s6 = f6.ewm_mean(span=9, adjust=False).over(by)
    mom_ok = ((f6.shift(1).over(by) <= s6.shift(1).over(by)) & (f6 > s6)) & ((f6 - s6) > 0)
    e13 = m1.ewm_mean(span=13, adjust=False).over(by)
    fund_ok = ((m1.shift(1).over(by) <= e13.shift(1).over(by)) & (m1 > e13)) & (m1 > 0)
    trend = ((c.shift(1).over(by) <= mid20.shift(1).over(by)) & (c > mid20)).shift(1).over(by) \
        & (c > mid20) & (m2 > 0) & (v > vma5)
    votes.append((trend & mom_ok & fund_ok).cast(pl.Int64))

    # 3 资金动能(主力爆发)
    votes.append(((m1.shift(1).over(by) <= e1.shift(1).over(by)) & (m1 > e1) & (m1 > 0)).cast(pl.Int64))

    # 4 趋势共振(起爆) - 复用RSV6的KDJ
    votes.append(mom_ok.cast(pl.Int64))

    # 5 主力捉妖(买)
    votes.append((((c.shift(1).over(by) <= mid20.shift(1).over(by)) & (c > mid20)) & (m2 > 0) & (v > vma5)).cast(pl.Int64))

    # 6 多维起爆(量能+发散, 部分)
    ma5 = c.rolling_mean(window_size=5).over(by); ma10 = c.rolling_mean(window_size=10).over(by)
    ma20 = c.rolling_mean(window_size=20).over(by); ma60 = c.rolling_mean(window_size=60).over(by)
    vma5p = v.rolling_mean(window_size=5).shift(1).over(by)
    shrink = (v < vma5p).cast(pl.Int64).rolling_sum(window_size=10).over(by)
    vol_buy = (shrink >= 3) & (v > vma5p*2) & (c > o) & (c > h.rolling_max(window_size=20).shift(1).over(by))
    dif = c.ewm_mean(span=12, adjust=False).over(by) - c.ewm_mean(span=26, adjust=False).over(by)
    dea = dif.ewm_mean(span=9, adjust=False).over(by)
    fan = (pl.max_horizontal(ma5,ma10,ma20,ma60) - pl.min_horizontal(ma5,ma10,ma20,ma60))/c*100 < 10 \
        & (c > ma20) & (dif > dif.shift(1).over(by)) \
        & (((dif.shift(1).over(by) <= dea.shift(1).over(by)) & (dif > dea))
           | ((ma5.shift(1).over(by) <= ma10.shift(1).over(by)) & (ma5 > ma10)))
    rise5 = (c - c.shift(5).over(by)) / c.shift(5).over(by) * 100
    guard = (rise5 < 20) & (c > ma60)
    votes.append(((vol_buy | fan) & guard).cast(pl.Int64))

    # 7 GS主升(上穿, 用EMA20近似生命线的状态机核心判定)
    attack = (h + lo + 2*o + 6*c) / 10
    life = (c.rolling_mean(window_size=3).over(by) + c.rolling_mean(window_size=7).over(by)
            + c.rolling_mean(window_size=13).over(by) + c.rolling_mean(window_size=27).over(by)) / 4
    votes.append((((attack.shift(1).over(by) <= life.shift(1).over(by)) & (attack > life))).cast(pl.Int64))

    # 8 GS机构活跃度(成妖形态)
    lower = pl.min_horizontal(c,o); upper = pl.max_horizontal(c,o)
    chg = (c - prev_c)/prev_c*100
    mx = pl.max_horizontal(pl.max_horizontal(upper-lo, chg), pl.max_horizontal(c-o+upper-lo, c-o+upper-lo)) * 1.2
    yaoyao = ((c - c.shift(5).over(by))/c.shift(5).over(by)*100 >= 25) \
        & ((c==h) & (chg>=9.9)).cast(pl.Int64).rolling_sum(window_size=3).over(by).ge(2) \
        & (mx>=5).cast(pl.Int64).rolling_sum(window_size=4).over(by).ge(4)
    votes.append(yaoyao.cast(pl.Int64))

    # 9 顶底风向标(启动K核心: MACD8/13 + KD8 + BBI + 主力>散户)
    dif8 = c.ewm_mean(span=8, adjust=False).over(by) - c.ewm_mean(span=13, adjust=False).over(by)
    dea5 = dif8.ewm_mean(span=5, adjust=False).over(by)
    rsv8 = (c - lo.rolling_min(window_size=8).over(by))/(h.rolling_max(window_size=8).over(by)-lo.rolling_min(window_size=8).over(by))*100
    k8 = _sma(rsv8,3,1,by); d8 = _sma(k8,3,1,by)
    bbi = (c.rolling_mean(window_size=3).over(by)+c.rolling_mean(window_size=6).over(by)+c.rolling_mean(window_size=12).over(by)+c.rolling_mean(window_size=24).over(by))/4
    mav = (c*2+h+lo)/4
    sk = mav.ewm_mean(span=13,adjust=False).over(by) - mav.ewm_mean(span=34,adjust=False).over(by)
    sd = sk.ewm_mean(span=5,adjust=False).over(by)
    core = (dif8>dea5) & (k8>d8) & (c>bbi) & (sk>sd)
    votes.append((core & (~core.shift(1).over(by)).fill_null(True)).cast(pl.Int64))

    df = df.with_columns([pl.sum_horizontal(votes).alias("_votes")])
    return df.filter(pl.col("_votes") >= min_votes)
