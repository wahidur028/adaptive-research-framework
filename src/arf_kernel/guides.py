"""The guides, templates and examples of the research skill, handed out by the kernel.

The research skill is a folder: a short SKILL.md, and beside it ``references`` (how to do each kind of
work well), ``assets/templates`` (one file to start each artifact from) and ``examples`` (filled files,
all invented). An agent may read those files directly. These commands hand out the same files by name,
so that no agent has to know where the skill is installed.
"""

from __future__ import annotations

import os
from pathlib import Path

from . import claims, exposure, spec
from .kernel import KernelError

# name: what it is for. The file is references/NAME.md in the skill folder.
GUIDES = {
    "literature-discovery": "Discover and screen papers by publication, venue and source evidence.",
    "problem-and-gap": "Stage 1. Show that the problem is real, search the literature, state the gap.",
    "claims": "Stage 2. Write claims that can fail, face the attack, record the exposure.",
    "experiment-design": "Stage 3. Baselines, data and splits, seeds, ablations, compute, the fixed analysis.",
    "statistics": "Stages 3, 5, 6. How many runs, intervals, tests, many comparisons. Uses `arf stats`.",
    "llm-evaluation": "Stages 3 and 5. Evaluating language models, retrieval systems and agents.",
    "reproducibility": "Stages 3 to 5. What to record so that someone else gets the same result.",
    "freeze-and-audit": "Stage 6. Freeze, confirm once, audit every claim.",
    "systematic-review": "Review studies. Protocol, search, screening, appraisal, evidence table, synthesis.",
    "theory-and-qualitative": "Theory and qualitative studies. Proof plan, proof, counterexamples; source record.",
    "paper-writing": "Last stage. Review and experimental manuscripts, evidence maps and the project report.",
    "adaptive-task-planning": "Choose a useful task and revise it when evidence, tools or limits change.",
    "manuscript-production": "Checked venue examples and the exact manuscript/PDF production and review.",
    "panel-review": "Internal conference and journal rounds, responses and decisions.",
    "manuscript-review": "Seven criteria and a prioritized pre-submission review for authors.",
    "reference-audit": "Check citation links and publication records, then review claims against the source.",
    "publication-model-papers": "Official venue instructions and published examples of form.",
    "publication-tools": "Inspect, export and verify the actual publication files with available tools.",
    "reviewing": "For the review roles. What to attack at each stage, and how to write a finding.",
    "skill-libraries": "Every stage. Which skill of the libraries helps with which step, and the rules for using one.",
}
# Which guides help with which artifact. "protocol" depends on the study type: see for_step.
FOR_KIND = {
    "problem-evidence": ("problem-and-gap",),
    "gap-claim": ("problem-and-gap",),
    "claims": ("claims",),
    "exposure-score": ("claims",),
    "protocol": ("experiment-design", "statistics"),
    "technical-spec": ("experiment-design", "reproducibility"),
    "architecture": ("experiment-design",),
    "workflow": ("reproducibility",),
    "implementation-plan": ("reproducibility",),
    "validation-plan": ("statistics", "llm-evaluation"),
    "code": ("reproducibility",),
    "baseline-check": ("reproducibility", "statistics"),
    "results": ("statistics", "llm-evaluation"),
    "analysis-freeze": ("freeze-and-audit",),
    "confirmation-result": ("freeze-and-audit", "statistics"),
    "claim-audit": ("freeze-and-audit",),
    "evidence-table": ("systematic-review",),
    "proof": ("theory-and-qualitative",),
    "source-record": ("theory-and-qualitative",),
    "manuscript": ("paper-writing",),
    "report": ("paper-writing",),
    "blueprint": ("experiment-design", "paper-writing"),
}
PROTOCOL_BY_TYPE = {
    "review": ("systematic-review",),
    "theory": ("theory-and-qualitative",),
    "qualitative": ("theory-and-qualitative",),
}
# Templates that the kernel owns, because it checks files of these kinds.
CHECKED = {**{kind: f"{kind}.md" for kind in claims.TEMPLATES}, "exposure-score": "exposure-score.json"}
EXAMPLES = ("brief", "claims", "protocol", "gap-claim", "results", "claim-audit", "publication-paths")
# Forms that are not artifacts: they carry a task between teams. They belong to the handoff procedure.
FORMS = {
    "work-order": "research-handoff/assets/work-order.md",
    "return-report": "research-handoff/assets/return-report.md",
}
# The researcher's own writing package, `academic-writing`, kept as it was received. The writing team
# preloads its main file; these names hand out that file and each file it points to. name: (file, what for).
WRITING = {
    "procedure": ("SKILL.md", "The writing procedure itself. Read it first if it was not loaded with you."),
    "revision-workflow": ("references/revision-workflow.md", "Guide. A local edit, repeated revisions, and requests such as why, where and next."),
    "evidence-and-numbers": ("references/evidence-and-numbers.md", "Guide. Results, several studies, resource costs, rounded numbers, intervals, attribution."),
    "section-and-display-design": ("references/section-and-display-design.md", "Guide. Page limits, main text or supplement, section roles, figures, tables, captions."),
    "academic-style": ("references/academic-style.md", "Guide. Dense prose, splitting a sentence, jargon, voice and tense."),
    "mathematical-writing": ("references/mathematical-writing.md", "Guide. Equations, definitions, notation, and mathematics that is valid but confusing."),
    "local-revisions": ("examples/local-revisions.md", "Worked examples. A sentence, a term, and the place of an error."),
    "results-and-resources": ("examples/results-and-resources.md", "Worked examples. Results and claims about cost."),
    "section-revisions": ("examples/section-revisions.md", "Worked examples. The structure of a section, and page limits."),
    "mathematical-revisions": ("examples/mathematical-revisions.md", "Worked examples. Mathematics that a reader found unclear."),
    "editing-responses": ("templates/editing-responses.md", "Template. The form of an answer: meaning, correctness, an exact patch, a full replacement."),
    "manuscript-patterns": ("templates/manuscript-patterns.md", "Template. Patterns for a section or a caption when structure is the problem."),
    "working-ledger": ("templates/working-ledger.md", "Template. A ledger of accepted decisions, comparisons and displays for a long revision."),
}  # fmt: skip


