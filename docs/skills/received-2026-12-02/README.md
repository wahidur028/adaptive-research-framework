# Received on 2 December 2026

## 20:13

These two documents came from the second reviewer (GPT) through the owner, unchanged:

- `CLAUDE_SKILL_BUILD_INSTRUCTIONS.md`: a contract for building and maintaining skills for ARF.
- `ARF_Skill_Upgrade_Report.md`: the report on its own candidate, called 0.5.5.

They describe a candidate that was built from the 0.5.4 snapshot. **That candidate was not supplied**: the patch file `ARF_0.5.5_Project_Update.patch` and the owner's two packages `academic-writing` and `academic-research-presentation` did not come with the message. So some paths that these documents name do not exist in this repository (`tests/skills`, `docs/skills/validation`), and this repository was at 0.6.0 when they arrived.

## 21:49

Two files came from the owner, with the question whether these were the ones meant:

- `PATCH_VERIFICATION.json` (1,608 bytes, SHA-256 `4864167616a5d265bf33223cc80f8ffe6f14223e6d86a5e0f2faaf58d575c767`), kept here unchanged. It is the second reviewer's **record about** its patch. It gives the patch's name, its size (481,311 bytes), its SHA-256 (`2357d618f654e74100a0193233ee7809249a9b08b351cbb2be5697e3fdc193a7`), a baseline commit and a candidate commit, and four commands with their output: `git apply --check`, `git apply`, its structural checker and its static release check. Its own last line says: "Patch application and structural validation only; not Claude loading or research-performance evaluation."
  **It is not the patch.** The two commits are in the reviewer's workspace. Nothing in the record was repeated or confirmed in this repository, and none of it is a check of this repository.
- `academic-writing.zip` (29,836 bytes, SHA-256 `5ad321ab59d7ea98ccb6eeb2fe1e851ded30fd1637ee09a754c5fea073757f77`): the owner's writing package, 15 files. It is not kept here as an archive: its files are in `plugin/skills/academic-writing/`, byte for byte, and `tests/unit/test_writing_package.py` holds the hash of each file as it was in the archive.

## Still not here

- `ARF_0.5.5_Project_Update.patch`: the patch itself.
- `academic-research-presentation`: the owner's second package.

What holds in this repository is in `../AUTHORING.md`. What was taken from these documents, what was not, and why, is in `../SOURCE_AUDIT.md`.
