"""Force the projection build for each built pool by running its query once."""

from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
KYC = REPO_ROOT / ".venv" / "bin" / "know-your-context"
OUT = REPO_ROOT / "scratch" / "ordering-proto"


def warm(pool: dict) -> tuple[str, str]:
    store = Path(pool["store"])
    proc = subprocess.run(
        [
            str(KYC),
            "--store",
            str(store),
            "query",
            json.dumps({"purpose": pool["query"][:512], "token_budget": 8192, "max_nodes": 128}),
        ],
        capture_output=True,
        text=True,
        cwd=str(store.parent),
    )
    return pool["qid"], "ok" if proc.returncode == 0 else f"exit {proc.returncode}: {proc.stderr[:120]}"


def main() -> None:
    pools = json.loads((OUT / "pools.json").read_text())
    with ProcessPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(warm, pools))
    bad = [r for r in results if r[1] != "ok"]
    print(f"warmed {len(results) - len(bad)}/{len(results)}")
    for qid, note in bad[:5]:
        print(" ", qid, note)


if __name__ == "__main__":
    sys.exit(main())