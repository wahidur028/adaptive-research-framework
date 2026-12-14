#!/usr/bin/env python3
"""Write the lock of the AI and ML skill library after the builder has reviewed a version.

Usage: python3 tools/pack_lock.py CHECKOUT VERSION DATE
The checkout must be the library at the commit that was reviewed. Read LESSONS.md, check 16, first.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from arf_kernel import packs  # noqa: E402

REPO = "https://github.com/Orchestra-Research/AI-Research-SKILLs"
# The library files that parts of ARF were adapted from. If one of them changes upstream, that part needs a new look.
ADAPTED = {
    "claims.py": [
        "22-agent-native-research-artifact/compiler/references/ara-schema.md",
        "22-agent-native-research-artifact/compiler/references/validation-checklist.md",
    ],
    "reviewers": [
        "22-agent-native-research-artifact/rigor-reviewer/SKILL.md",
        "22-agent-native-research-artifact/rigor-reviewer/references/review-dimensions.md",
    ],
    "reference rule": ["20-ml-paper-writing/ml-paper-writing/SKILL.md"],
    "run records": ["0-autoresearch-skill/SKILL.md"],
}

if __name__ == "__main__":
    checkout, version, date = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    lock = packs.build_lock(checkout, REPO, version, date, ADAPTED)
    (ROOT / "src" / "arf_kernel" / "pack.json").write_text(
        json.dumps(lock, indent=1) + "\n", encoding="utf-8"
    )
    print(f"locked {len(lock['skills'])} skills at {lock['commit']}; excluded: {', '.join(lock['excluded'])}")
