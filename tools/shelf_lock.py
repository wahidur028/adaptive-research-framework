"""Write src/arf_kernel/libraries.json: the further skill libraries, the skills ARF takes from each, and their hashes.

Run by the builder after the listed skills of a library version were looked at:
    python3 -I tools/shelf_lock.py KDENSE_CHECKOUT WRITING_CHECKOUT BORGHEI_CHECKOUT ACADEMIC_CHECKOUT
Each argument is a local checkout of that library at the version to lock. Nothing in a checkout is run.
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "src" / "arf_kernel" / "libraries.json"
# For each library: the folders ARF takes, each with the phases in which the skill helps.
# Phases: idea, design, build, run, write, review (as for the first library).
PLAN = [
    {
        "name": "kdense",
        "title": "K-Dense Scientific Agent Skills",
        "repo": "https://github.com/K-Dense-AI/scientific-agent-skills",
        "licence": "MIT",
        "restricted": "",
        "skills": {
            "skills/hypothesis-generation": ["idea"],
            "skills/scientific-brainstorming": ["idea"],
            "skills/literature-review": ["idea", "design"],
            "skills/paper-lookup": ["idea", "design"],
            "skills/citation-management": ["idea", "write"],
            "skills/hugging-science": ["idea", "build"],
            "skills/experimental-design": ["design"],
            "skills/statistical-power": ["design"],
            "skills/scientific-critical-thinking": ["design", "review"],
            "skills/statistical-analysis": ["design", "run", "review"],
            "skills/exploratory-data-analysis": ["build", "run"],
            "skills/scikit-learn": ["build", "run"],
            "skills/transformers": ["build", "run"],
            "skills/torch-geometric": ["build", "run"],
            "skills/stable-baselines3": ["build", "run"],
            "skills/shap": ["run", "review"],
            "skills/umap-learn": ["run"],
            "skills/aeon": ["build", "run"],
            "skills/pymc": ["build", "run"],
            "skills/pymoo": ["build", "run"],
            "skills/statsmodels": ["run"],
            "skills/polars": ["build"],
            "skills/dask": ["build"],
            "skills/networkx": ["build", "run"],
            "skills/optimize-for-gpu": ["build", "run"],
            "skills/scientific-writing": ["write"],
            "skills/scientific-visualization": ["write", "run"],
            "skills/matplotlib": ["write", "run"],
            "skills/seaborn": ["write", "run"],
            "skills/venue-templates": ["write"],
            "skills/peer-review": ["review"],
            "skills/scholar-evaluation": ["review"],
        },
    },
    {
        "name": "writing",
        "title": "AI Research Writing Skill",
        "repo": "https://github.com/jin-s13/ai-research-writing-skill",
        "licence": "MIT",
        "restricted": "",
        "skills": {".": ["write"]},
    },
    {
        "name": "borghei",
        "title": "borghei Claude Skills Library",
        "repo": "https://github.com/borghei/Claude-Skills",
        "licence": "MIT with the Commons Clause",
        "restricted": "It may not be part of a product or paid service that is sold.",
        "skills": {
            "research/litreview": ["idea", "design"],
            "data-analytics/statistical-analyst": ["design", "run", "review"],
            "engineering/senior-data-scientist": ["design", "run"],
            "engineering/agentic-evaluation-framework": ["design", "run"],
            "engineering/agent-harness": ["design", "build"],
            "engineering/rag-architect": ["design", "build"],
            "engineering/llm-cost-optimizer": ["idea", "design"],
            "engineering/tdd-guide": ["build"],
            "engineering/focused-fix": ["build"],
            "engineering/ai-security": ["build", "review"],
        },
    },
    {
        "name": "academic",
        "title": "Academic Research Skills",
        "repo": "https://github.com/Imbad0202/academic-research-skills",
        "licence": "CC BY-NC 4.0",
        "restricted": "It is for non-commercial use only.",
        "skills": {
            "deep-research": ["idea", "design"],
            "sr-screener": ["design", "run"],
            "academic-paper": ["write"],
            "academic-paper-reviewer": ["review"],
        },
    },
]


def name_of(text: str, fallback: str) -> str:
    if text.startswith("---"):
        for line in text.split("\n---", 1)[0].splitlines()[1:]:
            key, _, value = line.partition(":")
            if key.strip() == "name" and value.strip():
                return value.strip().strip("\"'")
    return fallback


def main(checkouts: list[str]) -> int:
    if len(checkouts) != len(PLAN):
        print(f"give {len(PLAN)} checkouts, in the order: " + ", ".join(p["name"] for p in PLAN))
        return 2
    seen: dict[str, str] = {}
    out = []
    for plan, where in zip(PLAN, checkouts, strict=True):
        root = Path(where)
        commit = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
        skills = {}
        for folder, phases in plan["skills"].items():
            file = root / folder / "SKILL.md"
            data = file.read_bytes()
            skill = name_of(
                data.decode("utf-8", "replace"), Path(folder).name if folder != "." else plan["name"]
            )
            if skill in seen:
                print(f"the name '{skill}' is in {seen[skill]} and in {plan['name']}: take one of them")
                return 1
            seen[skill] = plan["name"]
            skills[folder] = {"id": skill, "phases": phases, "sha256": hashlib.sha256(data).hexdigest()}
        out.append(
            {
                **{k: plan[k] for k in ("name", "title", "repo", "licence", "restricted")},
                "commit": commit,
                "skills": skills,
            }
        )
    OUT.write_text(json.dumps({"libraries": out}, indent=1) + "\n", encoding="utf-8")
    print(f"{OUT.name}: " + ", ".join(f"{lib['name']} {len(lib['skills'])}" for lib in out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
