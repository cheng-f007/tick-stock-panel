"""暗盘资金流入 v0.1（trade-platform 策略转译）

来源: quant-platform-src/ifind-strategy/ifind_quant_strategy.py 第 397~417 行
      compute_dark_money；原项目中暗盘资金是其他买点的佐证，此处作为独立辅助策略。
提取信号: 暗盘资金3日和>0 且 5日和>0 且 威力值>0。
转译说明: denom=(H-L)*6-abs(C-O), var1=IF(denom>0, amount/denom, 0) 防除零;
          阴阳分支按原代码逐条保留; 威力值使用原项目经验常数 999999995904。
风险提示: 仅技术标记, 不构成投资建议; 历史表现不代表未来收益; 威力常数为原项目经验值, 无金融含义。
"""
import polars as pl

META = {
    "id": "tp_dark_money_v01",
    "name": "暗盘资金流入[辅助] v0.1",
    "description": "trade-platform 转译: 暗盘资金3日/5日净流入为正且威力值>0 (原项目佐证指标)",
    "tags": ["trade-platform转译", "暗盘资金", "资金流", "辅助策略"],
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
1. denom=(H-L)*6-abs(C-O); var1=IF(denom>0, amount/denom, 0) 防除零
2. 阳线: dm=var1*(H-L) - var1*((H-C)+(O-L))
   阴线: dm=var1*((H-O)+(C-L)) - var1*(H-L)
   十字: dm=amount/1.5 - amount/2
3. sum3=SUM(dm,3); sum5=SUM(dm,5); 需用成交额 amount(单位: 元) 口径与原项目一致
4. power=((C-REF(C,1))*999999995904/amount/100) + ((C-O)*999999995904/amount/100) (amount>0 否则0)
5. 买入=sum3>0 且 sum5>0 且 power>0; 原项目中该指标用于佐证其它买点, 非独立交易系统
6. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益;
   常数 999999995904 为原项目经验值, 无公开金融含义, 不应解释为真实资金规模
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open")
    amt = pl.col("amount")
    prev_c = c.shift(1).over(by)
    lc = pl.when(prev_c.is_null()).then(c).otherwise(prev_c)

    denom = (h - lo) * 6.0 - (c - o).abs()
    var1 = pl.when(denom > 0).then(amt / denom).otherwise(0.0).fill_null(0.0)
    dm = (pl.when(c > o).then(var1 * (h - lo) - var1 * ((h - c) + (o - lo)))
           .when(c < o).then(var1 * ((h - o) + (c - lo)) - var1 * (h - lo))
           .otherwise(amt / 1.5 - amt / 2.0))
    sum3 = dm.rolling_sum(window_size=3, min_samples=1).over(by)
    sum5 = dm.rolling_sum(window_size=5, min_samples=1).over(by)
    power = (pl.when(amt > 0)
             .then((c - lc) * 999999995904.0 / amt / 100.0
                   + (c - o) * 999999995904.0 / amt / 100.0)
             .otherwise(0.0)).fill_null(0.0)

    buy = ((sum3 > 0) & (sum5 > 0) & (power > 0))
    return df.filter(buy.fill_null(False))
