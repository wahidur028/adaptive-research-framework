# Local models

For the two execution modes, study-specific approvals, benchmarks and recovery, see [Model assignment](MODEL_ASSIGNMENT.md). Save Single model before changing a Hybrid primary.

ARF 0.24.0 · 13 December 2026

[Tasks and verification](TASKS.md) covers the study list, each team's work and per-file checks. A chat-only model cannot perform verification. Tracked requirements survive clearing chat and switching assistants.

Use Ollama or vLLM as the assistant for one study or as the default for future studies. You can switch back to Codex or Claude Code between turns. ARF uses the existing local service directly. No Codex or Claude account is required for local inference. ARF does not install an inference engine or download model weights.

## Quick start

1. Back up your studies and ARF application data before upgrading. Finish or stop active assistant turns, check independent jobs, and close the old ARF server. For Windows and macOS, follow [Desktop setup](DESKTOP.md) and continue at step 2. The service examples below use Linux. Check whether your preferred backend runs on your operating system. On Linux extract the archive into a fresh directory. Run `sh ./install-linux.sh --check` followed by `sh ./install-linux.sh` inside the new folder. Start the app with `arf app` if it did not open.
2. Start **one** service below on the machine running ARF. When you use a browser on a laptop and run ARF on a server, the server is where ARF connects. Containers must share the appropriate loopback network namespace. Do not expose an unauthenticated model server publicly.
3. On a fresh install, Settings opens with no chosen assistant or model. For a default, go to **Settings → Research assistant and model**. Select **Ollama** or **vLLM**, click **Refresh models** if needed and pick the exact name served by the backend. Confirm the port and **Local model access**. Press **Save assistant and model**. A failed test leaves the previous default in place.
4. Open **Check my setup → Check now → Run the live test**. The live test uses the default selection. It sends a sample chat and, for Research tools, a synthetic function exchange. It uses no study content.
5. For an existing project, use **Next** under its title or **Study settings → Study assistant**. Check the host, model, port and access. Choose **Save for my next message** or **Start a fresh session now**. Select **Review handoff**, check the study and confirm. Only the latter choice sends the handoff immediately. The preview tests the destination using synthetic input.
6. Start with a practice study. Ask the assistant to summarize the current stage and unresolved decisions. In Research tools, ask it to run `arf status` and compare its response with the study page. Check that approvals still wait for you. Test a real review task on disposable data before trusting an unfamiliar model with production research.

A new browser study is pinned at creation. Changing Settings leaves existing study pins alone. Older unpinned studies follow defaults and can require confirmation. **Next** shows the proposed target. **Last reported** updates only after the server reports its model in a valid study response. A settings test does not change the last study report.

## Choose the access level

| Capability | Chat only | Research tools |
| --- | --- | --- |
| Fresh checked handoff and your message | Yes | Yes |
| Recent visible exchanges in the same local session | Up to 10 snippets | Up to 10 snippets |
| Use [study attachments](STUDY_FILES.md) | Confirm a preview of selected excerpts | Send selected paths to the lead |
| Independently read files, query memory or use ARF commands | No | Subject to the assigned role |
| Write study files and propose work | No | Subject to the usual guards |
| Delegate to another team | No | Lead only, separate role context |
| Automatic continuation from eligible study notifications | No | Existing supervision rules |
| Take researcher-only decisions | No | No |

**Chat only** is the first-use default. It can discuss a draft or suggest a next step. Save decisions through the usual ARF controls. A handoff may already contain verified notes, brief details, file names, and an excerpt of unfinished work. Chat only does not isolate those facts from the chosen model. Its handoff excerpt is limited to 12,000 characters.

**Research tools** requires a chat template and structured function support. A model has to call a harmless echo function and process its result. The adapter accepts only the defined functions and dispatches them through the same role and study checks as Codex. Text that looks like a command does not run. There is no general-purpose shell or native web browser in this adapter. ARF commands may themselves use network resources. Separate team contexts use the same selected model. They do not provide independent human peer review.

## Option A · Ollama

