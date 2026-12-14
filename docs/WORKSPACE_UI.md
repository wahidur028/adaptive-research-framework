# ARF workspace design

## Model assignment in 0.24.0

The study header shows the next primary and a Single model or Hybrid control. A damaged record shows Review models. Settings edits the defaults for new studies. The dialog separates model approval, assignment, review, confirmation and activity. Disabled controls, visible error text and explicit checkboxes preserve the meaning of each state in light and dark monochrome themes. Editing the plan preserves draft text. See [Model assignment](MODEL_ASSIGNMENT.md).

## Tasks in 0.18.0

Place **Tasks** beside **Memory**. Show the study count above the filter and the chosen team's count beneath it. Keep file totals, waived work, missing steps and review status separate. Show the audit at the moment a reply arrived, with the live status in Tasks. Offer a review and confirmation before changing requirements. The [task guide](TASKS.md) explains the workflow.

## Reference observations

The supplied screenshot places compact navigation on the left, a centered reading column in the middle, and supporting material beside the document. Indentation and whitespace distinguish projects, conversations, headings, paragraphs, and tables. Dividers separate regions with little visual weight. The selected conversation uses a quiet gray fill. The rounded composer and the small outputs panel use white surfaces and restrained shadows.

Pixel samples in the 2048 × 1086 reference put the background near `#fdfdfd`, the selected row near `#efefef`, and the composer and outputs panel at `#ffffff`. The browser chrome is outside the application design. The image shows a neutral sans serif with medium and semibold emphasis. The exact font family and interactive colors cannot be determined from a screenshot.

## Study sources in 0.17.0

Keep **Files** and **Folder** visible below the new study form and the composer. Queue sources until a study exists. In a study show progress, stop, skipped names, saved selections and **Study files** for browsing and searching. Block Send during an upload. Preserve drafts on failure. Clearly distinguish removing a new individual upload from detaching a saved source. In Chat only, cancellation keeps the draft and returns to the study. Changed files or a changed assistant require a new preview. See [Study files](STUDY_FILES.md).

## Local assistants in 0.16.0

A fresh installation opens Settings with the assistant card first. Leave both selections empty. Keep the model control, refresh and save disabled until the necessary choices are made. Fetch a catalog only after a provider is chosen. Selecting a provider must never silently select the first available model. Give the researcher a clear route to setup checks and starting a study after saving.

Settings and Next list the same hosts. For a local service, display the loopback port, live model list and access level. Keep Refresh models available when discovery fails. Show the probe in progress, explain whether study data is sent, and preserve the previous choice on failure. A saved selection and a model report have distinct labels. Keep the address and mode visible in the transfer preview. Keep attachment controls available in both modes. In Chat only, show the source paths and excerpts before sending. In Research tools, pass the selected paths to the lead. Long model names wrap in the study header. Use the same monochrome controls, focus states and mobile layout as the other assistants.

## Memory and history in 0.15.0

The **Memory** dialog keeps study filters, source history, conflict comparison and one-time cross-project search distinct. Hidden material stays out of automatic recall. A separate confirmation dialog shows the study path and affected records before history changes. **My studies** provides **Trash**, **Clear chat** and **Delete study**. A permanent deletion requires the exact name. Keep the cancellation action first and use text in both monochrome themes. See [Memory and deletion](MEMORY_AND_DELETION.md).

## Workspace in 0.11.0

Home offers one study input and up to three shortcuts to resume work. **RF** returns home. **My studies** manages the full list. **Ctrl+K** or **⌘K** opens search by name or folder. Use the arrow keys to choose, Enter to open and Escape to cancel. Conversation history retains the saved messages and detailed traces.

On desktop, the navigation column is 254 px wide or 64 px collapsed. A browser preference remembers that choice. The reading column is at most 800 px wide. The study progress panel can be hidden. At 1100 px and below, it opens beneath the conversation. At 720 px and below, navigation becomes a compact bar with recent conversations closed on entry. Opening a plan or the run list reveals its panel automatically.

A draft stays in memory while moving between studies in the same page. Sending, removing the study, reloading or losing the session clears the corresponding draft. Study content is never saved in the navigation preference. The composer grows with the message.

## Palette and status

| Element | Light | Dark |
| --- | --- | --- |
| Main surface | #ffffff | #212121 |
| Sidebar | #f9f9f9 | #171717 |
| Cards | #ffffff | #292929 |
| Text | #181818 | #f2f2f2 |
| Supporting text | #626262 | #b4b4b4 |
| Dividers | #eaeaea | #393939 |
| Control borders | #d7d7d7 | #505050 |
| Primary action | #141414 | #f5f5f5 |
| Selected item | #e6e6e6 | #414141 |
| Researcher message | #f4f4f4 | #303030 |

The workspace and report view follow system appearance. Text, marks, borders and weight distinguish decisions and progress. Keyboard focus has a visible outline. Menus expose their expanded state. Modal dialogs contain keyboard focus. If a plan changes during review, the dialog explains that approval stopped. **Review latest** opens a fresh preview and requires a new choice. Existing research figures and source files retain their original appearance.
