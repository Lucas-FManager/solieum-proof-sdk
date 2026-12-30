/**
 * Solieum-Proof-SDK: @solana/web3.js Compatibility Wrapper for Solieum Testnet Delta (Chain ID 6666)
 *
 * Mitigates live Solieum L2 RPC friction discovered via empirical benchmarking:
 *   1. Enforces `"processed"` default commitment to avoid `"confirmed"` sync-lag errors.
 *   2. Provides `getTransactionCompat()` / `getBlockCompat()` fallbacks via `getSignatureStatuses`
 *      + Solieum Explorer URL resolution when historical node methods are disabled.
 *   3. Zero-fee pre-flight `simulateTransaction` guard before broadcast.
 *   4. Builds deterministic Zero-Disclosure OOS Merkle Anchor instructions (Memo / Anchor format).
 */

import {
  Commitment,
  Connection,
  PublicKey,
  Transaction,
  TransactionInstruction,
} from "@solana/web3.js";

export const SOLIEUM_TESTNET_RPC = "https://rpc.testnet.solieum.com/solana";
export const SOLIEUM_EXPLORER_URL = "https://explorer.testnet.solieum.com";
export const SOLIEUM_CHAIN_ID = 6666;
export const MEMO_PROGRAM_ID = new PublicKey("MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr");

export interface SolieumMerkleAnchorPayload {
  schema: "quant-ai-merkle-anchor/v1";
  chainId: number;
  sequence: number;
  merkleRootSha256: string;
  engineMask: string;
  timestampSec: number;
}

export interface CompatTxLookupResult {
  signature: string;
  source: "rpc_getTransaction" | "fallback_getSignatureStatuses";
  confirmed: boolean;
  slot: number | null;
  err: unknown | null;
  explorerUrl: string;
  raw?: unknown;
}

export class SolieumCompatConnection extends Connection {
  public readonly explorerBaseUrl: string;

  constructor(endpoint: string = SOLIEUM_TESTNET_RPC, commitment: Commitment = "processed") {
    // Default strictly to "processed" because Solieum L2 delta lags on "confirmed" immediately after submit
    super(endpoint, commitment);
    this.explorerBaseUrl = SOLIEUM_EXPLORER_URL;
  }

  explorerTxUrl(signature: string): string {
    return `${this.explorerBaseUrl}/tx/${encodeURIComponent(signature)}`;
  }

  /**
   * Drop-in replacement for `getTransaction` that gracefully falls back to
   * `getSignatureStatuses({ searchTransactionHistory: true })` when disabled on L2.
   */
  async getTransactionCompat(signature: string): Promise<CompatTxLookupResult> {
    try {
      const tx = await this.getTransaction(signature, {
        maxSupportedTransactionVersion: 0,
      });
      if (tx) {
        return {
          signature,
          source: "rpc_getTransaction",
          confirmed: true,
          slot: tx.slot,
          err: tx.meta?.err ?? null,
          explorerUrl: this.explorerTxUrl(signature),
          raw: tx,
        };
      }
    } catch {
      // Expected on Solieum L2 endpoints where getTransaction is disabled
    }

    const st = await this.getSignatureStatuses([signature], {
      searchTransactionHistory: true,
    });
    const info = st.value[0];
    return {
      signature,
      source: "fallback_getSignatureStatuses",
      confirmed: Boolean(info && info.err === null),
      slot: info?.slot ?? null,
      err: info?.err ?? null,
      explorerUrl: this.explorerTxUrl(signature),
      raw: info ?? null,
    };
  }

  /**
   * Zero-fee pre-submission simulation guard (leveraging Solieum's 0-SOL failed tx guarantee).
   */
  async preflightSimulateOrThrow(tx: Transaction): Promise<{ unitsConsumed: number; logs: string[] }> {
    const sim = await this.simulateTransaction(tx);
    if (sim.value.err) {
      throw new Error(
        `Solieum preflight simulation blocked (0 SOL spent): ${JSON.stringify(sim.value.err)}`
      );
    }
    return {
      unitsConsumed: sim.value.unitsConsumed ?? 0,
      logs: sim.value.logs ?? [],
    };
  }
}

export function buildZeroDisclosureMerkleAnchorIx(
  authority: PublicKey,
  merkleRootSha256: string,
  sequence: number,
  engineMask = "PRED_CEX+FUT_A+FUT_B"
): TransactionInstruction {
  const cleanRoot = merkleRootSha256.toLowerCase().replace(/^0x/, "");
  if (!/^[0-9a-f]{64}$/.test(cleanRoot)) {
    throw new Error("merkleRootSha256 must be a 64-character hex SHA-256 digest");
  }
  if (!Number.isInteger(sequence) || sequence < 1) {
    throw new Error("sequence must be a strictly positive monotonic integer");
  }
  const payload: SolieumMerkleAnchorPayload = {
    schema: "quant-ai-merkle-anchor/v1",
    chainId: SOLIEUM_CHAIN_ID,
    sequence,
    merkleRootSha256: cleanRoot,
    engineMask,
    timestampSec: Math.floor(Date.now() / 1000),
  };
  return new TransactionInstruction({
    keys: [{ pubkey: authority, isSigner: true, isWritable: false }],
    programId: MEMO_PROGRAM_ID,
    data: Buffer.from(JSON.stringify(payload), "utf8"),
  });
}
