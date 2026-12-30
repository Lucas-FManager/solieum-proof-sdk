# Solieum Testnet Delta — Empirical Developer Friction Report & Patch Proposals

- **Author**: Nguyen Cat Luong ([`Lucas-FManager`](https://github.com/Lucas-FManager) · Isolated Solana Payout Wallet: `AQ5RKHgNyzpet64NZwCkywQ7Ai4EteYHF8PnWdr9Mdv9`)
- **Test Date (UTC)**: `2026-12-30T10:29:26Z`
- **Target Endpoint**: `https://rpc.testnet.solieum.com/solana` (`Chain ID 6666`, `solana-core 1.18.26`, `solieum-node 0.1.0`)
- **Raw Benchmark Artifact**: [`benchmarks/live_solieum_testnet_report.json`](./benchmarks/live_solieum_testnet_report.json)
- **Methodology**: 16 standard `@solana/web3.js` JSON-RPC methods × 3 samples each = **48 live read-only probes** executed from Ho Chi Minh City, Vietnam (`$0.00` spent, zero state mutation).

---

## 1. Executive Summary of Live Findings

| Metric | Empirical Measurement | Impact on Standard Solana Developers |
| :--- | :--- | :--- |
| **Allowlisted Methods Working** | **`12 / 16`** (`getSignatureStatuses` is live, returned `-32602` on dummy sig rather than `403`, making **`13 / 16` reachable**) | Standard Solana explorers, Anchor CLI, and indexers crash immediately upon calling `getEpochInfo`, `getTransaction`, or `getBlock`. |
| **Undocumented Gateway Block (`HTTP 403`)** | **`getEpochInfo`**, `getTransaction`, `getBlock` | Returns **HTTP `403 Forbidden`** at the reverse proxy instead of JSON-RPC `-32601 Method not found` — confusing standard SDK error parsers and retry loops! |
| **Commitment Slot Lag** | `processed: 1302` · `confirmed: 1302` · **`finalized: 1192`** | **`110`-slot lag on `finalized`!** Apps defaulting to `"finalized"` observe severely stale state and falsely time out. |
| **Median Latency (`p50` / `p95`)** | **`1,109–1,364 ms` `p50`** / **`1,191–1,603 ms` `p95`** | Polling `confirmTransaction` every 400ms queues overlapping HTTP requests and spikes timeout rates over WAN. |
| **Rent Exemption (128 bytes)** | `1,781,760` lamports (`0.00178176 SOL`) | Matches `solana-core 1.18.26` standard rent math cleanly. |
| **Recent Priority Fees** | `0` across recent slots (`1153+`) | Zero fee congestion on Testnet Delta; dynamic priority fees unnecessary during testing. |

---

## 2. Full 16-Method Live JSON-RPC Compatibility Matrix

| RPC Method | Gateway Status | `p50` (ms) | `p95` (ms) | Observed Result / Error Payload |
| :--- | :--- | ---: | ---: | :--- |
| `getHealth` | **OPEN (`200`)** | `1318.23` | `1534.67` | `"ok"` |
| `getVersion` | **OPEN (`200`)** | `1157.48` | `1315.70` | `{"solana-core": "1.18.26", "solieum-node": "0.1.0"}` |
| `getSlot(processed)` | **OPEN (`200`)** | `1156.85` | `1335.95` | `1302` |
| `getSlot(confirmed)` | **OPEN (`200`)** | `1125.87` | `1319.42` | `1302` |
| `getSlot(finalized)` | **OPEN (`200`)** | `1109.34` | `1190.68` | **`1192`** *(110 slots behind processed!)* |
| `getBlockHeight(processed)` | **OPEN (`200`)** | `1315.42` | `1323.73` | `1302` |
| `getEpochInfo` | **BLOCKED (`HTTP 403`)** | `1325.52` | `1328.28` | `HTTP 403: Forbidden` *(undocumented!)* |
| `getLatestBlockhash(processed)` | **OPEN (`200`)** | `1326.99` | `1329.52` | `slot: 1302`, valid blockhash returned |
| `getBalance(processed)` | **OPEN (`200`)** | `1337.80` | `1353.72` | `slot: 1302`, `value: 0` |
| `getBalance(confirmed)` | **OPEN (`200`)** | `1336.25` | `1344.24` | `slot: 1302`, `value: 0` |
| `getAccountInfo(processed)` | **OPEN (`200`)** | `1342.04` | `1603.04` | `slot: 1302`, `value: null` |
| `getMinimumBalanceForRentExemption` | **OPEN (`200`)** | `1139.16` | `1327.02` | `1781760` lamports |
| `getRecentPrioritizationFees` | **OPEN (`200`)** | `1364.46` | `1377.06` | `prioritizationFee: 0` across slots `1153+` |
| `getSignatureStatuses(history)` | **REACHABLE (`200`)** | `1127.39` | `1348.90` | JSON-RPC `-32602` on dummy sig (NOT blocked by 403!) |
| `getTransaction` | **BLOCKED (`HTTP 403`)** | `1129.22` | `1360.93` | `HTTP 403: Forbidden` |
| `getBlock` | **BLOCKED (`HTTP 403`)** | `1133.75` | `1352.54` | `HTTP 403: Forbidden` |

---

## 3. Six Concrete SDK & Node Improvement Proposals (with Patches)

### Proposal #1 — Return Standard JSON-RPC `-32601` Instead of `HTTP 403` for Disabled Methods
- **Friction**: Returning `HTTP 403: Forbidden` causes `@solana/web3.js` and wallet adapters to misclassify disabled methods as WAF/auth bans rather than unsupported RPC methods.
- **Recommended Fix**: Return HTTP `200` with `{"jsonrpc":"2.0","error":{"code":-32601,"message":"Method disabled on Solieum Testnet Delta; use getSignatureStatuses or explorer.testnet.solieum.com"},"id":...}`.

### Proposal #2 — Re-enable or Document `getEpochInfo`
- **Friction**: Anchor, SPL token scripts, and standard CLI tools call `getEpochInfo` during startup health checks before sending any transaction. Its `HTTP 403` block breaks toolchains silently.
- **Recommended Fix**: Either allowlist read-only `getEpochInfo` (cached 5–10s at the edge) or publish an explicit allowed-method table in the Solieum RPC docs.

### Proposal #3 — Ship a Drop-In `@solana/web3.js` Compatibility Wrapper (`SolieumCompatConnection`)
- **Friction**: Developers have to hand-roll `"processed"` defaults and `getTransaction` fallbacks in every repo.
- **Implemented Patch**: Included directly in [`src/solieum_l2_sdk.ts`](./src/solieum_l2_sdk.ts) (`SolieumCompatConnection.getTransactionCompat()` automatically falls back to `getSignatureStatuses({ searchTransactionHistory: true })` and attaches the verified explorer URL).

### Proposal #4 — Adaptive Polling Interval Matching Real WAN Latency (`~1.2s p50`)
- **Friction**: `@solana/web3.js` aggressively polls every `400ms–500ms`, which causes request pile-ups when `p50` round-trip time from APAC is `1.1–1.4s`.
- **Recommended Fix**: Default client confirmation polling to `1,500ms–2,000ms` with exponential backoff and deploy regional RPC read-replicas (e.g., Singapore/Tokyo edge caching for `getVersion`, `getSlot`, `getLatestBlockhash`).

### Proposal #5 — Publish Official Commitment & Finality SLA (`110`-Slot Delta)
- **Friction**: Observing `finalized = 1192` while `processed = 1302` (`110` slots behind) breaks UIs expecting Solana mainnet-like `~32`-slot finality.
- **Recommended Fix**: Expose a lightweight `/v1/finality` JSON status endpoint or clearly document expected testnet checkpoint cadence (`~110` slots / `~44s`).

### Proposal #6 — Standardize Local CLI + USVE Verification Export for `CradleScript`
- **Friction**: Builders using **Solve · Cradle Studio (`cradle.solvelang.com`)** need a headless CI verification artifact (JSON report from USVE static analysis) so GitHub PRs and hackathon submissions can prove zero reentrancy / overflow / signer defects automatically.
- **Implemented Pattern**: Provided [`contracts/ZeroDisclosureMerkleAnchor.cradle`](./contracts/ZeroDisclosureMerkleAnchor.cradle) paired with [`contracts/USVE_SECURITY_AUDIT.md`](./contracts/USVE_SECURITY_AUDIT.md) ready for CI integration.
