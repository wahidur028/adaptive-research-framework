# Requirements map: the owner's package against version 0.5.0

Scope since 1 Dec 2026, by the owner's decision: AI and machine learning research only.

Source: the owner's package `adaptive-research-framework` (file `SKILL.md`, 26 reference files, 6 scripts), read again line by line on 30 Nov 2026 for this map.

Each row has one status:

| Status | Meaning |
| --- | --- |
| Enforced | The kernel or the guard refuses a violation, and a test shows it. |
| Instructed | The skill or a sub-agent file tells the agents to do it. Nothing enforces it, and its effect on an agent is not tested. |
| Partial | A part is there. The row says which. |
| Missing | Not in this version. |
| Replaced | Done by a different mechanism than the package describes. |

Count for 0.6.0 to 0.7.1: 52 rows. Enforced 15, Partial 20, Instructed 6, Missing 9, Replaced 2. (0.5.3 and 0.5.4: 15, 19, 6, 10, 2. 0.5.0 to 0.5.2: 15, 19, 6, 11, 1. 0.2.0 to 0.4.0: 13, 19, 7, 12, 1.)

## Mission and loading

| ID | Requirement | Status | Notes |
| --- | --- | --- | --- |
| R01 | Read the stage-specific reference before each stage | Partial | Since 0.6.0 the skill has 12 guides of its own, written for AI and ML research, and `arf status` names the guides of the stage the study is in. Reading them is instructed, not enforced, and their effect on a real lead is not tested. Since 0.7.0 each team also names a procedure that the host loads with it; that it loads in a real session is not shown. The owner's own 26 reference files are still not carried: plan step B. |
| R02 | Keep failures, rejected ideas and contrary evidence | Partial | Findings, rejected reviews, dropped changes and refusals stay in the record. Rejected ideas as such have no record type. |

## 1. Interview

| ID | Requirement | Status | Notes |
| --- | --- | --- | --- |
| R03 | Small, coherent rounds, ordered by what each decision needs | Replaced | By the owner's instruction of 1 Dec 2026 (CR-0046): one question at a time, from the broad aim to the details, with answers to choose from. The kernel takes one open question at a time (`arf ask`), and only the researcher answers. The order of the questions is in the skill, "Stage 0". |
| R04 | A versioned brief | Enforced | `brief propose` makes a new version each time. |
| R05 | A plain summary, and an explicit confirmation by the researcher | Enforced | Gate 0 needs `confirm`, which only the researcher can run. |
| R06 | Record the researcher's actual reply | Partial | The confirmation is recorded with its version. Since 0.5.3 each answer to a question of the lead is in the record, as the chosen answer or in the researcher's own words. Free messages of the conversation are kept by the page, not in the record. |
| R07 | On resumption, ask only about what changed | Instructed | Skill, "Start". |
| R08 | A dependency-based work plan | Missing | |

## 2. Capabilities and responsibilities

| ID | Requirement | Status | Notes |
| --- | --- | --- | --- |
| R09 | Record resources as observed, reported, estimated or unknown | Instructed | Since 0.5.3 `arf machine` reads the hardware and the usual packages from the computer, and the skill tells the lead to write what it showed into the brief. Nothing records for each resource whether it was observed, reported, estimated or unknown. |
| R10 | Host profile: identities, tools, read and write boundaries | Missing | Plan step D. |
| R11 | Guardrails at tool, memory, delegation and handoff boundaries | Partial | Tool calls are checked by the guard. Memory, delegation and handoffs are not. |
| R12 | Twelve functions with separate duties | Partial | Eleven are there: the lead and eleven sub-agent roles. Specialists are missing. |
| R13 | A producer does not review its own work | Enforced | By declared role name. A role names itself, so this is not attested. |
| R14 | Reviewers do not get the lead's opinion first | Instructed | Skill, "One stage, step by step". |
| R15 | A watchdog on every material transition | Partial | The red team reviews at stages 2 and 5. It is not triggered by events between them. |

## 3. Agent and team work loops

| ID | Requirement | Status | Notes |
| --- | --- | --- | --- |
| R16 | Task contracts, task memory and a team integration record | Missing | |
| R17 | Each agent checks its own output and repairs within a finite budget | Partial | Sub-agent files give a short working order. No repair budget. |
| R18 | Skill and tool selection rules | Partial | Since 0.5.0: the AI and ML skill library, found by words and by phase, handed out by `arf skills show`, with its use recorded per study. Skills that fight ARF's rules are refused. Since 0.6.0: chosen skills of four further libraries by a fixed list, with libraries of limited licence off by default, and a guide (`arf guide skill-libraries`) that says which skill helps with which step. Which skill to pick is still instructed. |

## 4. Stage machine

| ID | Requirement | Status | Notes |
| --- | --- | --- | --- |
| R19 | Eight stages, each with exit evidence | Enforced | Artifacts, reviews and a gate per stage. |
| R20 | Gate states PASS, FAIL, BLOCKED, PENDING, NOT_APPLICABLE | Partial | The kernel has: passed and current, passed and stale, not passed. No recorded FAIL or NOT_APPLICABLE. |
| R21 | Return to an earlier stage with new versions; reopen reviews when inputs change | Enforced | A changed artifact or brief makes later gates stale and old reviews void. |
| R22 | Never reuse exposed outcomes as confirmation | Partial | A new `analysis-freeze` drops the old `confirmation-result`. Whether the confirmation data is fresh is not checked. |
| R23 | Substitute checks for theory, qualitative work and reviews; no forced split | Enforced | Since 0.2.0: six study types. This is the requirement that 0.1.0 dropped. |
| R24 | A method profile and an appraisal of pivotal prior evidence before the design gate | Missing | The study type is chosen. The detailed profile is not built. |
| R25 | A machine-checkable control index (`CONTROL.json`) | Replaced | The kernel's hash-chained record. |

