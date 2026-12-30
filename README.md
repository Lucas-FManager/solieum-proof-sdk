# Solieum-Proof-SDK

> **DoraHacks — Solieum Solana Layer-2 Testnet Builder Bounty** (`Chain ID 6666` · MIT License · `$0.00` Testnet Only)

![Solieum-Proof-SDK Cover](./docs/cover.png)

- **Interactive Benchmark & Demo Video**: [https://lucas-fmanager.github.io/solieum-proof-sdk/](https://lucas-fmanager.github.io/solieum-proof-sdk/)
- **Full Empirical Friction Report (40% Rubric Weight + Friction Prize)**: [`DEVELOPER_FRICTION_REPORT.md`](./DEVELOPER_FRICTION_REPORT.md)
- **Live 48-Probe RPC JSON Data**: [`benchmarks/live_solieum_testnet_report.json`](./benchmarks/live_solieum_testnet_report.json)
- **Author**: Nguyen Cat Luong ([`Lucas-FManager`](https://github.com/Lucas-FManager) · Solana Payout: `AQ5RKHgNyzpet64NZwCkywQ7Ai4EteYHF8PnWdr9Mdv9`)

## What's Inside

1. **Drop-In `@solana/web3.js` L2 Compatibility Wrapper (`src/solieum_l2_sdk.ts`)**:
   - Defaults strictly to `"processed"` commitment (avoiding Solieum's observed **`110`-slot lag** on `"finalized"`).
   - Provides `getTransactionCompat()` falling back automatically from `HTTP 403`-blocked `getTransaction` to `getSignatureStatuses({ searchTransactionHistory: true })` + Explorer link resolution.
   - Adds `preflightSimulateOrThrow()` leveraging Solieum's `0`-SOL failed transaction guarantee.
   - Builds deterministic `ZeroDisclosureMerkleAnchor` instructions anchoring 32-byte SHA-256 OOS proofs.
2. **Solve · Cradle Cross-Chain Contract (`contracts/ZeroDisclosureMerkleAnchor.cradle`)**:
   - Written in CradleScript for `cradle.solvelang.com` with overflow-safe `checked_add(1)`, monotonic anti-replay sequence, explicit signer checks, fail-closed circuit breaker, and USVE audit checklist (`contracts/USVE_SECURITY_AUDIT.md`).
3. **Live 16-Method RPC Diagnostic & Latency Benchmark CLI (`cli/solieum_rpc_benchmark.py`)**:
   - Discovered undocumented `HTTP 403` blocking of `getEpochInfo` alongside `getTransaction`/`getBlock`, verified `getSignatureStatuses` reachability, measured `1,109–1,364 ms p50` APAC latencies, and captured exact `110`-slot finality delta.

## Quickstart

```bash
# Re-run the live 16-method read-only RPC probe against Solieum Testnet Delta
python3 cli/solieum_rpc_benchmark.py

# Run test suite
pytest -q tests
```
