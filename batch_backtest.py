"""批量回测所有策略 — 周期一年, 初始资金 50000.
结果保存到 data/backtest_batch/，不改任何策略配置。
"""
import json
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "data" / "backtest_batch"
OUT.mkdir(parents=True, exist_ok=True)
BASE = "http://127.0.0.1:3019"
START, END = "2025-12-11", "2026-12-11"

# 策略列表
with urllib.request.urlopen(f"{BASE}/api/strategies", timeout=30) as r:
    doc = json.loads(r.read().decode("utf-8"))
strategies = doc.get("strategies", doc) if isinstance(doc, dict) else doc
ids = [s["id"] for s in strategies if s.get("id")]
print(f"TOTAL_STRATEGIES={len(ids)}", flush=True)

payload_base = {
    "start": START, "end": END,
    "initial_capital": 50000.0,
    "max_positions": 10,
    "holding_days": 5,
    "price_basis": "qfq",
}

results = []
failed = []
for i, sid in enumerate(ids, 1):
    payload = dict(payload_base, strategy_id=sid)
    req = urllib.request.Request(
        f"{BASE}/api/backtest/strategy/run",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            data = json.loads(r.read().decode("utf-8"))
        if data.get("error"):
            failed.append((sid, str(data["error"])[:200]))
            print(f"[{i}/{len(ids)}] ERROR {sid}: {str(data['error'])[:100]}", flush=True)
        else:
            (OUT / f"{sid}.json").write_text(
                json.dumps(data, ensure_ascii=False), encoding="utf-8"
            )
            st = data.get("stats") or {}
            results.append(sid)
            print(f"[{i}/{len(ids)}] OK {sid}: ret={st.get('total_return')} trades={st.get('n_trades')}", flush=True)
    except Exception as exc:
        failed.append((sid, f"{type(exc).__name__}: {str(exc)[:180]}"))
        print(f"[{i}/{len(ids)}] FAIL {sid}: {type(exc).__name__} {str(exc)[:100]}", flush=True)
    time.sleep(0.5)

meta = {"total": len(ids), "success": len(results), "failed": failed,
        "start": START, "end": END, "initial_capital": 50000}
(OUT / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"DONE success={len(results)} failed={len(failed)}", flush=True)
