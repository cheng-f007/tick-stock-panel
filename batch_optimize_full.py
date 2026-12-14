"""补全所有策略的收益最大化优化 — 覆盖上次因 min_trades_total=10 被过滤的策略。

与 batch_optimize.py 区别:
  1. BASE 改为 3019 正式后端（3020 临时后端已停），带登录 Cookie 认证（安全加固 M-1 后所有 /api 需会话）
  2. min_trades_total 从 10 放宽到 1 — 上次 active_limit_gene/breakout_new_high_60d/
     rsi_midline_pullback 因分段交易数<10 被判 n_completed=0，本次确保覆盖
  3. 目标 total_return 最大化，周期一年，初始 5 万（与要求一致）
  4. 结果写入 data/optimize_full/，不改任何策略配置
"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "data" / "optimize_full"
OUT.mkdir(parents=True, exist_ok=True)
BASE = "http://127.0.0.1:3019"
START, END = "2025-12-11", "2026-12-11"
MIN_TRADES = 0  # 关闭门槛(<=0): 原 10 导致 3 个零交易策略被过滤; 设为 0 确保覆盖全部 27 个。
                # 注: 零交易策略的"最优参数"是基于退化评分的弱结论, 报告中须标注其无实际成交。
FORCE_RERUN = False  # 断点续跑: 已有结果的策略跳过; 设 True 强制全部重跑
PWD_FILE = ROOT / "data" / "security_fix_backup_20261211" / "_generated_password.txt"

# 登录并持有会话 Cookie；若后端处于无密码本机模式(login 返回 409)，则继续免会话访问。
cj = CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
if PWD_FILE.exists():
    pwd = PWD_FILE.read_text().strip()
    login_req = urllib.request.Request(
        f"{BASE}/api/auth/login",
        data=json.dumps({"password": pwd}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with opener.open(login_req, timeout=30) as r:
            json.loads(r.read().decode("utf-8"))
        print("LOGIN: ok", flush=True)
    except urllib.error.HTTPError as exc:
        if exc.code == 409:
            print("LOGIN: no-password mode (409), continue without session", flush=True)
        else:
            raise
else:
    print("LOGIN: password file missing, continue without session", flush=True)


def build_grid(params):
    grid = {}
    for p in params or []:
        pid = p.get("id")
        if not pid:
            continue
        typ = p.get("type")
        if typ == "bool":
            grid[pid] = [False, True]
        elif typ == "select":
            opts = p.get("options") or []
            vals = [o.get("value") if isinstance(o, dict) else o for o in opts]
            grid[pid] = [v for v in vals if v is not None] or [p.get("default")]
        elif typ in ("float", "int"):
            lo, hi, default = p.get("min"), p.get("max"), p.get("default")
            if lo is None or hi is None:
                grid[pid] = [default]
            else:
                mid = default if default is not None else (lo + hi) / 2
                vals = sorted(set([lo, mid, hi]))
                if typ == "int":
                    vals = [int(v) for v in vals]
                grid[pid] = vals
        else:
            if p.get("default") is not None:
                grid[pid] = [p["default"]]
    return grid


def grid_size(grid):
    n = 1
    for v in grid.values():
        n *= max(len(v), 1)
        if n > 100000:
            return n
    return n


with opener.open(f"{BASE}/api/strategies", timeout=30) as r:
    doc = json.loads(r.read().decode("utf-8"))
strategies = doc.get("strategies", doc) if isinstance(doc, dict) else doc
targets = [s for s in strategies if s.get("params")]
print(f"OPTIMIZABLE={len(targets)}", flush=True)

meta_list = []
for i, s in enumerate(targets, 1):
    sid = s["id"]
    grid = build_grid(s["params"])
    gsize = grid_size(grid)
    qs = {
        "strategy_id": sid,
        "param_grid": json.dumps(grid, ensure_ascii=False),
        "objective": "total_return",
        "direction": "maximize",
        "k_segments": 4,
        "min_trades_total": MIN_TRADES,
        "stage2_top_n": 10,
        "max_workers": 4,
        "start": START,
        "end": END,
        "initial_capital": 50000,
        "max_positions": 10,
        "holding_days": 5,
        "price_basis": "qfq",
    }
    # 断点续跑: 已有有效结果的策略跳过 (除非强制重跑)
    out_file = OUT / f"{sid}.json"
    if out_file.exists() and not FORCE_RERUN:
        prev = json.loads(out_file.read_text(encoding="utf-8"))
        prev_final = next((e for e in prev.get("events", []) if "best_params" in e), None)
        if prev_final is not None:
            print(f"[{i}/{len(targets)}] SKIP {sid} (已有结果)", flush=True)
            continue
    url = f"{BASE}/api/backtest/optimize-robust/stream?" + urllib.parse.urlencode(qs)
    req = urllib.request.Request(url, headers={"Accept": "text/event-stream"})
    events = []
    t0 = time.time()
    try:
        # 单策略读取超时 120s: 防止个别策略 SSE 流挂起阻塞全局(M-3 场景)
        with opener.open(req, timeout=120) as r:
            for raw in r:
                # 硬性看门狗: 单策略累计超过 300s 强制中断, 防止 SSE 持续推 progress 却不结束
                if time.time() - t0 > 300:
                    print(f"[{i}/{len(targets)}] WATCHDOG {sid} 超时300s, 中断", flush=True)
                    raise TimeoutError("single-strategy watchdog 300s")
                line = raw.decode("utf-8", errors="replace").rstrip("\n")
                if line.startswith("data:"):
                    payload = line[5:].strip()
                    if payload:
                        try:
                            ev = json.loads(payload)
                            events.append(ev)
                            if (ev.get("type") in ("done", "error") or "best_params" in ev):
                                break
                        except json.JSONDecodeError:
                            continue
        (OUT / f"{sid}.json").write_text(
            json.dumps({"strategy_id": sid, "grid": grid, "grid_size": gsize,
                        "events": events}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        final = next((e for e in events if "best_params" in e), None)
        best = None
        if final:
            best = {"params": final.get("best_params"), "score": final.get("best_score"),
                    "plateau": final.get("plateau"), "stage2": final.get("stage2"),
                    "n_completed": final.get("n_completed")}
        status = "OK" if best and best.get("params") else "NO_RESULT"
        meta_list.append((sid, gsize, status, str(best)[:500] if best else ""))
        print(f"[{i}/{len(targets)}] {status} {sid} grid={gsize} elapsed={time.time()-t0:.0f}s best={str(best)[:80]}", flush=True)
    except Exception as exc:
        meta_list.append((sid, gsize, f"FAIL {type(exc).__name__}", str(exc)[:200]))
        print(f"[{i}/{len(targets)}] FAIL {sid}: {type(exc).__name__} {str(exc)[:100]}", flush=True)
    time.sleep(0.5)

meta = {"objective": "total_return", "start": START, "end": END,
        "initial_capital": 50000, "min_trades_total": MIN_TRADES, "items": meta_list}
(OUT / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
print("DONE", flush=True)
