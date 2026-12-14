"""验收：用真实日K逐个 evaluate 导入的 GP 指标，确认产出有效数值。

只读验证，不修改指标库。用法:
    PYTHONPATH= backend/.venv/Scripts/python.exe verify_gp_indicators.py [前缀,默认gp_]
"""
from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:3019"
PREFIX = sys.argv[1] if len(sys.argv) > 1 else "gp_"
SYMBOL = "600000.SH"
DAYS = 200


def get_json(path: str) -> dict:
    with urllib.request.urlopen(BASE + path, timeout=60) as r:
        return json.load(r)


def post_json(path: str, body: dict) -> dict:
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def main() -> None:
    lib = get_json("/api/chart-indicators/library")
    defs = [d for d in lib["library"]["definitions"] if d["id"].startswith(PREFIX)]
    print(f"待验收 GP 指标: {len(defs)} 个")
    if not defs:
        print("指标库无 gp_ 前缀定义，请先导入")
        sys.exit(1)

    # 真实日K -> ChartBar 行（time 需 10 位日期）
    kline = get_json("/api/kline/daily?" + urllib.parse.urlencode({"symbol": SYMBOL, "days": DAYS}))
    raw_rows = kline["rows"]
    rows = [
        {
            "time": r["date"],
            "close": r["close"],
            "open": r.get("open"),
            "high": r.get("high"),
            "low": r.get("low"),
            "volume": r.get("volume"),
            "amount": r.get("amount"),
            "turnover_rate": r.get("turnover_rate"),
            "prev_close": r.get("prev_close"),
        }
        for r in raw_rows
    ]
    print(f"真实K线: {SYMBOL} {len(rows)} 根 ({rows[0]['time']} ~ {rows[-1]['time']})")

    ok, fail = [], []
    for d in defs:
        try:
            res = post_json(
                "/api/chart-indicators/evaluate",
                {
                    "symbol": SYMBOL,
                    "timeframe": "daily",
                    "rows": rows,
                    "definitions": [d],
                },
            )
            # 响应结构: {times, results:[{id, outputs:[{key,values}], drawings}], errors, warnings}
            errors = res.get("errors") or []
            results = res.get("results") or []
            result = results[0] if results else {}
            outputs = result.get("outputs", [])
            meaningful = 0
            for o in outputs:
                vals = o.get("values") or []
                finite = [v for v in vals if isinstance(v, (int, float))]
                if finite:
                    meaningful += 1
            drawings = len(result.get("drawings", []))
            detail = f"outputs={len(outputs)} 有值={meaningful} drawings={drawings}"
            if errors:
                fail.append((d["id"], f"ERRORS {str(errors)[:120]}"))
            elif meaningful or drawings:
                ok.append((d["id"], detail))
            else:
                fail.append((d["id"], detail))
        except Exception as exc:
            fail.append((d["id"], f"ERROR {type(exc).__name__}: {str(exc)[:100]}"))

    print(f"\n验收通过 {len(ok)}/{len(defs)}:")
    for sid, detail in ok:
        print(f"  PASS {sid}: {detail}")
    if fail:
        print(f"\n验收失败 {len(fail)}:")
        for sid, detail in fail:
            print(f"  FAIL {sid}: {detail}")


if __name__ == "__main__":
    main()
