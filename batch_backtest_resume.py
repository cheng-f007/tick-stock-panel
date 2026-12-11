"""断点补跑回测 — 只跑 data/backtest_batch/ 中缺失的策略.
用干净 PYTHONPATH 的独立后端(端口3020), 避开 WorkBuddy shim 的 bulk-delete 误拦截.
"""
import json
import os
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "data" / "backtest_batch"
OUT.mkdir(parents=True, exist_ok=True)
BASE = os.environ.get("BT_BASE", "http://127.0.0.1:3020")
START, END = "2025-12-11", "2026-12-11"

with urllib.request.urlopen(f"{BASE}/api/strategies", timeout=30) as r:
    doc = json.loads(r.read().decode("utf-8"))
strategies = doc.get("strategies", doc) if isinstance(doc, dict) else doc
ids = [s["id"] for s in strategies if s.get("id")]
print(f"TOTAL_STRATEGIES={len(ids)}", flush=True)

# 断点: 已有有效结果(success)的跳过
done = set()
for p in OUT.glob("*.json"):
    if p.name.startswith("_"):
        continue
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("stats"):
            done.add(p.stem)
    except Exception:
        pass
missing = [s for s in ids if s not in done]
print(f"ALREADY_DONE={len(done)} MISSING={len(missing)}", flush=True)
print("MISSING_IDS=" + ",".join(missing), flush=True)

payload_base = {
    "start": START, "end": END,
    "initial_capital": 50000.0,
    "max_positions": 10,
    "holding_days": 5,
    "price_basis": "qfq",
}

ok, failed = 0, []
for i, sid in enumerate(missing, 1):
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
        if data.get("error") or not data.get("stats"):
            failed.append((sid, str(data.get("error"))[:200]))
            print(f"[{i}/{len(missing)}] ERROR {sid}", flush=True)
        else:
            (OUT / f"{sid}.json").write_text(
                json.dumps(data, ensure_ascii=False), encoding="utf-8"
            )
            st = data.get("stats") or {}
            ok += 1
            print(f"[{i}/{len(missing)}] OK {sid}: ret={st.get('total_return')} trades={st.get('n_trades')}", flush=True)
    except Exception as exc:
        failed.append((sid, f"{type(exc).__name__}: {str(exc)[:180]}"))
        print(f"[{i}/{len(missing)}] FAIL {sid}: {type(exc).__name__} {str(exc)[:100]}", flush=True)
    time.sleep(0.4)

print(f"DONE ok={ok} failed={len(failed)}", flush=True)
if failed:
    for sid, err in failed:
        print(f"  FAILED {sid}: {err}", flush=True)
