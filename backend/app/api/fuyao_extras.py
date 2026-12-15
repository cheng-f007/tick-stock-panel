"""扶摇特色数据只读 API — 竞价 / 涨跌停 / 异动 / 热榜。

全部为 GET 只读端点, 数据实时透传自扶摇 (fuyao) 数据源, 复用既有鉴权中间件。
上游不可用时返回结构化 state, 不抛 500。不写库、不改策略、不碰前端。
"""
from __future__ import annotations

from fastapi import APIRouter, Query

from app.services import fuyao_extras as svc

router = APIRouter(prefix="/api/fuyao", tags=["fuyao-extras"])


# ---- 竞价 ----
@router.get("/auction/snapshot")
def auction_snapshot(
    thscodes: str = Query(..., description="A股代码, 逗号分隔, 最多100个, 如 600519.SH,000001.SZ"),
    stage: str = Query("final", pattern="^(live|final)$"),
):
    """集合竞价快照: 竞价价格/涨幅/量额/未匹配量/换手/量比/流通市值。"""
    codes = [c.strip() for c in thscodes.split(",") if c.strip()][:100]
    return svc.auction_snapshot(codes, stage)


@router.get("/auction/opportunities")
def auction_opportunities(
    date: str | None = Query(None, description="yyyy-MM-dd; 省略取默认"),
    market: str = Query("a_share", description="a_share/sh_sz_main/sh_a/sz_a/gem/star"),
    exclude_st: bool = Query(False),
    page: int = Query(1, ge=1, le=1000),
    size: int = Query(20, ge=1, le=20),
):
    """集合竞价个股机会筛选。注意 bid_change_ratio 为小数比例。"""
    return svc.auction_opportunities(date, market, exclude_st, page, size)


@router.get("/auction/dates")
def auction_dates():
    """集合竞价可选交易日期集合。"""
    return svc.auction_opportunity_dates()


# ---- 涨跌停 / 连板 ----
@router.get("/limit-up-pool")
def limit_up_pool(
    date: str | None = Query(None, description="yyyy-MM-dd; 省略取当日"),
    page: int = Query(1, ge=1, le=1000),
    size: int = Query(50, ge=1, le=200),
):
    """涨停/连板股票池: 涨停时间/连板天数/封单额/涨停原因。"""
    return svc.limit_up_pool(date, page, size)


@router.get("/limit-down-pool")
def limit_down_pool(
    date: str | None = Query(None, description="yyyy-MM-dd; 省略取当日"),
    page: int = Query(1, ge=1, le=1000),
    size: int = Query(50, ge=1, le=200),
):
    """跌停股票池。"""
    return svc.limit_down_pool(date, page, size)


@router.get("/limit-break-pool")
def limit_break_pool(
    date: str | None = Query(None, description="yyyy-MM-dd; 省略取当日"),
    page: int = Query(1, ge=1, le=1000),
    size: int = Query(50, ge=1, le=200),
):
    """炸板股票池: 开板次数/首末封板时间/换手率。"""
    return svc.limit_break_pool(date, page, size)


@router.get("/limit-up-ladder")
def limit_up_ladder():
    """近 30 交易日连板梯队矩阵。"""
    return svc.limit_up_ladder()


@router.get("/limit-up-statistics")
def limit_up_statistics():
    """涨停市场统计: 封板率/打开家数/连板档位。"""
    return svc.limit_up_statistics()


# ---- 异动 ----
@router.get("/anomaly/list")
def anomaly_list(
    tag_codes: str | None = Query(
        None,
        description="逗号分隔: LIMIT_UP/LIMIT_DOWN/SHARP_RISE/SHARP_FALL/RAPID_RALLY/RAPID_DECLINE; 省略取全部",
    ),
):
    """当日个股异动原因列表 (含解读内容与关键词, 可作预警依据)。"""
    return svc.anomaly_analysis_list(tag_codes)


@router.get("/anomaly/stock")
def anomaly_stock(
    thscodes: str = Query(..., description="A股代码, 逗号分隔, 最多50个"),
):
    """按代码批量查当日异动原因。"""
    codes = [c.strip() for c in thscodes.split(",") if c.strip()][:50]
    return svc.anomaly_analysis_stock(codes)


@router.get("/abnormal-monitor")
def abnormal_monitor():
    """严重异动与重点监控记录。"""
    return svc.abnormal_monitor_list()


# ---- 热榜 / 标的检索 ----
@router.get("/hot-list")
def hot_list(
    kind: str = Query("hot", pattern="^(hot|skyrocket)$", description="hot=热股榜, skyrocket=飙升榜"),
    period: str = Query("day", pattern="^(day|hour)$"),
    limit: int = Query(30, ge=1, le=100),
):
    """同花顺热榜: 排名/热度值/排名变化/趋势。"""
    return svc.hot_list(kind, period, limit)


@router.get("/hot-list/history")
def hot_list_history(
    date: str = Query(..., description="yyyy-MM-dd, 仅一年内"),
):
    """历史热股排行。"""
    return svc.hot_list_history(date)


@router.get("/hot-list/rank-trend")
def hot_list_rank_trend(
    thscode: str = Query(..., description="如 300034.SZ"),
    start_date: str = Query(..., description="yyyy-MM-dd"),
    end_date: str = Query(..., description="yyyy-MM-dd"),
):
    """个股热榜排名走势 (自然日窗口, 一年内)。"""
    return svc.hot_stock_rank_trend(thscode, start_date, end_date)


@router.get("/ticker/search")
def ticker_search(
    q: str = Query(..., description="thscode/ticker/名称关键字"),
):
    """标的检索: 用于补全快照缺失的中文名。"""
    return svc.ticker_search(q)
