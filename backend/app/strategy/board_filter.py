"""A 股板块过滤 — 策略引擎与监控中心共用的单一实现。

背景:
  原本板块判断写在 engine.py::_basic_filter_expr 内联, 监控中心要复用时
  若照抄会产生两份口径, 日后代码前缀变更(如新增 301/689)容易漏改一处。
  此模块把「板块名 -> 代码规则」收口为唯一数据源, 两侧共同调用。

语义:
  - boards 为 None / 空列表 -> 不过滤 (返回 None)
  - boards 含未知名称 -> 忽略该名称; 若所有名称都未知 -> 不过滤
  - 多板块之间为「或」关系 (命中任一板块即保留)
  - 仅依据 symbol 列判断, 不依赖 name / 板块字段

预设:
  MAIN_BOARDS = ["沪主板", "深主板"]  即「仅沪深主板」
"""
from __future__ import annotations

import polars as pl

# 全部可选板块 (顺序即 UI 展示顺序)
ALL_BOARDS: tuple[str, ...] = (
    "沪主板", "深主板", "创业板", "科创板", "北交所",
)

# 预设: 仅沪深主板 (剔除创业板/科创板/北交所)
MAIN_BOARDS: tuple[str, ...] = ("沪主板", "深主板")


def boards_expr(boards: list[str] | tuple[str, ...] | None) -> pl.Expr | None:
    """构建板块过滤表达式: 命中 boards 中任一板块即为 True。

    返回 None 表示不过滤 (boards 为空或全部为未知名称)。
    与 engine.py 原内联实现逐条等价:
      沪主板: 60 开头
      深主板: 00 / 001 开头 (001 已被 00 覆盖, 保留以对齐原语义)
      创业板: 300 / 301 / 302 开头
      科创板: 688 / 689 开头
      北交所: 代码以 .BJ 结尾
    """
    if not boards:
        return None
    exprs: list[pl.Expr] = []
    for board in boards:
        if board == "沪主板":
            exprs.append(pl.col("symbol").str.starts_with("60"))
        elif board == "深主板":
            exprs.append(
                pl.col("symbol").str.starts_with("00")
                | pl.col("symbol").str.starts_with("001")
            )
        elif board == "创业板":
            exprs.append(
                pl.col("symbol").str.starts_with("300")
                | pl.col("symbol").str.starts_with("301")
                | pl.col("symbol").str.starts_with("302")
            )
        elif board == "科创板":
            exprs.append(
                pl.col("symbol").str.starts_with("688")
                | pl.col("symbol").str.starts_with("689")
            )
        elif board == "北交所":
            exprs.append(pl.col("symbol").str.contains(r"\.BJ$"))
    if not exprs:
        return None
    return pl.any_horizontal(exprs)


def excluded_boards_expr(exclude: list[str] | tuple[str, ...] | None) -> pl.Expr | None:
    """构建「剔除指定板块」掩码: 命中 exclude 中任一板块则为 False。

    与 boards_expr 共用同一套代码规则 (经 boards_expr 取反), 保证口径一致。
    典型用法: 排除创业板/科创板/北交所 → 只留沪深主板。
    返回 None 表示不剔除 (exclude 为空)。
    """
    if not exclude:
        return None
    keep = boards_expr(exclude)
    if keep is None:
        return None
    return ~keep


def symbol_not_in_boards(symbol: str, exclude: list[str] | tuple[str, ...] | None) -> bool:
    """单个代码是否未被 exclude 中任一板块剔除 (纯 Python 版)。

    与 excluded_boards_expr / symbol_in_boards 共用代码规则, 供 dict 行数据使用。
    """
    if not exclude:
        return True
    return not symbol_in_boards(symbol, exclude)


def symbol_in_boards(symbol: str, boards: list[str] | tuple[str, ...] | None) -> bool:
    """判断单个代码是否属于 boards 中任一板块 (纯 Python 版)。

    与 boards_expr 共用同一套代码规则, 供 dict 行数据 (异动监控 rows) 使用。
    boards 为空 → 不过滤, 返回 True。
    """
    if not boards:
        return True
    sym = str(symbol)
    for board in boards:
        if board == "沪主板" and sym.startswith("60"):
            return True
        if board == "深主板" and (sym.startswith("00") or sym.startswith("001")):
            return True
        if board == "创业板" and sym.startswith(("300", "301", "302")):
            return True
        if board == "科创板" and sym.startswith(("688", "689")):
            return True
        if board == "北交所" and sym.endswith(".BJ"):
            return True
    return False