Install [Ollama on Linux](https://docs.ollama.com/linux). If a service is already listening on port 11434, configure that service directly. Starting a second listener on the same port fails.

For an interactive service, a possible configuration is

```sh
OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1 OLLAMA_CONTEXT_LENGTH=65536 ollama serve
```

In another terminal, list installed models. A model download is optional if the model you intend to use is already installed.

```sh
ollama list
# Example only. This downloads a large model and requires sufficient memory.
ollama pull qwen3-coder:30b
```

For an existing systemd service, use `sudo systemctl edit ollama.service` and add the following service settings as appropriate for the machine.

```ini
[Service]
Environment="OLLAMA_HOST=127.0.0.1:11434"
Environment="OLLAMA_NO_CLOUD=1"
Environment="OLLAMA_CONTEXT_LENGTH=65536"
```

Reload systemd and restart the service when no inference request is running.

```sh
sudo systemctl daemon-reload
sudo systemctl restart ollama.service
```

Set `OLLAMA_NO_CLOUD=1` on **Ollama itself** to disable cloud features. Restart after changing it. ARF filters recognized cloud tags and remote metadata and checks the installed list, but a loopback address cannot certify what a local daemon or proxy does. See [Ollama FAQ](https://docs.ollama.com/faq), [model example](https://ollama.com/library/qwen3-coder:30b) and [OpenAI compatibility](https://docs.ollama.com/openai).

## Option B · vLLM

Install [vLLM](https://docs.vllm.ai/en/latest/getting_started/installation/) in a separate environment matched to the server's hardware and drivers. If you already run a compatible server, use its model ID. This example can download large weights. Substitute a local model path for a preloaded deployment. Confirm that your installed vLLM version supports the parser and model.

```sh
vllm serve Qwen/Qwen3-Coder-30B-A3B-Instruct \
  --host 127.0.0.1 --port 8000 \
  --served-model-name local-research \
  --enable-auto-tool-choice --tool-call-parser qwen3_xml
```

Select **local-research** in ARF. The parser above is for the example model. For another model, choose its own supported template and parser. Chat only can use a chat model without automatic tool choice. vLLM may report the first name in an alias list for every response. Configure one served name and select that exact identifier.

If your vLLM service requires a bearer key, provide the matching value only to the ARF process. For example, in Bash before launching ARF, enter it at the hidden prompt.

```bash
read -rsp 'vLLM key: ' ARF_VLLM_API_KEY
printf '\n'
ARF_VLLM_API_KEY="$ARF_VLLM_API_KEY" arf app
unset ARF_VLLM_API_KEY
```

Keep the key out of the UI, model name, study files, chat and shell history. For a managed deployment, supply it from your service manager's protected environment. ARF removes this variable from the app environment before launching study commands. It sends the key only to the configured vLLM loopback port. See [vLLM serving](https://docs.vllm.ai/en/latest/serving/online_serving/openai_compatible_server/) and [model-specific tool calling](https://docs.vllm.ai/en/latest/features/tool_calling/).

## Networking and data

| Service | Default endpoint | Discovery and checks | Optional ARF environment variable |
| --- | --- | --- | --- |
| Ollama | `127.0.0.1:11434` | `/api/tags` and `/api/show` | `ARF_OLLAMA_PORT` |
| vLLM | `127.0.0.1:8000` | `/v1/models` | `ARF_VLLM_PORT` |

Both use non-streaming `POST /v1/chat/completions`. The app connects directly to IPv4 loopback. It accepts neither arbitrary backend URLs in the browser nor HTTP redirects. A port change requires an ARF restart and a new selection for affected defaults or study pins. For example, start with `ARF_VLLM_PORT=8001 arf app`. A numeric port and a reported model name are routing checks. They do not authenticate the model weights. Only use services you trust.

Study chat and optional detailed traces follow the existing [history and deletion rules](MEMORY_AND_DELETION.md). External inference server logs, caches and backups have their own retention policy. Switching does not transfer a native provider session. The local assistant receives a fresh checkpoint, a bounded history for that local session, and the current request. Tool mode can request additional authorized context. Checkpoint summaries and team tasks can contain sensitive research data.

A local model keeps the inference request on the ARF machine when the service is configured accordingly. Downloads, optional skill updates, reference services, research commands and independent jobs can still use the network. For an offline deployment, provision weights and dependencies in advance and enforce the required network and log policies on the host.

## Capacity and failure recovery

The lead instructions alone are about 45,000 characters in this release. Use a long-context model for Research tools. A 65,536-token window is a starting point if hardware allows, not a guarantee. Required tokens depend on the tokenizer, study and tool results. A short probe can succeed on a server that truncates or rejects a real prompt. Verify context length and memory usage on the actual service. Smaller models may be better suited to Chat only.

ARF limits a local turn to 48 completions including delegated work. Each request uses a 180-second socket timeout for generation and a 12-second socket timeout for discovery. Input is bounded to 120,000 message-content characters and 1 MiB serialized. The response limit is 4 MiB. Long or malformed results can end a turn. An interrupted turn may already have saved files or started approved work.

| Symptom | What to check |
| --- | --- |
| Empty list or connection refused | Start the service in ARF's network namespace, check the port, load a chat model and refresh. |
| HTTP 401 or 403 | Check the vLLM server key and the environment of the running ARF process. |
| HTTP 400 or 422, or function test failed | Check the chat template, parser, context window and model capabilities. Try Chat only to isolate basic chat. |
| A different model was reported | Refresh the list and use one exact served name. ARF stops on a mismatched or missing model ID. |
| Busy, loading, stopped or timed out | Wait for capacity or restart the service. Check existing work, then explicitly retry or switch. |
| New default, old model on study | Check **Next**, **Last reported** and the study pin. Review and confirm the new target inside the study. |

Stop the current turn before switching. **Stop the team** cancels the local client request. Server generation or a tool already in progress may finish. Independent jobs continue under their existing IDs. Review the [handoff and continuity rules](CONTINUITY.md) before retrying. Single model never switches providers automatically. Hybrid can use an explicitly authorized fallback before any tool request.

For rollback, keep the original 0.15.0 archive and matched pre-upgrade backups. Version 0.15.0 cannot interpret the new local assistant records. Restore the matching snapshot if rolling back. Do not open a study with two different kernel versions at once.
