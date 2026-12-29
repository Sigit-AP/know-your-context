"""Link + cross-reference integrity check for docs/l1/*.md.

Two failures matter here:
  * a relative link that points at a file that does not exist;
  * an ID (K-x, D-x, G-x) that is referenced but never defined, because the
    reader then chases a section that is not there.
"""

from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path("/root/know-your-context/docs/l1")


def main() -> int:
    files = {p.name for p in ROOT.glob("*.md")}
    broken: list[tuple[str, str]] = []
    for path in sorted(ROOT.glob("*.md")):
        text = path.read_text()
        for target in re.findall(r"\]\((l1-[0-9a-z\-]+\.md)\)", text):
            if target not in files:
                broken.append((path.name, target))

    defined: set[str] = set()
    for path in ROOT.glob("*.md"):
        text = path.read_text()
        defined |= set(re.findall(r"^#{2,3} ([DK]-\d+)", text, re.M))
        defined |= set(re.findall(r"\| \*\*(G\d)\*\*", text))
        defined |= set(re.findall(r"^### (G\d) ", text, re.M))
    referenced: set[str] = set()
    for path in ROOT.glob("*.md"):
        referenced |= set(re.findall(r"\b([DKG]-\d+)\b", path.read_text()))

    print(f"files: {len(files)}")
    for path in sorted(ROOT.glob("*.md")):
        text = path.read_text()
        links = set(re.findall(r"\]\((l1-[0-9a-z\-]+\.md)\)", text))
        print(f"  {path.name:22} chars={len(text):5d} outbound_links={len(links)}")
    print(f"broken links: {broken or 'none'}")
    print(f"IDs defined: {sorted(defined)}")
    print(f"IDs referenced but never defined: {sorted(referenced - defined) or 'none'}")
    return 1 if broken or (referenced - defined) else 0


if __name__ == "__main__":
    raise SystemExit(main())