## 5. Problem before solution

| ID | Requirement | Status | Notes |
| --- | --- | --- | --- |
| R26 | Evidence of a real problem and of the nearest prior work, checked | Partial | `problem-evidence` and `gap-claim` must exist and be accepted by the evidence verifier. What they contain is instructed. |
| R27 | Claims as versioned items linked to sources or derivations | Enforced | Since 0.5.0: the `claims` file is checked: each claim has an id, a statement, a status and falsification criteria. The record keeps the ids and the hash. |

## 6. Adversarial investigation loop

| ID | Requirement | Status | Notes |
| --- | --- | --- | --- |
| R28 | Independent first assessments; exact threatened claims | Enforced | Stage 2 needs reports from the red team and the devil's advocate and an accept from the adjudicator, on the current package. |
| R29 | Objections are answered by evidence, a concession or a test, not by argument | Instructed | Skill and reviewer files. |
| R30 | The adjudicator sorts objections: claim-critical, optional, scope expansion | Partial | Findings are critical, major or minor. Critical and major block the gate. The adjudicator may close a finding with a ruling. |
| R31 | Each cycle adds evidence or a decision; stop repeating arguments | Missing | No cycle record and no stall rule. |
| R32 | Evidence and challenge ledgers | Partial | Findings and reviews are in the record. No evidence ledger. |

## 7. Exposure Score

| ID | Requirement | Status | Notes |
| --- | --- | --- | --- |
| R33 | Nine dimensions, 0 to 4 or unknown; interval and coverage; unknown widens | Enforced | Since 0.2.0. Same result as the package's calculator on the package's example. |
| R34 | Evidence IDs, assessor and verifier for every known rating | Partial | A rationale is required. The other fields are optional. |
| R35 | Never read a low score as validity; show blockers beside it | Partial | The report says so in words. Open findings are listed in the same report. |

## 8. Resources, design, execution, delivery

| ID | Requirement | Status | Notes |
| --- | --- | --- | --- |
| R36 | Four execution modes | Enforced | Since 0.2.0. Derived from the study type and checked in the brief. |
| R37 | A blueprint with every claim labelled untested | Partial | The `blueprint` type and the "UNTESTED" line in the report are enforced. What the blueprint contains is instructed. |
| R38 | Technical design before coding | Enforced | No code file before the stage 3 gate. Six design documents and the design reviewer. |
| R39 | "Technical design ready" and independent validation for each phase | Partial | One gate for the implementation stage, accepted by `code-validation`. Phases are instructed. |
| R40 | Show the plan to the researcher and take feedback before coding | Instructed | Since 0.2.0. |
| R41 | The researcher can ask, steer, change, pause or overrule at any time | Enforced | Change request, impact note, decision, pause, instruction, overrule. Since 0.3.0 also on the web page. |
| R42 | Map each claim to an experiment, comparator, metric and interpretation rule | Enforced | Since 0.5.0: in studies that run experiments, the `protocol` is checked: each experiment names its claims, metrics, expected outcome and baselines, and every open claim has an experiment. Changed claims need a new check. |
| R43 | Deliver code through the named GitHub repository only | Instructed | Since 0.2.0. Nothing pushes and nothing checks a push. |

## 9. Execution and confirmatory evidence

| ID | Requirement | Status | Notes |
| --- | --- | --- | --- |
| R44 | Validate baselines before trusting new code | Partial | A `baseline-check` artifact is required and reviewed. |
| R45 | A ledger for jobs: reserve, never run twice, recover after an interruption | Partial | Reserve, start once, settle, cancel; one transaction per command since 0.2.0. Job inputs are not hashed. Since 0.5.0: each run states its expectation first, waits for the researcher's yes, runs in the background, and its results are recorded. |
| R46 | Preflight for registered actions | Missing | |
| R47 | Freeze before protected confirmation | Enforced | The freeze comes first and a new freeze voids the old confirmation. Only in the `experiment` type. |

## 10 and 11. Contribution, venue, writing

| ID | Requirement | Status | Notes |
| --- | --- | --- | --- |
| R48 | Three separate review perspectives and a separate meta-review | Partial | One sub-agent writes the three perspectives and the meta-review. It says that they are not independent. |
| R49 | Venue identification and readiness | Missing | |
| R50 | Manuscripts, figures and slides from versioned evidence packets | Missing | A `manuscript` and a `report` are required and reviewed. No packets, no artifact profiles. Since 0.7.1 the writing team names the owner's package `academic-writing` as a procedure to load, for the prose. That adds no packets, and the owner's presentation package is absent. |

## 12. Stop honestly

| ID | Requirement | Status | Notes |
| --- | --- | --- | --- |
| R51 | Workflow status apart from the scientific outcome; a negative ending is valid | Enforced | Since 0.2.0. All twelve statuses; `close` with four outcomes. |
| R52 | Clean reconstruction, benchmark readiness, the package's 68 conformance groups | Missing | Plan steps B and F. |

## Scripts of the package

| Script | In 0.2.0 |
| --- | --- |
| `score_exposure.py` | Rebuilt as `exposure.py`. Same result on the package's example. |
| `execution_ledger.py` | Replaced by jobs in the kernel. |
| `validate_project.py`, `check_action.py`, `create_research_packet.py`, `run_conformance.py` | Missing. Plan step B. |
