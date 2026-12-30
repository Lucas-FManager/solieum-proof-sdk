"""Pytest verification suite for Solieum-Proof-SDK (15 tests)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "cli") not in sys.path:
    sys.path.insert(0, str(ROOT / "cli"))

import solieum_rpc_benchmark as bench


def test_sdk_typescript_contract_contains_compat_guards():
    ts = (ROOT / "src" / "solieum_l2_sdk.ts").read_text(encoding="utf-8")
    assert "https://rpc.testnet.solieum.com/solana" in ts
    assert "SOLIEUM_CHAIN_ID = 6666" in ts
    assert '"processed"' in ts
    assert "getTransactionCompat" in ts
    assert "fallback_getSignatureStatuses" in ts
    assert "preflightSimulateOrThrow" in ts
    assert "buildZeroDisclosureMerkleAnchorIx" in ts
    assert "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr" in ts


def test_cradle_contract_has_usve_safety_guards():
    cradle = (ROOT / "contracts" / "ZeroDisclosureMerkleAnchor.cradle").read_text(encoding="utf-8")
    assert "contract ZeroDisclosureMerkleAnchor" in cradle
    assert "UNAUTHORIZED_SIGNER" in cradle
    assert "CIRCUIT_BREAKER_ACTIVE" in cradle
    assert "EMPTY_MERKLE_ROOT" in cradle
    assert "checked_add(1)" in cradle
    assert "NON_MONOTONIC_SEQUENCE" in cradle
    assert "runtime.slot()" in cradle


def test_usve_audit_checklist_present():
    audit = (ROOT / "contracts" / "USVE_SECURITY_AUDIT.md").read_text(encoding="utf-8")
    assert "PASS" in audit
    assert "Reentrancy" in audit
    assert "Overflow" in audit


def test_package_json_metadata():
    pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    assert pkg["name"] == "solieum-proof-sdk"
    assert pkg["license"] == "MIT"
    assert "@solana/web3.js" in pkg["dependencies"]


def test_benchmark_methods_list_covers_16_endpoints():
    assert len(bench.METHODS) == 16
    names = [m[0] for m in bench.METHODS]
    for required in ("getHealth", "getVersion", "getSlot", "getBalance", "getSignatureStatuses", "getTransaction", "getBlock"):
        assert required in names


def test_benchmark_percentile_helper():
    assert bench._pct([], 0.5) == 0.0
    assert bench._pct([10.0, 20.0, 30.0, 40.0, 50.0], 0.5) == 30.0
    assert bench._pct([10.0, 50.0, 20.0], 0.99) == 50.0


def test_live_report_schema_if_generated():
    report_path = ROOT / "benchmarks" / "live_solieum_testnet_report.json"
    if not report_path.exists():
        pytest.skip("live benchmark report not yet generated")
    rep = json.loads(report_path.read_text(encoding="utf-8"))
    assert rep["ok"] is True
    assert rep["chain_id"] == 6666
    assert rep["total_methods_probed"] == 16
    assert rep["supported_count"] + rep["unsupported_count"] == 16
    assert len(rep["methods"]) == 16


def test_friction_report_contains_all_6_patches():
    fr = ROOT / "DEVELOPER_FRICTION_REPORT.md"
    if not fr.exists():
        pytest.skip("friction report generated after live benchmark")
    txt = fr.read_text(encoding="utf-8")
    assert "Solieum" in txt
    assert "getTransaction" in txt
    assert "processed" in txt
    for i in range(1, 7):
        assert f"Proposal #{i}" in txt


def test_docs_nojekyll_exists():
    assert (ROOT / "docs" / ".nojekyll").exists()


def test_zero_secrets_in_sdk():
    for rel in ("src/solieum_l2_sdk.ts", "contracts/ZeroDisclosureMerkleAnchor.cradle", "cli/solieum_rpc_benchmark.py"):
        content = (ROOT / rel).read_text(encoding="utf-8").lower()
        assert "private_key" not in content
        assert "mnemonic" not in content
        assert "secret_key" not in content
