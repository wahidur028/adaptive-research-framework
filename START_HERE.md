# Start here

For the two execution modes, study-specific approvals, benchmarks and recovery, see [Model assignment](docs/MODEL_ASSIGNMENT.md). Save Single model before changing a Hybrid primary.

You do not need to know how computers work inside. You need four steps.

Upgrading an existing installation requires a backup of your study folders and application data first. See [Memory and deletion](docs/MEMORY_AND_DELETION.md) for the new controls and recovery guidance.

## Step 1. Install it

Read [Desktop setup](docs/DESKTOP.md) before a Windows or Mac pilot. You need Python 3.11 or later.

1. Extract the archive for your operating system. Open `PLATFORM.md` inside the extracted folder.
2. Run the `--check` command for your platform. It tells you which prerequisites it found.
3. Run the install command from the same file. An interactive install opens the app. You can use `--no-page` to launch it later.
4. Look for the **Research Framework** page in your browser.

From a source checkout, `python install.py --check` selects the check for your host automatically. The original `sh install.sh` command still works on Linux and macOS.

If installation stops, read the last message before retrying. Keep any previous version and backup.

Keep the Terminal window open while you use the page.

A fresh workspace opens Settings. ARF does not preselect an account, assistant or model. Pick the service you intend to use, choose a model, and press **Save assistant and model**. Select **Check my setup** to test or **Start a study** to begin. You can still open existing studies from the sidebar.

## Step 2. Check that everything works

1. Open **Settings → Research assistant and model**. Choose Claude Code, Codex, Ollama or vLLM. For a local model, start the service first and follow [Local models](docs/LOCAL_MODELS.md). On Linux you can select **Set up Codex**. On Windows and macOS install and sign in to Codex separately, then restart ARF. Choose a model and press **Save assistant and model**.
2. Press **Check my setup**, then **Check now**.
3. Each line says **Works**, **Problem** or **Not known yet**. A problem comes with what to do.
4. Press **Run the live test** to try your selected assistant. Local tests use synthetic messages.
5. Built-in guidance is ready. For an optional guide, open **Settings → Research skills** and select **Install skill** on the one you want.

Add your sources with **Files** or **Folder** on the new study page or beside your message. Use **Study files** to find existing sources. In Chat only, press **Send**, check the preview, then **Send excerpts**. See [Study files](docs/STUDY_FILES.md). When a study run is in progress, you can keep reading the study and asking questions.
6. If you want to try the buttons first, press **Make a practice study**. Nothing in it is real.

## Step 3. Start a study

1. Click **RF** to open Home. Enter a research topic or short study name and press **Start**. Use **My studies** to reopen saved studies.
2. In the box at the bottom of the conversation, write your question and press **Send**. For example:

   `Is it better to give an AI model documents to read, or to train it again?`

3. The research lead asks you questions, one at a time. Each question has a few answers as buttons, and the lead marks the one it recommends. Press an answer, or write your own under **Other**. If you do not know, write that.

The lead does not ask what your computer has. It looks itself, and tells you what can run on it.

You stay on the page for all of this. You do not need the Terminal for a study.

## Keep track of each promise

Select **Before decision** below the message when the next decision needs all the work on your list. Enter each requirement on its own line. Open **Tasks** beside **Memory**, compare the file count with your list and filter by team. Submitted work still needs verification. **Discussion only** skips tracking this message. The [checklist guide](docs/TASKS.md) covers incomplete work and exceptions.

## When the team wants to run something on your computer

Training a model, installing a package, running a test: the team may not start any of these by itself.

1. The team writes down what it wants to run and what result it expects.
2. Under the conversation you see **Your next step** with the button **Allow run J1**. Press it. The page shows the exact command and its cost.
3. Press **Yes, I decide this**. The run starts in the background. It can take hours. The page shows what it prints.

If you trust the plan, you can choose **Let the team start runs without asking me, inside the budget**. You can take that back at any time.

## Step 4. When the team needs you, go to the page

Some decisions are only yours: saying yes to the plan, setting a budget, changing your mind, stopping. The team cannot take them for you.

1. Open **Research Framework**. In the browser, select **My studies**, open your study, and select **Decisions** at the top.
2. Press the button. The page shows exactly what will be written down.
3. Press **Yes, I decide this**. The research lead is told, and the team goes on.

The **Your next step** box under the conversation still shows questions and the next action. **Decisions** lists waiting decisions even when the team is busy. To review an amendment, select **Decide on change C1**, read the impact, and confirm your choice.

When the Writing Team saves a report, open **Reports and downloads** above the conversation. Select the saved PDF to download it. For a Markdown report, select **Open PDF preview**, then **Save as PDF**. Choose the **Save as PDF** destination in the print window. The Research Lead stays in the study conversation for questions or revisions.

When the Writing Team saves a Markdown manuscript, select **Check references**, then **Start check**. Open the results to see which references need attention, or select **Download reference check**. Ask the Research Lead to have the Evidence Verifier compare the paper’s claims with the sources. Use **Online lookup options** if you want to enable FastTrack for this study.

Beside the conversation is a panel. It shows the steps of your study. The rest is folded and opens with a press: the plan, the files that the team has written, what the reviewers found, and the full report.

## Find the budget and the conversations

- Select **Study settings** at the top of the study. Open **Run budget**, enter the total limit, and choose the unit. For a limit of 60 minutes, enter **60** and choose **Elapsed minutes**. Review the amount before you save it.
- Select **All conversations** at the top of the study to read or search saved messages. Select **Enable detailed tracing** there to keep detailed activity from future replies. ARF sets up MLflow on this computer after you select it.

## Choose the assistant and model

Use **Settings** for defaults. In an open study use **Next** to choose an assistant and model. Finish or stop a live turn, review the handoff and confirm. To continue immediately choose **Start a fresh session now**. A switch leaves the study record and independent runs in place. **Last reported** changes only when a host reports its model.

Open **Memory → Handoff** to see where the study stands. Use **Add note** to record a lesson with evidence. Review it before using it in another session. See [the operating guide](docs/CONTINUITY.md).

## A study you do not want

On **My studies**, select **Delete study** to move a study to Trash. You can restore it there. **Forget and keep files** removes the listing and keeps the folder. For eligible folders on supported systems, **Delete permanently** removes the study files after confirmation. On Windows this action is unavailable. Back up anything you need before deleting it.

Each study shows its folder and its last change, so you can tell two studies apart. The page does not let you start two studies with the same name.

## Another day

On Linux or macOS, run `arf app` in a terminal. On Linux you can also look for **Research Framework** among your programs. On a Mac use `~/Applications/Research Framework.command`. On Windows use the Start menu entry if available, or the PowerShell command printed by the installer.

## Good to know

- You can change your mind at any time. Tell the research lead on the page. It writes down what the change would cost, and you decide on the page.
- A study may end with "this idea does not work". That is an honest result, not a failure.
- If you like the terminal more than the page, type `arf` and choose a number. It does the same.
- On Linux or macOS, you can remove the framework with `sh ~/.adaptive-research-framework/app/install.sh --remove`. Your studies stay.
- The team's knowledge of ML tools comes from an open library. It keeps itself up to date. You do not have to do anything. You can turn this off under **Settings**.
- This framework is for AI and machine learning research.
- You choose an assistant after installation. Git is used for optional skill downloads. On Windows only the Claude Code integration needs Git Bash and explicit plugin registration.
