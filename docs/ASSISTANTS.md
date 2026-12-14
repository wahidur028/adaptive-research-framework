# Choose a research assistant

For the two execution modes, study-specific approvals, benchmarks and recovery, see [Model assignment](MODEL_ASSIGNMENT.md). Save Single model before changing a Hybrid primary.

Fresh installations open Settings with no provider or model selected. The installer detects locally installed programs and can register the ARF plugin with an existing Claude Code installation. This sets up compatibility and does not select an assistant, sign up for a plan or start a conversation. Existing preferences and pinned studies survive updates. An older launcher or a deployment that explicitly sets `ARF_DEFAULT_ASSISTANT` can supply a host when no preference was saved. New launchers omit that setting.

Open **Research Framework**, select **Settings**, then find **Research assistant and model**. Choose **Claude Code**, **Codex**, **Ollama** or **vLLM**. Select an item under **Available models** and press **Save assistant and model**. Each assistant remembers its own selection. Codex and Claude Code can use their default model. Local services require an exact model ID. **Refresh models** queries the program or service again.

For Ollama and vLLM, read [Local models](LOCAL_MODELS.md). Start the service on the machine running ARF, choose the access level and test the model. Chat only supplies a checkpoint, recent local context and any [study file excerpts](STUDY_FILES.md) you approve for that message. Research tools uses ARF's role checks and a structured function interface.

In the study, **Next** selects the next assistant and model. **Running** identifies the requested host and model during a turn. **Last reported** names what a host actually reported. To switch, wait for the current turn to end or stop it. Review the handoff, then confirm the switch. Saved messages remain visible. An interrupted turn holds automatic work until you explicitly resume or send a new message. Read [the operating guide](CONTINUITY.md) for recovery and the handling of older studies.

On Windows and macOS install and sign in to the native Codex CLI separately. Read [Desktop setup](DESKTOP.md) for specific launcher commands and Windows Claude registration. On supported Linux machines, if the Codex model list is missing, select **Set up Codex**. ARF downloads the native Codex release for your Linux computer, checks its SHA-256, and opens its model list before making it available. Setup needs internet access and about 1 GB of free space. It keeps its copy under the ARF data folder and uses it for Settings, setup checks, and subsequent turns. The first installation of ARF can run before an assistant is ready.

Use **Check my setup → Run the live test** to check the chosen assistant. If Codex requests sign-in, run `arf codex login` in your own terminal and follow its instructions. If Claude Code requests sign-in, open Claude Code and sign in there. Use **Refresh models** after changing an account or updating its program. A model list describes the host catalog. A successful live turn establishes that the service responded to the sample request. Test longer research tasks separately.

## How Codex works with a study

ARF opens the installed Codex App Server with a read-only native workspace and uses ARF tools for study writes and commands. The study's existing design and decision checks apply to those actions. A named team receives a separate Codex context with its own ARF role. The Research Lead passes the team a scoped work order. A reviewer makes and records its own judgment through the existing ticket.

This release checks the sandbox and the available tools before the first Codex turn. Personal Codex settings stay on the computer. The app uses the assistant account already set up on the machine.

- [Codex App Server](https://developers.openai.com/codex/app-server)
- [Claude Code model configuration](https://code.claude.com/docs/en/model-config)
