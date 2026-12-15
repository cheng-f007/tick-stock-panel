"""扶摇特色数据服务层 — 竞价 / 涨跌停 / 异动 / 热榜。

设计原则:
  - 只读透传: 调用 fuyao 插件 provider 的只读方法, 不写库、不改策略、不碰前端。
  - 复用凭据: provider 由 app.data_providers.custom 统一加载, 复用 secrets.json 的
    fuyao_api_key, 无新增密钥配置。
  - 错误兜底: 上游不可用/未配置/参数错误时返回结构化 dict(state/error), 不抛 500。
  - 时间口径: 日期字符串(yyyy-MM-dd) → Asia/Shanghai 00:00 的 epoch ms, 与项目
    现有 *ms 字段口径一致 (fuyao client 约定)。

调用方: app/api/fuyao_extras.py (只读 API)。
"""
from __future__ import annotations

import logging
import time as _time
from datetime import date, datetime, timedelta, timezone

from app.plugins.fuyao.client import FuyaoError

logger = logging.getLogger(__name__)

_CN_TZ = timezone(timedelta(hours=8))
# 扶摇 code=4001(限流)时的一次退避重试: 系统本身每 10s 轮询行情, 特色接口若与
# 轮询撞车会偶发 4001。短退避再试一次可消除绝大多数偶发失败, 且不引入常驻节流器。
_RETRY_4001_S = 2.0


def _provider():
    """复用现有 fuyao 插件实例 (与 dragon_tiger.py / auction_benchmark.py 同范式)。"""
    try:
        from app.data_providers import custom as custom_sources

        if not custom_sources.is_custom_provider("fuyao"):
            return None
        return custom_sources.get_provider("fuyao")
    except Exception as e:  # noqa: BLE001
        logger.warning("fuyao provider 不可用: %s", e)
        return None


def _unavailable() -> dict:
    return {"state": "source_unavailable", "message": "扶摇数据源未配置或不可用"}


def _date_to_ms(d: str | None) -> int | None:
    """yyyy-MM-dd → Asia/Shanghai 当日 00:00 的 epoch ms; 空返回 None(由服务端取当日)。"""
    if not d:
        return None
    try:
        parsed = date.fromisoformat(d)
    except ValueError:
        return None
    return int(datetime(parsed.year, parsed.month, parsed.day, tzinfo=_CN_TZ).timestamp() * 1000)


def _call(method: str, *args, **kwargs) -> dict:
    """统一调用入口: provider 缺失 / 上游错误 → 结构化 dict; 成功 → 附加 state=ok。

    这批只读接口实现在 FuyaoClient 上 (非路由数据集), 经 provider._get_client()
    取得同一 client 实例复用鉴权与连接池, 不在 provider 逐个加转发方法。
    """
    provider = _provider()
    if provider is None:
        return _unavailable()
    try:
        get_client = getattr(provider, "_get_client", None)
        if get_client is None:
            return _unavailable()
        client = get_client()
        try:
            data = getattr(client, method)(*args, **kwargs)
        except FuyaoError as e:
            # 仅对限流(code=4001)做一次退避重试; 其它错误直接结构化返回
            if getattr(e, "code", None) == 4001:
                _time.sleep(_RETRY_4001_S)
                data = getattr(client, method)(*args, **kwargs)
            else:
                raise
    except Exception as e:  # noqa: BLE001
        if isinstance(e, FuyaoError):
            return {
                "state": "error",
                "message": str(e),
                "code": getattr(e, "code", None),
                "api_message": getattr(e, "api_message", None),
            }
        logger.warning("fuyao_extras.%s 失败: %s", method, e)
        return {"state": "error", "message": f"{type(e).__name__}: {e}"}
    if not isinstance(data, dict):
        data = {}
    return {"state": "ok", **data}


# ---- 竞价 ----
def auction_snapshot(thscodes: list[str], stage: str = "final") -> dict:
    return _call("auction_snapshot", thscodes, stage)


def auction_opportunities(
    date_str: str | None = None,
    market: str = "a_share",
    exclude_st: bool = False,
    page: int = 1,
    size: int = 20,
) -> dict:
    return _call("auction_opportunities", date_str, market, exclude_st, page, size)


def auction_opportunity_dates() -> dict:
    return _call("auction_opportunity_dates")


# ---- 涨跌停 / 连板 ----
def limit_up_pool(date_str: str | None = None, page: int = 1, size: int = 50) -> dict:
    return _call("limit_up_pool", _date_to_ms(date_str), page, size)


def limit_down_pool(date_str: str | None = None, page: int = 1, size: int = 50) -> dict:
    return _call("limit_down_pool", _date_to_ms(date_str), page, size)


def limit_break_pool(date_str: str | None = None, page: int = 1, size: int = 50) -> dict:
    return _call("limit_break_pool", _date_to_ms(date_str), page, size)


def limit_up_ladder() -> dict:
    return _call("limit_up_ladder")


def limit_up_statistics() -> dict:
    return _call("limit_up_statistics")


# ---- 异动 ----
def anomaly_analysis_list(tag_codes: str | None = None) -> dict:
    return _call("anomaly_analysis_list", tag_codes)


def anomaly_analysis_stock(thscodes: list[str]) -> dict:
    return _call("anomaly_analysis_stock", thscodes)


def abnormal_monitor_list() -> dict:
    return _call("abnormal_monitor_list")


# ---- 热榜 / 标的检索 ----
def hot_list(kind: str = "hot", period: str = "day", limit: int = 30) -> dict:
    return _call("hot_list", kind, period, limit)


def hot_list_history(date_str: str) -> dict:
    return _call("hot_list_history", date_str)


def hot_stock_rank_trend(thscode: str, start_date: str, end_date: str) -> dict:
    return _call("hot_stock_rank_trend", thscode, start_date, end_date)


def ticker_search(q: str) -> dict:
    return _call("ticker_search", q)
