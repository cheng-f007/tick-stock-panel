"""abu 多方尖兵 → TSP 近似选股策略 v0.1

重要前提: 本类"交织策略"在 abu 开源仓库(GitHub bbfamily/abu)中没有源码, 仅为 abuquant.com 网站展示页的组合策略; 其核心算法(缠论/谐波/波浪/形态识别)未开源。
本文件是用基础技术组件(均线/趋势线/K线形态)近似重建, 非原版复现, 与原策略存在口径与逻辑差异, 仅作技术形态标记研究。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_kc_up_pioneer_v01",
    "name": "abu多方尖兵近似 v0.1",
    "description": "K线交织近似: 前长阳>3%+近3日小实体整理+今收过整理高点, 标记买入命中行(非原版)",
    "tags": ['abu交织近似', 'K线交织图形', '多方尖兵', '整理突破', '买入'],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "yang_pct", "label": "长阳涨幅(%)", "type": "float",
         "default": 3.0, "min": 1.0, "max": 10.0, "step": 0.5},
        {"id": "body_pct", "label": "小实体阈值(%)", "type": "float",
         "default": 1.5, "min": 0.5, "max": 5.0, "step": 0.5},
    ],
    "scoring": {"change_pct": 0.5, "momentum_5d": 0.5},
    "order_by": "score", "descending": True, "limit": 100,
}
EXECUTION_BACKEND = "python_history_legacy"
LOOKBACK_DAYS = 120
REQUIRED_FEATURES = set()
ENTRY_SIGNALS = []
EXIT_SIGNALS = []
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 15

RULES = """
    重要前提: abu 交织策略无开源源码, 多方尖兵与波浪/缠论/谐波交织判定未开源; 本策略用长阳+小实体整理+突破近似, 非原版复现。
    1. 长阳(t-4): close.shift(4)/close.shift(5)-1 > yang_pct/100 (over symbol)
    2. 整理期(t-3,t-2,t-1)小实体: abs(close.shift(i)-open.shift(i))/close.shift(i) < body_pct/100, i=1,2,3
    3. 今收>整理期高点: close > max(high.shift(1),high.shift(2),high.shift(3)) (pl.max_horizontal)
    4.  offsets 为近似约定, 原版尖兵形态识别未开源, 存在口径差异
    5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    yang_pct = float(params.get("yang_pct", 3.0))
    body_pct = float(params.get("body_pct", 1.5))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open"); v = pl.col("volume")
    prev_c = c.shift(1).over(by)
    b1 = (c.shift(1).over(by) - o.shift(1).over(by)).abs() / c.shift(1).over(by)
    b2 = (c.shift(2).over(by) - o.shift(2).over(by)).abs() / c.shift(2).over(by)
    b3 = (c.shift(3).over(by) - o.shift(3).over(by)).abs() / c.shift(3).over(by)
    long_yang = (c.shift(4).over(by) / c.shift(5).over(by) - 1.0) > (yang_pct / 100.0)
    consol = (b1 < body_pct / 100.0) & (b2 < body_pct / 100.0) & (b3 < body_pct / 100.0)
    rally_high = pl.max_horizontal(h.shift(1).over(by), h.shift(2).over(by), h.shift(3).over(by))
    sig = long_yang & consol & (c > rally_high)
    return df.filter(sig.fill_null(False))
