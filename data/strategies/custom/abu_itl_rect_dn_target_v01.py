"""abu 下跌矩形达成下跌目标 → TSP 近似选股策略 v0.1

重要前提: 本类"交织策略"在 abu 开源仓库(GitHub bbfamily/abu)中没有源码, 仅为 abuquant.com 网站展示页的组合策略; 其核心算法(缠论/谐波/波浪/形态识别)未开源。
本文件是用基础技术组件(均线/趋势线/K线形态)近似重建, 非原版复现, 与原策略存在口径与逻辑差异, 仅作技术形态标记研究。
风险: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益。
"""
import polars as pl

META = {
    "id": "abu_itl_rect_dn_target_v01",
    "name": "abu下跌矩形达成近似 v0.1",
    "description": "图形交织近似: 近20日箱体幅度<8%且收盘跌破箱体下沿, 标记达成命中行(非原版)",
    "tags": ['abu交织近似', '图形交织图形', '下跌矩形', '破位'],
    "asset_types": ["stock"], "timeframes": ["1d"],
    "basic_filter": {"price_min": 3, "price_max": 200, "market_cap_min": 20e8,
                     "amount_min": 0.5e8, "exclude_st": True, "exclude_new_days": 60},
    "params": [
        {"id": "box_win", "label": "箱体窗口(日)", "type": "int",
         "default": 20, "min": 5, "max": 60, "step": 1},
        {"id": "box_pct", "label": "箱体幅度阈值(%)", "type": "float",
         "default": 8.0, "min": 2.0, "max": 20.0, "step": 1.0},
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
    重要前提: abu 交织策略无开源源码, 核心缠论/谐波/波浪/形态模型未开源; 本策略用 HHV/LLV 箱体近似, 非原版复现。
    1. hh20/ll20 = high.rolling_max(box_win)/low.rolling_min(box_win).over(symbol)
    2. 箱体: (hh20-ll20)/ll20 < box_pct/100
    3. 达成: close < ll20.shift(1).over(symbol) (跌破箱体下沿)
    4. 命中行为技术标记, 不臆造成交价与收益
    5. 风险提示: 个人研究用技术标记, 不构成投资建议; 历史表现不代表未来收益
"""


def filter_history(df: pl.DataFrame, params: dict) -> pl.DataFrame:
    if df.is_empty() or "date" not in df.columns:
        return df
    box_win = int(params.get("box_win", 20))
    box_pct = float(params.get("box_pct", 8.0))
    df = df.sort(["symbol", "date"])
    by = "symbol"
    c = pl.col("close"); h = pl.col("high"); lo = pl.col("low"); o = pl.col("open"); v = pl.col("volume")
    prev_c = c.shift(1).over(by)
    hh = h.rolling_max(window_size=box_win).over(by)
    ll = lo.rolling_min(window_size=box_win).over(by)
    box = ((hh - ll) / ll) < (box_pct / 100.0)
    sig = box & (c < ll.shift(1).over(by))
    return df.filter(sig.fill_null(False))
