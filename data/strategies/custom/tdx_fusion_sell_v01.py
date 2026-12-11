"""通达信 10 公式融合卖出信号 v0.1

来源: indicators/ 公式中明确定义的卖出信号汇总 (用户要求的融合信号)
说明: 10 个公式中只有 4 个定义了卖出信号, 本策略汇总这 4 个等权投票,
  >=min_votes(默认2) 票输出卖出预警。其余 5 个公式只有买入信号, 不参与卖出投票。
参与卖出: 资金动能(恐慌出逃) / 趋势共振(风险) / 主力捉妖(卖) / 顶底风向标(顶信号)
"""
import polars as pl

META = {
    "id": "tdx_fusion_sell_v01",
    "name": "通达信融合卖出 v0.1",
    "description": "4公式卖出信号等权投票: >=阈值票输出卖出预警, 默认2/4票",
    "tags": ["通达信融合", "多信号投票", "卖出", "风控"],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": False, "exclude_new_days": 0},
    "params": [
        {"id": "min_votes", "label": "最少卖出票数(共4票)", "type": "int",
         "default": 2, "min": 1, "max": 4, "step": 1},
    ],
    "scoring": {"change_pct": 0.5, "vol_ratio_5d": 0.5},
    "order_by": "score", "descending": False, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 80
REQUIRED_FEATURES = {"float_shares"}
ENTRY_SIGNALS = []
EXIT_SIGNALS = []
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 10

RULES = """
1. 卖出票1(资金动能): 动能下穿均势 或 动能跌破0 (ZY1_卖 ★恐慌出逃)
2. 卖出票2(趋势共振): 慢线下穿快线 (ZY2_卖 ★风险)
3. 卖出票3(主力捉妖): 收盘下穿中轨 或 资金<-5 (ZY3_卖)
4. 卖出票4(顶底风向标): 信号触发日消失的次日 (顶信号)
5. 达 min_votes(默认2) 票输出卖出预警; 本策略用于持仓风险提示, 非自动下单
6. 风险提示: 卖出信号仅为技术标记, 不构成投资建议; 请结合仓位与大盘环境人工决策
"""


def _sma(e: pl.Expr, n: int, m: int, by: str) -> pl.Expr:
    return e.ewm_mean(alpha=m / n, adjust=False).over(by)


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    min_votes = int(params.get("min_votes", 2))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open"); v = pl.col("volume")
    prev_c = c.shift(1).over(by)
    raw = ((c - o) / o) * (v / pl.col("float_shares")) * 1000.0
    m1 = raw.ewm_mean(span=5, adjust=False).over(by)
    e1 = m1.ewm_mean(span=13, adjust=False).over(by)
    m3 = raw.ewm_mean(span=3, adjust=False).over(by)
    mid20 = c.ewm_mean(span=20, adjust=False).over(by)

    votes = []
    # 1 资金动能: CROSS(均势,动能) OR CROSS(0,动能)
    sell1 = ((e1.shift(1).over(by) <= m1.shift(1).over(by)) & (e1 > m1)) \
        | ((pl.lit(0.0) <= m1.shift(1).over(by)) & (pl.lit(0.0) > m1))
    votes.append(sell1.cast(pl.Int64))

    # 2 趋势共振: CROSS(慢线,快线)
    rsv6 = (c - lo.rolling_min(window_size=6).over(by))/(h.rolling_max(window_size=6).over(by)-lo.rolling_min(window_size=6).over(by))*100
    k6 = _sma(rsv6,3,1,by); d6 = _sma(k6,3,1,by); j6 = 3*k6-2*d6
    f6 = j6.ewm_mean(span=5,adjust=False).over(by); s6 = f6.ewm_mean(span=9,adjust=False).over(by)
    sell2 = (s6.shift(1).over(by) <= f6.shift(1).over(by)) & (s6 > f6)
    votes.append(sell2.cast(pl.Int64))

    # 3 主力捉妖: CROSS(中轨,C) OR 资金<-5
    sell3 = ((mid20.shift(1).over(by) <= c.shift(1).over(by)) & (mid20 > c)) | (m3 < -5)
    votes.append(sell3.cast(pl.Int64))

    # 4 顶底风向标: 9因子共振消失次日(顶)
    dif8 = c.ewm_mean(span=8,adjust=False).over(by) - c.ewm_mean(span=13,adjust=False).over(by)
    dea5 = dif8.ewm_mean(span=5,adjust=False).over(by)
    rsv8 = (c - lo.rolling_min(window_size=8).over(by))/(h.rolling_max(window_size=8).over(by)-lo.rolling_min(window_size=8).over(by))*100
    k8 = _sma(rsv8,3,1,by); d8 = _sma(k8,3,1,by)
    bbi = (c.rolling_mean(window_size=3).over(by)+c.rolling_mean(window_size=6).over(by)+c.rolling_mean(window_size=12).over(by)+c.rolling_mean(window_size=24).over(by))/4
    mav = (c*2+h+lo)/4
    sk = mav.ewm_mean(span=13,adjust=False).over(by)-mav.ewm_mean(span=34,adjust=False).over(by)
    sd = sk.ewm_mean(span=5,adjust=False).over(by)
    up = (c-prev_c).clip(lower_bound=0); ab = (c-prev_c).abs()
    cba1 = _sma(up,5,1,by)/_sma(ab,5,1,by); cba2 = _sma(up,13,1,by)/_sma(ab,13,1,by)
    trigger = (dif8>dea5)&(k8>d8)&(cba1>cba2)&(c>bbi)&(sk>sd)
    top_signal = trigger.shift(1).over(by) & (~trigger)
    votes.append(top_signal.cast(pl.Int64))

    df = df.with_columns([pl.sum_horizontal(votes).alias("_votes")])
    return df.filter(pl.col("_votes") >= min_votes)
