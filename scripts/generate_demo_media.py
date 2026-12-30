#!/usr/bin/env python3
"""Zero-dependency SVG -> PNG (qlmanage/sips) -> 45s H.264 MP4 (ffmpeg) generator for Solieum-Proof-SDK."""

from __future__ import annotations

import html
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
REPORT = json.loads((ROOT / "benchmarks" / "live_solieum_testnet_report.json").read_text(encoding="utf-8"))


def _svg_to_png(svg_text: str, out_png: Path, tmp_dir: Path, name: str) -> None:
    svg_path = tmp_dir / f"{name}.svg"
    svg_path.write_text(svg_text, encoding="utf-8")
    subprocess.run(["/usr/bin/qlmanage", "-t", "-s", "1280", "-o", str(tmp_dir), str(svg_path)], check=True, capture_output=True)
    rendered = tmp_dir / f"{name}.svg.png"
    subprocess.run(["/usr/bin/sips", "-z", "720", "1280", str(rendered), "--out", str(out_png)], check=True, capture_output=True)


def _header(tag: str, title: str, subtitle: str) -> str:
    return f"""
  <rect width="1280" height="720" fill="#060913"/>
  <g stroke="#101b30" stroke-width="1">
    {''.join(f'<line x1="{x}" y1="0" x2="{x}" y2="720"/>' for x in range(0, 1280, 64))}
    {''.join(f'<line x1="0" y1="{y}" x2="1280" y2="{y}"/>' for y in range(0, 720, 64))}
  </g>
  <rect x="0" y="0" width="1280" height="6" fill="#10b981"/>
  <rect x="420" y="0" width="860" height="6" fill="#06b6d4"/>
  <rect x="56" y="42" width="420" height="36" rx="18" fill="#0c2b24" stroke="#10b981" stroke-width="2"/>
  <text x="76" y="66" fill="#34d399" font-family="Helvetica,Arial,sans-serif" font-size="16" font-weight="bold">{html.escape(tag)}</text>
  <text x="56" y="136" fill="#f8fafc" font-family="Helvetica,Arial,sans-serif" font-size="44" font-weight="bold">{html.escape(title)}</text>
  <text x="56" y="176" fill="#94a3b8" font-family="Helvetica,Arial,sans-serif" font-size="21">{html.escape(subtitle)}</text>
  <text x="56" y="688" fill="#64748b" font-family="Helvetica,Arial,sans-serif" font-size="15">Solieum-Proof-SDK · DoraHacks Solieum L2 Bounty (Chain ID 6666) · github.com/Lucas-FManager/solieum-proof-sdk</text>
"""


