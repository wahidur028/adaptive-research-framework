# Test scenarios for the research skill

Each file is one scenario: what the researcher writes (`query`), the files that are in the study folder (`files`), and what a correct research lead does (`expected_behavior`). They follow the form that Anthropic recommends for testing a skill.

Give a fresh session the request and raw inputs. Grade its actual output and consequential actions against `expected_behavior`. Accept equivalent paths that satisfy those outcomes. Run each scenario with each model that will be used, because a weaker model needs more guidance than a stronger one.

**State on 2 December 2026: these scenarios are written and not yet run.** The builder had no signed-in Claude Code. Nothing in the product claims that they pass. The first run belongs on the researcher's computer, with the model they use.

For cases 13–15, copy the named `fixtures/` file into the test study. Give the worker only the request and fixture. The case file stays with the evaluator.

When the skill changes, run the scenarios again. When a session goes wrong in a new way, add a scenario for it before the skill is changed.

These files are outside the plugin on purpose. They hold the expected behaviour, and a team that can read the answer is not tested by it. The installer does not copy this folder. How to compare two versions with them is in `docs/skills/EVALUATION_PLAN.md`.
