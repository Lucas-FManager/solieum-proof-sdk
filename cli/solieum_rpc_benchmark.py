#!/usr/bin/env python3
"""Live Read-Only 16-Method JSON-RPC Compatibility & Latency Probe for Solieum Testnet Delta.

Target RPC: https://rpc.testnet.solieum.com/solana (Chain ID 6666)
Zero private keys, zero transactions signed, zero funds required.
"""

from __future__ import annotations

import json
import statistics
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

RPC_URL = "https://rpc.testnet.solieum.com/solana"
SYSTEM_PROGRAM = "11111111111111111111111111111111"
DUMMY_SIG = "1" * 88  # valid base58 length placeholder for disabled-method probe

METHODS: List[Tuple[str, List[Any], str]] = [
    ("getHealth", [], "Core node liveness"),
    ("getVersion", [], "Node client version"),
    ("getSlot", [{"commitment": "processed"}], "Latest processed slot"),
    ("getSlot", [{"commitment": "confirmed"}], "Latest confirmed slot"),
    ("getSlot", [{"commitment": "finalized"}], "Latest finalized slot"),
    ("getBlockHeight", [{"commitment": "processed"}], "Processed block height"),
    ("getEpochInfo", [], "Epoch schedule & slot index"),
    ("getLatestBlockhash", [{"commitment": "processed"}], "Recent blockhash for tx signing"),
    ("getBalance", [SYSTEM_PROGRAM, {"commitment": "processed"}], "Account lamport balance (processed)"),
    ("getBalance", [SYSTEM_PROGRAM, {"commitment": "confirmed"}], "Account lamport balance (confirmed)"),
    ("getAccountInfo", [SYSTEM_PROGRAM, {"encoding": "base64", "commitment": "processed"}], "Account state fetch"),
    ("getMinimumBalanceForRentExemption", [128], "Rent exemption sizing"),
    ("getRecentPrioritizationFees", [], "Fee market telemetry"),
    ("getSignatureStatuses", [[DUMMY_SIG], {"searchTransactionHistory": True}], "Tx status polling fallback"),
    ("getTransaction", [DUMMY_SIG, {"encoding": "json"}], "Historical tx lookup (Solana standard)"),
    ("getBlock", [1, {"encoding": "json", "maxSupportedTransactionVersion": 0}], "Full block lookup (Solana standard)"),
]


def _rpc_call(rpc_url: str, method: str, params: List[Any], timeout: float = 6.0) -> Tuple[bool, float, Any, Optional[Dict[str, Any]]]:
    payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode("utf-8")
    req = urllib.request.Request(
        rpc_url,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "SolieumProofSDK-Benchmark/1.0"},
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
        ms = (time.perf_counter() - t0) * 1000.0
        data = json.loads(raw)
        if "error" in data and data["error"] is not None:
            return False, ms, None, data["error"]
        return True, ms, data.get("result"), None
    except urllib.error.HTTPError as exc:
        ms = (time.perf_counter() - t0) * 1000.0
        return False, ms, None, {"code": exc.code, "message": f"HTTP {exc.code}: {exc.reason}"}
    except Exception as exc:
        ms = (time.perf_counter() - t0) * 1000.0
        return False, ms, None, {"code": -1, "message": str(exc)}


def _pct(values: List[float], q: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int(round((len(s) - 1) * q))))
    return round(s[idx], 2)


def run_benchmark(rpc_url: str = RPC_URL, samples: int = 3) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    commitments: Dict[str, Any] = {}

    for method, params, desc in METHODS:
        latencies: List[float] = []
        last_ok = False
        last_res: Any = None
        last_err: Optional[Dict[str, Any]] = None
        for _ in range(max(1, samples)):
            ok, ms, res, err = _rpc_call(rpc_url, method, params)
            latencies.append(ms)
            last_ok, last_res, last_err = ok, res, err
        label = method
        if params and isinstance(params[-1], dict) and "commitment" in params[-1]:
            label = f"{method}({params[-1]['commitment']})"
            if method == "getSlot" and last_ok:
                commitments[params[-1]["commitment"]] = last_res
        elif method == "getSignatureStatuses":
            label = "getSignatureStatuses(history)"

        preview = None
        if last_ok:
            txt = json.dumps(last_res)
            preview = txt[:140] + ("..." if len(txt) > 140 else "")

        rows.append({
            "label": label,
            "method": method,
            "description": desc,
            "supported": bool(last_ok),
            "p50_ms": _pct(latencies, 0.50),
            "p95_ms": _pct(latencies, 0.95),
            "p99_ms": _pct(latencies, 0.99),
            "mean_ms": round(statistics.mean(latencies), 2),
            "result_preview": preview,
            "error": last_err,
        })

    supported_count = sum(1 for r in rows if r["supported"])
    unsupported = [r for r in rows if not r["supported"]]
    return {
        "ok": True,
        "rpc_url": rpc_url,
        "chain_id": 6666,
        "samples_per_method": samples,
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total_methods_probed": len(rows),
        "supported_count": supported_count,
        "unsupported_count": len(unsupported),
        "commitment_slots": commitments,
        "methods": rows,
    }


def main() -> int:
    out_dir = Path(__file__).resolve().parent.parent / "benchmarks"
    out_dir.mkdir(parents=True, exist_ok=True)
    report = run_benchmark()
    out_path = out_dir / "live_solieum_testnet_report.json"
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} ({report['supported_count']}/{report['total_methods_probed']} supported)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
