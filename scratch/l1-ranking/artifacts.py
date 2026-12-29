"""Byte-exact K-2 channel costs on copies of the published run-11 store.

Every channel is built separately, twice, from the same baseline. The temporary
store is included in the accounting; no required sidecar is hidden.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from pathlib import Path

import evidence

REPO = Path("/root/know-your-context")
HERE = Path(__file__).resolve().parent
STORE = REPO / ".cache/competitive-acquisition/benchmarks/L1/run11/stores/kyc/rep1/kyc.sqlite3"
L1_ROOT = REPO / ".cache/competitive-acquisition/admitted/L1"
BASELINE = 729_088
GRAPHIFY = 773_363
CODEGRAPH = 905_445
CHANNELS = ("doc1", "signature", "name_stem", "path_tokens")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def channel_text(code: str, path: str, channel: str) -> str:
    view = evidence.file_views(code, path)
    if channel == "path_tokens":
        return " ".join(Path(path).with_suffix("").parts)
    if channel == "name_stem":
        return " ".join([view["symbol_names"], Path(path).stem])
    return view[channel]


def source_rows(channel: str) -> list[str]:
    with sqlite3.connect(f"file:{STORE}?mode=ro", uri=True) as connection:
        paths = [row[0] for row in connection.execute("SELECT path FROM paths ORDER BY path")]
    rows = []
    for path in paths:
        source = L1_ROOT / path
        if not source.exists():
            raise SystemExit(f"accepted source missing: {source}")
        code = source.read_text(encoding="utf-8", errors="replace")
        text = channel_text(code, path, channel)
        if text:
            rows.append(text)
    return rows


def build(channel: str, texts: list[str], repeat: int) -> dict[str, int | str]:
    target = HERE / f"_artifact_{channel}_{repeat}.sqlite3"
    target.unlink(missing_ok=True)
    for suffix in ("-wal", "-shm"):
        Path(str(target) + suffix).unlink(missing_ok=True)
    shutil.copyfile(STORE, target)
    before = target.stat().st_size
    if before != BASELINE:
        raise SystemExit(f"baseline copy is {before}, expected {BASELINE}")
    connection = sqlite3.connect(target)
    try:
        connection.execute(f"CREATE VIRTUAL TABLE k2_{channel} USING fts5(text, content='', contentless_delete=1)")
        connection.executemany(
            f"INSERT INTO k2_{channel}(rowid, text) VALUES (?, ?)",
            [(index + 1, text) for index, text in enumerate(texts)],
        )
        connection.commit()
        connection.execute("VACUUM")
    finally:
        connection.close()
    after = target.stat().st_size
    digest = sha256(target)
    target.unlink()
    for suffix in ("-wal", "-shm"):
        Path(str(target) + suffix).unlink(missing_ok=True)
    return {"before": before, "after": after, "delta": after - before, "sha256": digest}


def cell(kyc_bytes: int, opponent: int) -> dict[str, int | str | float]:
    a, b = kyc_bytes / 1_048_576, opponent / 1_048_576
    larger, smaller = max(a, b), min(a, b)
    tolerance_mib = min(max(0.02 * larger, 0.0), 0.02, 0.5 * smaller)
    verdict = "SETARA" if abs(a - b) <= tolerance_mib else ("MENANG" if a < b else "KALAH")
    return {
        "kyc_bytes": kyc_bytes,
        "opponent_bytes": opponent,
        "delta_bytes": kyc_bytes - opponent,
        "tolerance_bytes": round(tolerance_mib * 1_048_576),
        "verdict": verdict,
    }


def main() -> int:
    result = {
        "baseline": {
            "path": str(STORE),
            "bytes": BASELINE,
            "sha256": sha256(STORE),
        },
        "channels": {},
    }
    for channel in CHANNELS:
        texts = source_rows(channel)
        builds = [build(channel, texts, repeat) for repeat in (1, 2)]
        if builds[0] != builds[1]:
            raise SystemExit(f"non-deterministic artifact for {channel}: {builds}")
        measured = builds[0]
        after = int(measured["after"])
        result["channels"][channel] = {
            "rows": len(texts),
            "text_bytes": sum(len(text.encode("utf-8")) for text in texts),
            "artifact_before": BASELINE,
            "artifact_after": after,
            "delta_bytes": int(measured["delta"]),
            "sha256_after": measured["sha256"],
            "repeat_identical": True,
            "kyc_vs_graphify": cell(after, GRAPHIFY),
            "kyc_vs_codegraph": cell(after, CODEGRAPH),
        }
        print(channel, json.dumps(result["channels"][channel], sort_keys=True))
    out = HERE / "results/channels.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
