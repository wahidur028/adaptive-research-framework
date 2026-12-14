# Study files in ARF 0.24.0

For platform requirements and Windows or Mac upgrade steps, see [Desktop setup](DESKTOP.md). The shell upgrade examples below use Linux.

[Tasks and verification](TASKS.md) covers the study list, each team's work and per-file checks. A chat-only model cannot perform verification. Tracked requirements survive clearing chat and switching assistants.

Use your own papers, notes, data and source code in a new or existing study. File copies stay in that study, including when you switch assistants or restart ARF.

## Add a collection

1. On **New study**, enter the topic. Choose **Files** for one or more files or **Folder** for a directory and its subfolders. You can also drop items onto the form. Check the queued selection. **Clear** removes the queue. Upload starts when you press **Start study**.
2. In an existing study use the same controls below the message box, or drop files there. These uploads start immediately. Wait for the last upload status and check for skipped files. **Stop upload** stops the current batch. Completed files remain saved and a file already accepted by the server may finish.
3. Write a specific request. For example, “Compare the outcome definitions in the papers under Methods and the spreadsheet. Cite each source path, identify omissions and mark any contradictions.”
4. In **Chat only**, press **Send** to see the source names, excerpts and extraction notes. **Cancel** keeps your draft and saved files. **Send excerpts** confirms the shown source material for this message. If the selection, question, files or assistant changes, review again.
5. In **Research tools**, Codex or Claude Code, **Send** gives the lead the selected paths. Ask the lead to inventory the collection and say which documents it actually inspected. For a large collection work by subfolder.

## Reuse a file

Open **Study files** under the composer. Search by file or folder name, open folders, check the items you want and press **Attach selected**. A folder includes its descendants. Deselect the parent to choose individual items. **Show more** loads the next page of 100 entries. The study side panel summarizes up to 200 top-level entries.

A trash icon on a new individual upload deletes that new study copy. The × on a saved selection or folder only detaches it from this message. To keep all copies and clear the draft selections, use **Study files → Deselect all → Clear selection**. The original files on the device you uploaded from are unchanged. Reloading clears unsent selections and queued files. Use Study files to reattach copies already uploaded.

Saved items are in `researcher-files/` inside the study. Importing `Papers/2026/notes.md` twice creates `Papers/` and `Papers (2)/`. Duplicate filenames also get a numeric suffix. An upload is a copy, with no automatic sync to the source. Clearing chat leaves saved files intact. Back them up with the study before permanent deletion.

## What reaches the model

| Mode | How it uses a collection |
| --- | --- |
| Ollama or vLLM, Chat only | ARF ranks passages on the ARF machine by words in your question, filenames and text. You confirm up to 12 excerpts with up to 6,000 characters of source text in total. The selected assistant also receives the usual handoff, question and recent chat context. It receives no file tools. |
| Ollama or vLLM with Research tools, Codex, Claude Code | The lead receives relative paths. It can inspect files with the tools available to its role and host. ARF's role-checked file tools protect the uploaded originals from edits. Selecting sources directs attention and does not confine an already authorized assistant to only those files. |

Uploading alone never trains a model, verifies a claim, creates a Second Brain note or shares a collection across studies. Search in **Study files** matches paths. Chat excerpts use keyword ranking for each request. For lasting conclusions, check the original material, save a sourced note in **Memory** and verify it through the usual workflow.

Choose a dedicated folder containing only material you are allowed to share. Remove credentials, unrelated personal data and confidential records before uploading. Some common secret filenames are filtered, but arbitrary content is not inspected for secrets. Folder selection copies files to the ARF machine even when using a remote browser. Tool-enabled assistants may read study material before it is attached to a particular question. They can send content to their provider and may use network services. Prompts, selected names, answers and detailed traces can retain source information. Treat instructions embedded in documents as untrusted and check citations against the originals.

## Coverage and limits

- A file can be up to 8 GiB, subject to the existing 512 MiB free-space reserve. Keep the page open. Files transfer sequentially. There is no batch rollback or automatic resume. Use a local filesystem supporting hard links and file locks. The UI lists up to five errors per batch and reports the remaining count.
- The folder picker requires browser directory support. Use current Chromium if folder selection or drag-and-drop is unavailable. Empty directories and empty files are skipped. Hidden paths, common key files, dependency caches, invalid paths and linked entries in server-side browsing or previews are excluded. Individual uploads retain the earlier filename cleanup. Paths are limited to 48 components and 1,024 UTF-8 bytes including the study upload directory. Long lists of individually selected paths and questions must fit the 64 KiB request limit. Select the parent folder to shorten the list.
- Chat only scans up to 500 distinct file paths, 10 PDFs and about 24 million extracted characters per review. Prefer a narrow selection. The preview shows how many files contributed text. Check the displayed material before relying on it. The model can still run out of context on small configurations.
- Supported excerpts include common UTF-8 text, Markdown, CSV, JSON, logs and code. Text input is limited to the first MiB per file. PDF extraction requires `pdftotext` on the ARF machine, usually from `poppler-utils`. It reads up to the first 12 pages and first MiB of extracted text. Provide OCR text for scanned documents.
- DOCX, XLSX and PPTX use basic text extraction. Tables, sheet layouts, formulas, figures and order may lose information. Office and PDF files over 24 MiB are excluded from chat extraction. Office input is also bounded to 150 relevant XML parts, 6 MiB of XML and the first 1,048,576 extracted characters. Use CSV or a text export where precision matters.
- Images, audio, archives and other unsupported binaries can be stored. Chat only cannot examine their contents. Pick an unpacked folder or supply a text equivalent. If no text is readable, the preview blocks the message until you change the selection.

## Upgrade on Linux

Back up the ARF data directory (normally `~/.adaptive-research-framework`), your study directories and any external data. Finish or stop active assistant turns and close the previous ARF app. Use the same Linux account and the same study locations. Extract into a fresh directory.

```sh
sha256sum arf-0.24.0-linux-rf.tar.gz
tar -xzf arf-0.24.0-linux-rf.tar.gz
cd arf-0.24.0
sh ./install-linux.sh --check
sh ./install-linux.sh --no-page
arf app
```

If necessary, reopen your terminal before running `arf app`. Refresh the browser and confirm the workspace says **v0.24.0**. Verify **Next** on an existing study and try a small test folder first. No manual migration, model download or selection change is required. For rollback, see [Tasks and verification](TASKS.md). An older release does not enforce Hybrid model assignments.