def kinds() -> list[str]:
    """Every artifact kind of every study type, and the plan itself."""
    found = {kind for stages in spec.PROFILES.values() for stage in stages for kind in stage["artifacts"]}
    return ["brief", *sorted(found)]


def folder() -> Path:
    """The folder of the research skill: beside the kernel in an installed plugin, or in the source tree."""
    given = os.environ.get("ARF_SKILL_DIR")
    here = Path(__file__).resolve()
    for place in ([Path(given)] if given else []) + [
        here.parents[2] / "skills" / "research",
        here.parents[2] / "plugin" / "skills" / "research",
    ]:
        if (place / "SKILL.md").is_file():
            return place
    raise KernelError(
        "the research skill folder was not found beside the kernel. Install the framework again."
    )


def _read(file: Path, what: str) -> str:
    try:
        return file.read_text(encoding="utf-8").rstrip()
    except OSError as exc:
        raise KernelError(f"{what} cannot be read: {exc}") from exc


def guide(name: str) -> str:
    if name not in GUIDES:
        raise KernelError(f"there is no guide '{name}'. The guides are: {', '.join(GUIDES)}")
    return _read(folder() / "references" / f"{name}.md", f"the guide '{name}'")


def kernel_template(kind: str) -> str:
    """The template of a kind whose files the kernel checks."""
    if kind == "exposure-score":
        import json

        return json.dumps(exposure.template(), indent=1)
    return claims.TEMPLATES[kind].rstrip()


def templates() -> list[str]:
    """Every name that ``arf template`` knows: the plan, the artifact kinds, and the two handoff forms."""
    return [*kinds(), *FORMS]


def sha256(name: str) -> str:
    """The hash of one guide as it is handed out now, so that the record can say which text a team got."""
    import hashlib

    return hashlib.sha256(guide(name).encode("utf-8")).hexdigest()


def writing(name: str) -> str:
    """One file of the researcher's writing package, by name."""
    if name not in WRITING:
        raise KernelError(
            f"there is no file '{name}' in the writing package. The files are: {', '.join(WRITING)}"
        )
    package = folder().parent / "academic-writing"
    if not (package / "SKILL.md").is_file():
        raise KernelError(
            "the writing package is not beside the research skill. Install the framework again."
        )
    return _read(package / WRITING[name][0], f"the file '{name}' of the writing package")


def writing_sha256(name: str) -> str:
    """The hash of one file of the writing package as it is handed out now."""
    import hashlib

    return hashlib.sha256(writing(name).encode("utf-8")).hexdigest()


def writing_listing() -> str:
    width = max(len(name) for name in WRITING) + 1
    lines = [
        "The writing package `academic-writing`: the owner's package, unchanged.",
        "Read the file that fits the task, not all of them: arf writing NAME",
        "",
    ]
    lines += [f"  {name:{width}s} {what}" for name, (_, what) in WRITING.items()]
    lines += [
        "",
        "Its examples hold numbers from another manuscript. Take the decision from an example, never a number.",
        "What the paper may say comes from the record, and its parts from: arf guide paper-writing",
    ]
    return "\n".join(lines)


def template(kind: str, *, review: bool = False) -> str:
    if kind not in templates():
        raise KernelError(f"there is no template '{kind}'. The templates are: {', '.join(templates())}")
    if review:
        if kind != "manuscript":
            raise KernelError("Use --review only with the manuscript template.")
        return _read(folder() / "assets" / "manuscript-review.md", "the review manuscript template")
    if kind in FORMS:
        return _read(folder().parent / FORMS[kind], f"the template '{kind}'")
    if kind in CHECKED:
        return kernel_template(kind)
    name = "brief.json" if kind == "brief" else f"{kind}.md"
    return _read(folder() / "assets" / "templates" / name, f"the template '{kind}'")


def example(name: str) -> str:
    if name not in EXAMPLES:
        raise KernelError(f"there is no example '{name}'. The examples are: {', '.join(EXAMPLES)}")
    file = "brief.json" if name == "brief" else f"{name}.md"
    return _read(folder() / "examples" / file, f"the example '{name}'")


def for_kinds(study_type: str, wanted: list[str]) -> list[str]:
    """The guides for these artifact kinds in this study type, each named once, in a stable order."""
    out: list[str] = []
    for kind in wanted:
        names = (
            PROTOCOL_BY_TYPE.get(study_type, FOR_KIND[kind]) if kind == "protocol" else FOR_KIND.get(kind, ())
        )
        out += [name for name in names if name not in out]
    return out


def listing() -> str:
    lines = ["Guides. Read one before you start that kind of work: arf guide NAME", ""]
    lines += [f"  {name:24s} {text}" for name, text in GUIDES.items()]
    lines += [
        "",
        "Templates. Start every file from its template: arf template KIND",
        "  " + ", ".join(kinds()),
        "  For a task between teams: " + ", ".join(FORMS),
        "  For a review article: arf template manuscript --review",
        "",
        "Examples of filled files. All of them are invented: arf example NAME",
        "  " + ", ".join(EXAMPLES),
        "",
        "For the writing team, the files of the writing package: arf writing",
    ]
    return "\n".join(lines)
