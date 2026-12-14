# Publication tools

## Contents

- Choose a tool for the missing check
- Handle tool and venue constraints
- Verify the delivered files

## Choose a tool for the missing check

Run the smallest applicable check. `arf publication capabilities` reports the local browser command and PDF text extractor detected on the current machine. The command reads tool availability without starting either program. A detected executable is a candidate for use. Save the observed output or error after the attempted check.

| Needed now | Tool or action | What to retain |
| --- | --- | --- |
| Check a Markdown report, table, or image reference | `arf publication check manuscript.md` | Source checksum and structure or figure issues. This uses the exact file instead of a chat excerpt. |
| Save an ARF-layout PDF | `arf --as writing-team publication export manuscript.md` with a compatible local browser, or **Open PDF preview → Save as PDF** on the study page | The verified file in `outputs/` and the checksum. For a preview printed outside the study, ask for the saved file if the team is to review it. |
| Inspect an existing PDF | `arf publication check manuscript.md --pdf outputs/FILE.pdf` where there is a paired Markdown source, and open the saved PDF | The exact PDF checksum, available text-bound results and page-specific visual observations. |
| Format the final submission | Compile the official template with an available approved toolchain and inspect the output PDF | Template version, final source, rendered PDF, visual findings and any unresolved venue requirement. |

Typical product use is `arf publication check manuscript.md` to diagnose a display problem before export. For a small text edit, compare the edited passage and its dependent claim or citation. For a complete PDF, use the applicable pages and figure checks in [manuscript production](manuscript-production.md). The checksum proves which bytes were inspected. A human or the assigned reviewer checks visual presentation and scientific meaning against the evidence.

## Handle tool and venue constraints

If Chromium export fails, show the saved Markdown and the study page's print route. When there is a specific venue template, label any generic proof as a working proof and keep the submission PDF pending until the venue output exists. A missing text extractor limits the automated check. Inspect the exact PDF manually if available and state the coverage. Use the existing approval path for installs and external or paid programs, and request them only when they materially improve the deliverable.

## Verify the delivered files

- [ ] The action used the authoritative file for the current request.
- [ ] The returned path exists and the display check describes which saved bytes were actually examined.
- [ ] The reviewer can distinguish verified presentation, incomplete checks and a preview still awaiting a saved file.