def main() -> int:
    DOCS.mkdir(parents=True, exist_ok=True)
    tmp = DOCS / "_frames"
    tmp.mkdir(exist_ok=True)
    cs = REPORT["commitment_slots"]
    lag = cs.get("processed", 0) - cs.get("finalized", 0)

    cards = [
        ("RPC REACHABILITY", f"{REPORT['supported_count']} / {REPORT['total_methods_probed']} OK", "+ getSignatureStatuses live", "#10b981"),
        ("UNDOCUMENTED 403", "getEpochInfo Blocked", "Gateway returns HTTP 403", "#f43f5e"),
        ("FINALITY LAG DELTA", f"{lag} Slots Behind", f"proc {cs.get('processed')} vs fin {cs.get('finalized')}", "#f59e0b"),
        ("APAC p50 LATENCY", "1,109 – 1,364 ms", "48 live read-only probes", "#38bdf8"),
    ]
    c_svg = "".join(
        f'<rect x="{56+(i%2)*596}" y="{224+(i//2)*198}" width="572" height="172" rx="16" fill="#0d1629" stroke="{col}" stroke-width="2"/>'
        f'<text x="{84+(i%2)*596}" y="{266+(i//2)*198}" fill="{col}" font-family="Helvetica,Arial,sans-serif" font-size="18" font-weight="bold">{html.escape(k)}</text>'
        f'<text x="{84+(i%2)*596}" y="{320+(i//2)*198}" fill="#f8fafc" font-family="Helvetica,Arial,sans-serif" font-size="36" font-weight="bold">{html.escape(v)}</text>'
        f'<text x="{84+(i%2)*596}" y="{364+(i//2)*198}" fill="#94a3b8" font-family="Helvetica,Arial,sans-serif" font-size="18">{html.escape(sub)}</text>'
        for i, (k, v, sub, col) in enumerate(cards)
    )
    s1 = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720">{_header("DORAHACKS · SOLIEUM L2 TESTNET", "Solieum-Proof-SDK", "Compatibility Wrapper · Solve/Cradle Contract · 48-Probe Friction Benchmark")}{c_svg}</svg>'

    l2 = [
        "1. getEpochInfo returns HTTP 403 Forbidden (breaks Anchor & CLI startups)",
        "2. getTransaction & getBlock return HTTP 403 instead of JSON-RPC -32601",
        "3. getSignatureStatuses IS live (returns -32602 on dummy sig, not 403)",
        f"4. Commitment skew: processed={cs.get('processed')} vs finalized={cs.get('finalized')} ({lag} slots)",
        "5. APAC RTT p50 ~1.2s — default 400ms polling queues overlapping requests",
        "6. Proposed 6 concrete SDK & RPC gateway fixes in DEVELOPER_FRICTION_REPORT.md",
    ]
    l2_svg = "".join(f'<text x="92" y="{288+i*54}" fill="{"#fb7185" if i<2 else "#e2e8f0"}" font-family="Helvetica,Arial,sans-serif" font-size="23">›  {html.escape(x)}</text>' for i, x in enumerate(l2))
    s2 = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720">{_header("EMPIRICAL AUDIT · 48 PROBES", "Real Friction Findings (Dec 30, 2026)", "Live data from https://rpc.testnet.solieum.com/solana (solieum-node 0.1.0)")}<rect x="56" y="220" width="1168" height="404" rx="16" fill="#0d1629" stroke="#1f3255" stroke-width="2"/>{l2_svg}</svg>'

    code = [
        "// src/solieum_l2_sdk.ts — drop-in @solana/web3.js wrapper",
        "const conn = new SolieumCompatConnection(); // defaults to 'processed'",
        "const tx = await conn.getTransactionCompat(sig); // 403 -> getSignatureStatuses",
        "await conn.preflightSimulateOrThrow(transaction); // 0-SOL failed tx guard",
        "",
        "// contracts/ZeroDisclosureMerkleAnchor.cradle (USVE-safe)",
        "require(caller.address == self.authority, 'UNAUTHORIZED_SIGNER');",
        "require(!self.circuit_breaker_tripped, 'CIRCUIT_BREAKER_ACTIVE');",
        "let expected_seq = self.latest_sequence.checked_add(1);",
    ]
    c3 = "".join(f'<text x="92" y="{278+i*38}" fill="{"#34d399" if x.startswith("//") else "#e2e8f0"}" font-family="Menlo,monospace" font-size="19">{html.escape(x)}</text>' for i, x in enumerate(code))
    s3 = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720">{_header("SDK + CRADLESCRIPT PATCHES", "Zero-Friction L2 Developer Stack", "TypeScript @solana/web3.js polyfill + USVE-hardened Merkle Anchor contract")}<rect x="56" y="220" width="1168" height="404" rx="16" fill="#0d1629" stroke="#06b6d4" stroke-width="2"/>{c3}</svg>'

    for i, svg in enumerate((s1, s2, s3)):
        _svg_to_png(svg, tmp / f"slide_{i}.png", tmp, f"sol_{i}")
    (DOCS / "cover.png").write_bytes((tmp / "slide_0.png").read_bytes())

    list_txt = tmp / "concat.txt"
    entries = [f"file '{tmp / f'slide_{i}.png'}'\nduration 15" for i in range(3)]
    entries.append(f"file '{tmp / 'slide_2.png'}'")
    list_txt.write_text("\n".join(entries) + "\n", encoding="utf-8")

    out_mp4 = DOCS / "solieum_demo.mp4"
    subprocess.run(
        [
            "/usr/local/bin/ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_txt),
            "-vf", "scale=1280:720,format=yuv420p", "-r", "24", "-t", "45",
            "-c:v", "libx264", "-preset", "medium", "-crf", "24", "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
        capture_output=True,
    )
    for p in tmp.glob("*"):
        p.unlink()
    tmp.rmdir()
    print(json.dumps({"ok": True, "cover": str(DOCS / "cover.png"), "video": str(out_mp4), "size_bytes": out_mp4.stat().st_size}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
