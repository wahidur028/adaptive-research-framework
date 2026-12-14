"use strict";
// The Research Framework page. Study data arrives as JSON and is written with textContent only,
// so text that an agent wrote can never run as a script. A test fails if this file sets HTML from data.
(function () {
  const main = document.getElementById("main");
  const tabsEl = document.getElementById("tabs");
  const homeLink = document.getElementById("workspace-home");
  const dialogEl = document.getElementById("dialog");
  const foot = document.getElementById("foot");
  let dialogSource = null;
  let releaseStudyActions = null;
  const view = { tab: "home", study: null, note: "", draft: "", say: "", busy: false, live: false, report: false, locked: false, checks: null,
    removing: null, open: {}, panel: {}, mark: "", follow: true, newProblem: "", sayProblem: "", own: "", answerProblem: "", files: {}, fileProblem: "" };
  const WHO = { you: "You", lead: "Research lead", team: "Team member", note: "Note" };
  const ASSISTANT = { claude: "Claude Code", codex: "Codex", ollama: "Ollama", vllm: "vLLM" };
  const isLocal = (host) => host === "ollama" || host === "vllm";
  function localControls(id) {
    const mode = h("select", { id },
      h("option", { value: "tools" }, "Research tools"),
      h("option", { value: "chat" }, "Chat only"));
    const address = h("p", { class: "quiet" });
    const detail = h("p", { class: "quiet" });
    const box = h("div", { class: "local-controls", hidden: "" },
      h("label", null, "Local model access", mode), address, detail);
    function describe() {
      detail.textContent = mode.value === "tools" ?
        "The model can use ARF’s role-checked tools and assign teams. It must pass a tool test. Research tools may access the network." :
        "Advice only. The model gets the handoff, your message and recent exchanges in this session. You can send reviewed excerpts. No independent file access, team assignments or automatic continuation.";
    }
    mode.onchange = describe;
    let port = 0;
    return { box, mode, show(data, saved) {
      box.hidden = !isLocal(data.assistant);
      port = data.port;
      mode.value = saved || data.mode || "chat";
      address.textContent = "127.0.0.1:" + port + " · Server on the ARF machine. A short test runs before saving or switching." +
        (data.assistant === "ollama" ? " For local-only operation, set OLLAMA_NO_CLOUD=1 on the Ollama service." : "");
      describe();
    }, payload: () => box.hidden ? {} : { port, mode:mode.value } };
  }
  const TABS = [["studies", "My studies"], ["setup", "Check my setup"], ["settings", "Settings"]];
  const STEP_WORD = { done: "Done", now: "Now", later: "Later", again: "Do again" };
  const STATE_WORD = { ok: "Works", problem: "Problem", unknown: "Not known yet" };

  function h(tag, props, ...kids) {
    const el = document.createElement(tag);
    for (const [key, value] of Object.entries(props || {})) {
      if (key === "class") el.className = value;
      else if (key === "onclick") el.addEventListener("click", value);
      else el.setAttribute(key, value);
    }
    for (const kid of kids.flat(Infinity)) {
      if (kid === null || kid === undefined || kid === false) continue;
      el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
    }
    return el;
  }

  async function api(path, body) {
    const options = { credentials: "same-origin" };
    if (body !== undefined) {
      options.method = "POST";
      options.headers = { "Content-Type": "application/json" };
      options.body = JSON.stringify(body);
    }
    let reply;
    try {
      reply = await fetch(path, options);
    } catch (error) {
      view.locked = true;
      throw new Error("The page lost its connection. Open Research Framework to reconnect.");
    }
    let data = {};
    try {
      data = await reply.json();
    } catch (error) {
      data = {};
    }
    if (reply.status === 401) view.locked = true;
    if (!reply.ok) {
      const error = new Error(data.error || "Something went wrong. Please try again.");
      error.status = reply.status;
      throw error;
    }
    return data;
  }

  function show(...nodes) {
    document.body.classList.toggle("workspace-locked", view.locked);
    if (view.locked) {
      historyList?.replaceChildren();
      renderedHistory = "";
      drafts.clear();
      closeDialog();
    }
    releaseStudyActions?.();
    releaseStudyActions = null;
    main.dataset.view = view.locked ? "locked" : view.tab;
    main.className = view.tab === "study" && !view.locked ? "wide" : "";
    const writer = document.activeElement;
    const restoreFocus = writer?.id === "say" && view.tab === "study" && writer.dataset.study === view.study;
    main.replaceChildren(...nodes.flat(Infinity).filter(Boolean));
    const newWriter = restoreFocus && main.querySelector("#say");
    if (newWriter && newWriter.dataset.study === writer.dataset.study) {
      newWriter.focus({ preventScroll: true });
      newWriter.setSelectionRange(writer.selectionStart, writer.selectionEnd, writer.selectionDirection);
      newWriter.scrollTop = writer.scrollTop;
    }
  }

  // Shared workspace navigation. Only the visibility preference is stored in the browser.
  const workspacePages = [TABS[0], ["history", "Conversation history"], ...TABS.slice(1)];
  const historyPanel = document.getElementById("sidebar-history");
  const historyToggle = document.getElementById("history-toggle");
  const historyToggleLabel = document.getElementById("history-toggle-label");
  const historyList = document.getElementById("history-list");
  const workspaceIcons = {
    trash: "M4 6h16 M9 6V3h6v3 M6 6l1 14h10l1-14 M10 10v6 M14 10v6",
    attach: "M21 11.5l-8.7 8.7a6 6 0 0 1-8.5-8.5l9.4-9.1a4 4 0 0 1 5.7 5.6l-9.5 9.3a2 2 0 0 1-2.8-2.8l8.6-8.5",
    studies: "M3 7a2 2 0 0 1 2-2h5l2.2 2.5H19a2 2 0 0 1 2 2V17a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z M3 10h18",
    create: "M14 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8 M10 14l.6-3L18.5 3a1.8 1.8 0 0 1 2.5 2.5l-8 7.9Z",
    search: "M17 10.5a6.5 6.5 0 1 1-13 0a6.5 6.5 0 1 1 13 0 M15.5 15.5l5 5",
    arrow: "M12 19V5 M5.5 11.5 12 5l6.5 6.5",
    open: "M5 12h14 M13 6l6 6-6 6",
    plus: "M4 12h16 M12 4v16",
    close: "M6 6l12 12 M18 6 6 18",
    details: "M5 4h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2 M15 4v16",
    copy: "M10 8h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-8a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2 M5 16H4a1 1 0 0 1-1-1V5a2 2 0 0 1 2-2h10a1 1 0 0 1 1 1v1",
    repeat: "M5 9a8 8 0 1 1-.5 5 M5 4v5h5",
    document: "M5 4c0-1 1-1.5 2-1.5h7L19 8v11.5A1.5 1.5 0 0 1 17.5 21h-11A1.5 1.5 0 0 1 5 19.5Z M14 3v5h5 M8.5 12h7 M8.5 16H14",
    clock: "M3 12a9 9 0 1 1 18 0 9 9 0 1 1-18 0 M12 7v5l3 2",
    history: "M3 5v5h5 M4 10a8.5 8.5 0 1 1 .5 6 M12 7.5V12l3 2",
    setup: "M4 12a8 8 0 1 0 16 0a8 8 0 1 0-16 0 M9 12l2 2 4-4",
    settings: "M4 6h16 M4 12h16 M4 18h16 M8 4v4 M16 10v4 M11 16v4",
    toggle: "M5 4h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2 M9 4v16",
    conversation: "M4 5h16v11H9l-4 3v-3H4z M8 9h8 M8 12h5",
  };
  const historyPreference = "arf-workspace-history";
  const compactNav = window.matchMedia("(max-width: 720px)");
  let desktopHistory = true;
  let historyVersion = 0;
  let renderedHistory = "";

  try {
    const saved = localStorage.getItem(historyPreference);
    if (saved === "open" || saved === "closed") desktopHistory = saved === "open";
  } catch {
    // The control still works when browser storage is disabled.
  }

  let historyExpanded = !compactNav.matches && desktopHistory;
  compactNav.addEventListener("change", () => {
    historyExpanded = !compactNav.matches && desktopHistory;
    applyHistoryPreference();
  });

  function workspaceIcon(name) {
    const namespace = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(namespace, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("class", "workspace-icon");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");
    const path = document.createElementNS(namespace, "path");
    path.setAttribute("d", workspaceIcons[name]);
    svg.append(path);
    return svg;
  }

  function applyHistoryPreference() {
    if (!historyToggle) return;
    const label = historyExpanded ? "Hide history" : "Show history";
    document.body.dataset.historyExpanded = String(historyExpanded);
    historyPanel.hidden = !historyExpanded;
    historyToggle.setAttribute("aria-expanded", String(historyExpanded));
    historyToggle.setAttribute("aria-label", label);
    historyToggle.title = label;
    historyToggleLabel.textContent = label;
  }

  if (historyToggle) {
    historyToggle.prepend(workspaceIcon("toggle"));
    applyHistoryPreference();
    historyToggle.addEventListener("click", () => {
      historyExpanded = !historyExpanded;
      applyHistoryPreference();
      if (compactNav.matches) return;
      desktopHistory = historyExpanded;
      try {
        localStorage.setItem(historyPreference, historyExpanded ? "open" : "closed");
      } catch {
        // Keep the preference for this page.
      }
    });
  }

  function updateHistorySelection() {
    if (!historyList) return;
    for (const button of historyList.querySelectorAll("button[data-study]")) {
      const active = (view.tab === "study" || view.tab === "history") && button.dataset.study === view.study;
      button.classList.toggle("on", active);
      if (active) button.setAttribute("aria-current", "location");
      else button.removeAttribute("aria-current");
    }
  }

  function visibleConversations(data) {
    return data.studies.filter((study) => !study.damaged);
  }

  async function workspaceOverview() {
    const request = ++historyVersion;
    const data = await api("/api/overview");
    if (!historyList || request !== historyVersion || view.locked) return data;
    document.getElementById("workspace-version").textContent = "Local workspace · v" + data.version;
    foot.textContent = "";
    const studies = visibleConversations(data).filter((s) => s.has_history).reverse();
    const signature = JSON.stringify(studies.map(({ path, name }) => [path, name]));
    if (signature !== renderedHistory) {
      renderedHistory = signature;
      historyList.replaceChildren(...(studies.length
        ? studies.map((study) => h("li", null,
          h("button", {
            type: "button",
            class: "workspace-history-item",
            title: study.name,
            "data-study": study.path,
            onclick: () => go("history", study.path),
          }, workspaceIcon("conversation"), h("span", null, study.name))))
        : [h("li", { class: "workspace-history-empty" }, "No study conversations yet.")]));
    }
    updateHistorySelection();
    return data;
  }

  function studyShortcut(study, select) {
    const stage = study.stage_name ? "Step " + study.step + " of " + study.total + " · " + study.stage_name : "Completed";
    const status = study.waiting ? "Decision pending" : study.workflow === "PAUSED" ? "Paused" : "";
    return h("button", { class: "study-shortcut", type: "button", onclick: select },
      workspaceIcon("document"), h("span", { class: "shortcut-name" },
        h("strong", null, study.name), h("span", { class: "quiet" }, stage)),
      status ? h("span", { class: "badge" }, status) : null,
      workspaceIcon("open"));
  }

  async function searchStudies() {
    if (view.locked || dialogEl.className !== "hidden") return;
    const input = h("input", { id: "study-search", type: "search", autocomplete: "off",
      "aria-label": "Search studies", placeholder: "Search by study name or folder" });
    const list = h("div", { class: "search-results" }, h("p", { class: "quiet" }, "Loading studies…"));
    const count = h("span", { class: "sr", role: "status" });
    const close = h("button", { type: "button", class: "icon-button", "aria-label": "Close search",
      onclick: closeDialog }, workspaceIcon("close"));
    openDialog(h("div", { class: "box search-box" },
      h("h2", { id: "dialog-title", class: "sr" }, "Search studies"),
      h("div", { class: "search-row" }, workspaceIcon("search"), input, close), count, list));
    input.focus();
    try {
      const data = await workspaceOverview();
      if (!input.isConnected) return;
      const studies = visibleConversations(data).reverse();
      function filter() {
        const q = input.value.trim().toLowerCase();
        const matches = studies.filter((s) => (s.name + " " + s.folder).toLowerCase().includes(q));
        count.textContent = matches.length + " studies found";
        list.replaceChildren(...matches.map((s) => studyShortcut(s, () => {
          closeDialog();
          go("study", s.path);
        })));
        if (!matches.length) list.append(h("p", { class: "quiet" },
          q ? "No matching studies. Try a different name." : "Start a study to see it here."));
      }
      input.addEventListener("input", filter);
      input.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.isComposing) list.querySelector("button")?.click();
        if (event.key === "ArrowDown") {
          event.preventDefault();
          list.querySelector("button")?.focus();
        }
      });
      list.addEventListener("keydown", (event) => {
        if (!["ArrowUp", "ArrowDown"].includes(event.key)) return;
        event.preventDefault();
        if (event.key === "ArrowUp") (event.target.previousElementSibling || input).focus();
        else event.target.nextElementSibling?.focus();
      });
      filter();
    } catch (error) {
      if (view.locked) { closeDialog(); locked(); }
      else list.textContent = error.message;
    }
  }

  const shortcutKey = /Mac|iPhone|iPad/.test(navigator.platform) ? "⌘ K" : "Ctrl K";
  document.getElementById("shortcuts").replaceChildren(
    h("button", { type: "button", id: "new-study", title: "New study", "aria-label": "New study",
      onclick: () => {
        if (view.tab === "home") document.getElementById("new-name")?.focus();
        else go("home");
      } }, workspaceIcon("create"), h("span", { class: "workspace-label" }, "New study")),
    h("button", { type: "button", id: "search-studies", title: "Search studies", "aria-label": "Search studies",
      "aria-keyshortcuts": "Control+k Meta+k", onclick: searchStudies },
      workspaceIcon("search"), h("span", { class: "workspace-label" }, "Search studies"), h("kbd", null, shortcutKey)));

  function drawTabs() {
    if (view.tab === "home") homeLink.setAttribute("aria-current", "page");
    else homeLink.removeAttribute("aria-current");
    if (!tabsEl.firstElementChild) {
      tabsEl.replaceChildren(...workspacePages.map(([key, label]) => h("button", {
        type: "button", class: "tab", "data-page": key, title: label,
        "aria-label": label, onclick: () => go(key),
      }, workspaceIcon(key), h("span", { class: "workspace-label" }, label))));
    }
    for (const button of tabsEl.children) {
      const active = button.dataset.page === (view.tab === "study" ? "studies" : view.tab);
      button.classList.toggle("on", active);
      if (active) button.setAttribute("aria-current", "page");
      else button.removeAttribute("aria-current");
    }
    updateHistorySelection();
  }

  async function drawConversationHistory() {
    const requested = view.study;
    const data = await workspaceOverview();
    if (view.tab !== "history" || view.study !== requested || view.locked) return;
    const studies = visibleConversations(data).filter((s) => s.has_history);
    const study = visibleConversations(data).find((item) => item.path === requested);
    if (study) {
      await allConversations(study);
      return;
    }
    show(h("h2", null, "Conversation history"),
      studies.length ? h("ul", { class: "workspace-history-index" },
        studies.slice().reverse().map((item) => h("li", null, h("button", {
          type: "button", class: "workspace-history-item", onclick: () => go("history", item.path),
        }, workspaceIcon("conversation"), h("span", null, item.name)))))
        : h("p", { class: "quiet" }, "No study conversations yet."));
  }

  function go(tab, study) {
    if (compactNav.matches && historyExpanded) {
      historyExpanded = false;
      applyHistoryPreference();
    }
    if (view.tab === "study" && view.study) {
      const previous = batches.get(view.study);
      if (previous) previous.repaint = null;
      if (view.say) drafts.set(view.study, view.say);
      else drafts.delete(view.study);
    }
    if (tab === "study" && view.study !== study && stackedStudy.matches) hideDetails = true;
    view.tab = tab;
    view.study = study || null;
    view.report = false;
    view.say = tab === "study" ? drafts.get(view.study) || "" : "";
    view.busy = false;
    view.removing = null;
    view.removalNotice = "";
    view.open = {};
    view.panel = {};
    view.mark = "";
    view.follow = true;
    view.newProblem = "";
    view.sayProblem = "";
    view.own = "";
    view.answerProblem = "";
    if (tab === "study") workspaceOverview().catch(() => {});
    window.scrollTo(0, 0);
    render();
  }

  homeLink.addEventListener("click", (event) => {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    go("home");
  });

  // A piece of text that is fetched when the person asks for it, and stays open while the page looks again.
  function reader(key, address, label, write) {
    const shown = view.open[key];
    const problem = h("span", { class: "error" });
    const button = h("button", { class: "link", onclick: async () => {
      if (shown !== undefined) {
        delete view.open[key];
        return render();
      }
      try {
        view.open[key] = write(await api(address));
        render();
      } catch (error) {
        problem.textContent = " " + error.message;
      }
    } }, shown !== undefined ? "Hide it" : label);
    return [button, problem, shown !== undefined ? h("pre", { class: "opened" }, shown) : null];
  }

  // ---- the conversation with the research lead --------------------------------------------------------

  // The lead writes with a little markdown: **bold**, `code`, [a link](https://…) and lists. This makes
  // elements for exactly those and writes everything else as text, so nothing an agent wrote can run.
  function inline(text) {
    const out = [];
    const mark = /\*\*([^*]+)\*\*|`([^`]+)`|\[([^\]]+)\]\(([^)\s]+)\)/g;
    let at = 0;
    for (let found = mark.exec(text); found; found = mark.exec(text)) {
      if (found.index > at) out.push(text.slice(at, found.index));
      if (found[1] !== undefined) out.push(h("strong", null, found[1]));
      else if (found[2] !== undefined) out.push(h("code", null, found[2]));
      else if (found[4].startsWith("https://") || found[4].startsWith("http://")) out.push(h("a", { href: found[4], target: "_blank", rel: "noopener noreferrer" }, found[3]));
      else out.push(found[0]);
      at = found.index + found[0].length;
    }
    if (at < text.length) out.push(text.slice(at));
    return out;
  }

  function rich(text) {
    const blocks = [];
    let list = null;
    let para = [];
    const endPara = () => { if (para.length) blocks.push(h("p", null, inline(para.join(" ")))); para = []; };
    for (const line of String(text).split("\n")) {
      const item = /^(\s*)(?:[-*]|\d+[.)])\s+(.*)$/.exec(line);
      if (item) {
        endPara();
        if (!list) { list = h("ul", null); blocks.push(list); }
        list.append(h("li", { class: item[1].length >= 2 ? "deeper" : "" }, inline(item[2])));
      } else if (!line.trim()) {
        endPara();
        list = null;
      } else {
        list = null;
        para.push(line.trim());
      }
    }
    endPara();
    return blocks;
  }

  function speaker(entry) {
    return (entry.who === "team" && entry.team_name) || WHO[entry.who] || "Note";
  }

  // ARF chat controls
  const chatSending = new Set();
  const drafts = new Map();
  const stackedStudy = window.matchMedia("(max-width: 1100px)");
  let hideDetails = stackedStudy.matches;
  let desktopDetails = true;
  stackedStudy.addEventListener("change", () => {
    hideDetails = stackedStudy.matches || !desktopDetails;
    applyDetails();
  });

  function applyDetails() {
    const sidebar = document.getElementById("study-details");
    const toggle = document.getElementById("toggle-details");
    if (!sidebar || !toggle) return;
    sidebar.hidden = hideDetails;
    sidebar.parentElement.classList.toggle("focus-mode", hideDetails);
    toggle.setAttribute("aria-expanded", String(!hideDetails));
    toggle.title = hideDetails ? "Show study details" : "Hide study details";
    toggle.setAttribute("aria-label", toggle.title);
  }


  function resizeMessageBox(box) {
    if (CSS.supports("field-sizing", "content")) return;
    box.style.height = "auto";
    box.style.height = (box.scrollHeight + box.offsetHeight - box.clientHeight) + "px";
  }

  function messageActions(entry, studyPath) {
    const status = h("span", { class: "message-status", role: "status" });
    const copy = h("button", { type: "button", title: "Copy", "aria-label": "Copy", onclick: async () => {
      try {
        await navigator.clipboard.writeText(entry.text);
        status.textContent = "Copied";
      } catch {
        status.textContent = "Select the message text to copy it.";
      }
    } }, workspaceIcon("copy"));
    const followUp = entry.who === "you" && studyPath;
    return h("div", { class: "message-actions" },
      copy,
      followUp ? h("button", { type: "button", class: "message-follow-up", "aria-label": "Edit", title: "Edit", onclick: () => {
        const box = document.getElementById("say");
        if (!box || studyPath !== view.study) return;
        if (box.value.trim() && box.value !== entry.text) {
          status.textContent = "Finish or clear your current draft first.";
          box.focus();
          return;
        }
        box.value = entry.text;
        box.dispatchEvent(new Event("input", { bubbles: true }));
        box.focus();
        box.setSelectionRange(box.value.length, box.value.length);
      } }, workspaceIcon("create")) : null,
      followUp ? h("button", { type: "button", class: "message-follow-up", "aria-label": "Re-send", title: "Re-send", onclick: async (event) => {
        if (!document.getElementById("say") || studyPath !== view.study) return;
        const button = event.currentTarget;
        button.disabled = true;
        try {
          await say({ path: studyPath }, entry.text, true);
        } catch (error) {
          status.textContent = error.message;
        } finally {
          button.disabled = false;
        }
      } }, workspaceIcon("repeat")) : null,
      status);
  }

  function talkNodes(chat, studyPath) {
    const nodes = chat.entries.map((entry) => {
      if (entry.who === "work") return h("div", { class: "msg work" }, entry.text);
      if (entry.who === "you") return h("div", { class: "msg you" },
        h("div", { class: "said" }, entry.text), messageActions(entry, studyPath));
      if (entry.who === "note") return h("div", { class: "msg note" }, h("div", { class: "said" }, entry.text));
      return h("div", { class: "msg " + entry.who }, h("div", { class: "who" }, speaker(entry)), entry.audit ? h("div", { class: "task-audit" }, entry.audit) : null, h("div", { class: "said" }, rich(entry.text)),
        ["lead", "team"].includes(entry.who) ? messageActions(entry, studyPath) : null);
    });
    if (!nodes.length) nodes.push(h("div", { class: "msg empty" },
      h("p", null, "Ask your research question to begin."),
      h("p", { class: "quiet" }, "For example: Is it better to give an AI model documents to read, or to train it again?")));
    if (chat.busy) nodes.push(h("div", { class: "msg work", id: "working" }, h("span", { class: "pulse" }), "The research session is running. This can take a few minutes."));
    return nodes;
  }

  async function refreshTalk() {
    const box = document.getElementById("talk");
    if (!box || view.tab !== "study") return;
    const path = view.study;
    try {
      const chat = await api("/api/chat?path=" + encodeURIComponent(path));
      if (!box.isConnected || path !== view.study || view.tab !== "study") return;
      const grew = box.childElementCount !== Math.max(chat.entries.length, 1) + (chat.busy ? 1 : 0);
      if (grew) {
        const atEnd = box.scrollHeight - box.scrollTop - box.clientHeight < 80;
        box.replaceChildren(...talkNodes(chat, path));
        if (atEnd) box.scrollTop = box.scrollHeight;
      }
      const changed = view.busy !== chat.busy;
      view.busy = chat.busy;
      const name = document.getElementById("assistant");
      if (name) {
        name.textContent = chat.model ? "Last reported · " + ASSISTANT[chat.assistant] : "";
        name.hidden = !chat.model;
      }
      const model = document.getElementById("model");
      if (model) model.textContent = "Model: " + (chat.model || "not used yet");
      if (changed) render();
    } catch (error) {
      if (view.locked) locked();
    }
  }

  // Drafts are local to a study. A server copy persists independently of its selection in a message.
  const batches = new Map();
  let beforeStudy = [];
  const selectedSources = (path) => view.files[path] || (view.files[path] = []);
  function batch(path) {
    if (!batches.has(path)) batches.set(path, { busy: false, fresh: new Set(), status: "", errors: [], repaint: null });
    return batches.get(path);
  }
  function forgetSelection(path) {
    const state = batches.get(path);
    if (state?.controller) state.controller.abort();
    batches.delete(path);
    delete view.files[path];
  }
  function chooseSource(path, name) {
    const list = selectedSources(path);
    if (list.some((n) => n === name || (n.endsWith("/") && name.startsWith(n)))) return;
    if (name.endsWith("/")) view.files[path] = list.filter((n) => !n.startsWith(name));
    selectedSources(path).push(name);
  }

  function fileControls(prefix, onPick, advice = false) {
    const picker = h("input", { type: "file", multiple: "multiple", id: prefix + "pick-files", class: "hidden", "aria-label": "Files for the team" });
    const folder = h("input", { type: "file", multiple: "multiple", webkitdirectory: "", id: prefix + "pick-folder", class: "hidden", "aria-label": "Choose a folder" });
    const filesButton = h("button", { type: "button", id: prefix + (advice ? "attach-files" : "add-files"), "aria-label": "Add files", title: "Attach one or more files", onclick: () => picker.click() }, workspaceIcon("attach"), "Files");
    const folderButton = h("button", { type: "button", id: prefix + "add-folder", "aria-label": "Add folder", title: "Upload a folder including subfolders", onclick: () => {
      if (!("webkitdirectory" in folder)) {
        onPick([], "This browser cannot select folders. Use Files or a browser with folder selection.");
        return;
      }
      folder.click();
    } }, workspaceIcon("studies"), "Folder");
    for (const control of [picker, folder]) {
      control.addEventListener("change", () => {
        const rows = Array.from(control.files, (file) => ({ file, source: file.webkitRelativePath || file.name }));
        control.value = "";
        if (control === folder && rows.some((row) => !row.source.includes("/"))) {
          onPick([], "Your browser did not provide the folder paths. Use the Files button instead.");
        } else if (rows.length) onPick(rows);
      });
    }
    return { picker, folder, filesButton, folderButton };
  }

  async function dropped(data) {
    // Snapshot entries while the drop event grants access. Chromium may return directory entries in batches.
    const plain = Array.from(data.files);
    if (!plain.length && !Array.from(data.items || []).some((item) => item.kind === "file")) {
      throw new Error("Drop files or a folder here.");
    }
    const roots = Array.from(data.items || []).filter((item) => item.kind === "file").map((item) => item.webkitGetAsEntry?.());
    if (!roots.some((item) => item?.isDirectory)) return plain.map((file) => ({ file, source: file.name }));
    const rows = [];
    async function collect(item, parent) {
      if (!item) throw new Error("Could not read an item. Use Files or Folder instead.");
      const source = parent + item.name;
      if (item.isFile) {
        const file = await new Promise((resolve, reject) => item.file(resolve, reject));
        rows.push({ file, source });
      } else if (item.isDirectory) {
        const reader = item.createReader();
        let group;
        do {
          group = await new Promise((resolve, reject) => reader.readEntries(resolve, reject));
          for (const child of group) await collect(child, source + "/");
        } while (group.length);
      }
    }
    for (const item of roots) await collect(item, "");
    return rows;
  }

  function dropTarget(target, receive, issue) {
    target.addEventListener("dragover", (event) => { event.preventDefault(); target.classList.add("drop"); });
    target.addEventListener("dragleave", () => target.classList.remove("drop"));
    target.addEventListener("drop", (event) => {
      event.preventDefault();
      target.classList.remove("drop");
      if (event.dataTransfer) receive(dropped(event.dataTransfer)).catch(issue);
    });
  }

  function blockedSource(source) {
    return source.split("/").some((part) => !part || part.startsWith(".") ||
      /^(?:__pycache__|node_modules|__macosx|thumbs\.db|desktop\.ini|credentials(?:\.json)?|id_(?:rsa|dsa|ed25519|ecdsa)|secrets\.(?:json|ya?ml)|env|netrc)$/i.test(part) ||
      /\.(?:pem|p12|pfx|key|kdbx|jks|part)$/i.test(part));
  }

  async function uploadSources(path, incoming) {
    const state = batch(path);
    if (state.busy || chatSending.has(path)) throw new Error("Wait for the current upload or message.");
    const controller = new AbortController();
    Object.assign(state, { busy: true, controller, errors: [], status: "Checking your selection…" });
    state.repaint?.();
    const folders = new Map();
    let count = 0, uploaded = 0;
    try {
      const rows = await incoming;
      if (!rows.length) throw new Error("No files found. Empty folders are skipped.");
      const files = rows.map((row) => row.file);
      for (const file of files) {
        if (controller.signal.aborted) break;
        const source = rows[count++].source;
        if (!file.size || blockedSource(source)) {
          state.errors.push(source + (!file.size ? " · Empty file" : " · Hidden, sensitive or reserved"));
          continue;
        }
        state.status = "Uploading " + count + " of " + files.length + " · " + source;
        state.repaint?.();
        try {
          const query = new URLSearchParams({ path, name: file.name });
          const parts = source.split("/");
          let top = "";
          if (parts.length > 1) {
            const first = parts.shift();
            if (!folders.has(first)) {
              const made = await api("/api/given/folder", { path, name: first });
              folders.set(first, made.name);
            }
            top = folders.get(first);
            query.set("folder", top);
            query.set("relative", parts.join("/"));
          }
          const reply = await fetch("/api/upload?" + query,
            { method: "POST", credentials: "same-origin", body: file, signal: controller.signal });
          let data = {};
          try { data = await reply.json(); } catch (error) { data = {}; }
          if (!reply.ok || !data.name) throw new Error(data.error || "The upload failed.");
          if (batches.get(path) !== state) return;
          chooseSource(path, top ? top + "/" : data.name);
          if (!top) state.fresh.add(data.name);
          uploaded++;
        } catch (error) {
          if (controller.signal.aborted) break;
          state.errors.push(source + " · " + error.message);
        }
      }
    } catch (error) {
      state.errors.push(error.message);
    } finally {
      state.busy = false;
      state.controller = null;
      state.status = (controller.signal.aborted ? "Stopped. " : "Last upload · ") + uploaded + (uploaded === 1 ? " file saved." : " files saved.");
      if (state.errors.length) state.status += " " + state.errors.length + " skipped or failed.";
      state.repaint?.();
    }
  }

  function studyFiles(study) {
    const path = study.path;
    const state = batch(path);
    const pending = new Set(selectedSources(path));
    const search = h("input", { id: "source-search", type: "search", placeholder: "Find a file or folder", "aria-label": "Search study filenames" });
    const location = h("div", { class: "row source-location" });
    const results = h("div", { class: "source-list" });
    const status = h("p", { class: "quiet small", role: "status" });
    const more = h("button", { type: "button", hidden: "" }, "Show more");
    const apply = h("button", { class: "go", id: "apply-sources", onclick: () => {
      view.files[path] = [];
      for (const name of pending) chooseSource(path, name);
      state.status = "";
      state.fresh.clear();
      state.errors = [];
      state.repaint?.();
      closeDialog();
    } });
    const update = () => { apply.textContent = pending.size ? "Attach selected (" + pending.size + ")" : "Clear selection"; };
    update();
    let parent = "", sequence = 0, offset = 0, timer;
    async function list(extend = false) {
      const id = ++sequence;
      if (!extend) { offset = 0; results.replaceChildren(); }
      location.replaceChildren(parent ? h("button", { onclick: () => navigate(parent.split("/").slice(0,-1).join("/")) }, "Up one level") : "",
        h("strong", null, parent || "All study files"));
      more.hidden = true;
      status.textContent = "Reading files…";
      try {
        const page = await api("/api/given/list", { path, parent, search: search.value, offset });
        if (id !== sequence || !results.isConnected) return;
        for (const row of page.items) {
          const box = h("input", { type: "checkbox", "aria-label": "Attach " + row.name });
          box.checked = pending.has(row.name);
          box.onchange = () => {
            if (box.checked) pending.add(row.name);
            else pending.delete(row.name);
            update();
            for (const field of results.querySelectorAll("input")) {
              field.disabled = [...pending].some((n) => n.endsWith("/") && field.dataset.name.startsWith(n) && field.dataset.name !== n);
            }
          };
          box.dataset.name = row.name;
          box.disabled = [...pending].some((n) => n.endsWith("/") && row.name.startsWith(n) && row.name !== n);
          const label = row.name.slice(parent ? parent.length + 1 : 0);
          results.append(h("div", { class: "source-item" },
            h("label", null, box, workspaceIcon(row.folder ? "studies" : "document"), h("span", null, label)),
            row.folder ? h("button", { onclick: () => navigate(row.name.slice(0, -1)) }, "Open") : h("span", { class: "quiet small" }, size(row.size))));
        }
        offset += page.items.length;
        more.hidden = offset >= page.total;
        status.textContent = page.total ? offset + " of " + page.total + " items" : search.value ? "No matching files." : "No files yet. Use Files or Folder beside your message.";
      } catch (error) { if (id === sequence) status.textContent = error.message; }
    }
    function navigate(where) {
      parent = where;
      search.value = "";
      list();
    }
    search.oninput = () => { clearTimeout(timer); timer = setTimeout(() => list(), 180); };
    more.onclick = () => list(true);
    studyDialog("Study files",
      h("p", { class: "quiet" }, "Saved in this study. Select a folder to include its contents. Deselect it to pick individual files. Clearing a selection keeps the saved copies."),
      search, location, results, status, more,
      h("div", { class: "row" }, apply, h("button", { onclick: () => { pending.clear(); update(); list(); } }, "Deselect all"), h("button", { onclick: closeDialog }, "Cancel")));
    list();
  }

  async function reviewExcerpts(study, text, files, expected) {
    const path = study.path;
    const status = h("p", { class: "quiet", role: "status" }, "Finding relevant text on the ARF server…");
    const body = h("div", { class: "source-excerpts" });
    const submit = h("button", { class: "go", id: "send-excerpts", disabled: "" }, "Send excerpts");
    const dialog = studyDialog("Review excerpts",
      h("p", null, labelChoice(expected)), status, body,
      h("div", { class: "row" }, submit, h("button", { onclick: closeDialog }, "Cancel")));
    try {
      const preview = await api("/api/given/preview", { path, files, text, expected });
      if (!dialog.isConnected) return;
      status.textContent = "Excerpts from " + preview.included + " of " + preview.total + " files. " +
        "Only the text shown below and its source names will accompany your question and usual chat context. Detailed tracing, if enabled, may record them.";
      if (preview.notes.length) body.append(h("details", null, h("summary", null, "Extraction notes (" + preview.note_count + ")"),
        preview.notes.map((note) => h("p", { class: "small" }, note)),
        preview.note_count > preview.notes.length ? h("p", null, "Showing the first 25 notes.") : null));
      for (const fragment of preview.excerpts) body.append(h("article", null, h("strong", null, fragment.source), h("pre", null, fragment.text)));
      submit.disabled = false;
      submit.onclick = async () => {
        submit.disabled = true;
        try {
          if (view.study !== path || (view.say.trim() || "I added files for you.") !== text || JSON.stringify(selectedSources(path)) !== JSON.stringify(files)) {
            throw new Error("The draft changed. Review it again.");
          }
          await say(study, text, false, preview.proof);
          if (dialog.isConnected) closeDialog();
        } catch (error) { status.className = "error"; status.textContent = error.message; }
      };
    } catch (error) { status.className = "error"; status.textContent = error.message; }
  }

  async function say(study, text, repeat = false, proof = null) {
    const path = study.path;
    if (view.busy || chatSending.has(path)) throw new Error("The team is still working. Try again when it finishes.");
    const draft = view.say;
    if (batch(path).busy) throw new Error("Wait for the upload to finish.");
    const files = repeat ? [] : [...selectedSources(path)];
    chatSending.add(path);
    try {
      const a = study.assistant_state || (await api("/api/study?path=" + encodeURIComponent(path))).assistant_state;
      if (a.error) throw new Error(a.error);
      if (a.different) { assistantDialog(study); throw new Error("Confirm your study assistant, then send your message."); }
      const expected = { ...a.selected, revision: a.revision };
      if (files.length && new Blob([JSON.stringify({ path, text, files, expected })]).size > 65300) {
        throw new Error("This selection and message are too long. Select a folder in Study files or send a smaller group.");
      }
      if (files.length && a.selected.mode === "chat" && !proof) return await reviewExcerpts(study, text, files, expected);
      await api("/api/chat/send", { path, text, files, expected, tracking: repeat ? "discussion" : (batch(path).tracking || "auto"), ...(proof ? { attachment_proof: proof } : {}) });
    } finally {
      chatSending.delete(path);
    }
    if (!repeat && drafts.get(path) === draft) drafts.delete(path);
    if (!repeat) {
      view.files[path] = selectedSources(path).filter((name) => !files.includes(name));
      const state = batch(path);
      state.tracking = "auto";
      state.fresh.clear();
      state.status = "";
      state.errors = [];
    }
    if (view.tab !== "study" || view.study !== path) return;
    if (!repeat && view.say === draft) view.say = "";
    view.sayProblem = "";
    view.busy = true;
    view.follow = true;
    render();
  }

  // The research lead's open question: one press on an answer, or the person's own words under "Other".
  function questionCard(study) {
    const asked = study.question;
    const problem = h("p", { class: "error" }, view.answerProblem);
    const give = async (answer) => {
      try {
        await api("/api/answer", Object.assign({ path: study.path, question: asked.id }, answer));
        view.own = "";
        view.answerProblem = "";
        view.busy = true;
        view.follow = true;
        render();
      } catch (error) {
        view.answerProblem = error.message;
        problem.textContent = error.message;
      }
    };
    const own = h("input", { type: "text", id: "own-answer", placeholder: "Write your own answer…", "aria-label": "Your own answer" });
    own.value = view.own;
    own.addEventListener("input", () => { view.own = own.value; });
    own.addEventListener("keydown", (event) => { if (event.key === "Enter") give({ text: own.value }); });
    return h("div", { class: "next", id: "question" },
      h("div", { class: "nexthead" }, "Your next step: answer question " + asked.number),
      h("p", { class: "ask" }, asked.text),
      asked.why ? h("p", { class: "quiet" }, "Why this matters: " + asked.why) : null,
      asked.options.map((option, index) => h("button", { class: "option", "data-choice": String(index + 1), onclick: () => give({ choice: index + 1 }) },
        h("span", null, option), asked.recommended === index + 1 ? h("span", { class: "badge" }, "The lead recommends this") : null)),
      h("div", { class: "ownrow" },
        h("label", { for: "own-answer" }, "Other:"), own,
        h("button", { id: "send-own", onclick: () => give({ text: own.value }) }, "Send my own answer")),
      problem);
  }

  // What the person does next, always in the same place: right under the conversation.
  async function showDetail(key) {
    hideDetails = false;
    if (!stackedStudy.matches) desktopDetails = true;
    view.panel[key] = true;
    await render();
    document.getElementById("panel-" + key)?.focus();
  }

  function nextStep(study, chat, followUp) {
    if (chat.busy) return h("div", { class: "next quietnext", id: "next" },
      h("div", { class: "nexthead" }, "Research session running"),
      h("p", { class: "quiet" }, study.words.working),
      h("div", { class: "row" }, h("button", { id: "stop-talk", onclick: async () => { await api("/api/chat/stop", { path: study.path }); } }, "Stop the team")));
    if (study.question) return questionCard(study);
    // Each decision that waits gets its own lines: why the team needs it, then its button.
    const waiting = study.choices.filter((choice) => choice.waiting);
    if (waiting.length) return h("div", { class: "next", id: "next" },
      h("div", { class: "nexthead" }, "Your next step"),
      waiting.map((choice, index) => h("div", { class: "need", "data-action": choice.action },
        waiting.findIndex((other) => other.action === choice.action) === index && choice.why ? h("p", null, choice.why) : null,
        h("div", { class: "row" },
          h("button", { class: index ? "" : "go", onclick: () => decide(study, choice) }, choice.label),
          choice.action === "confirm" ? h("button", { id: "read-plan", onclick: () => showDetail("plan") }, "Read the plan first") : null))),
      h("p", { class: "quiet" }, study.words.disagree));
    if (study.finished) return h("div", { class: "next quietnext", id: "next" },
      h("div", { class: "nexthead" }, "All " + study.total + " steps are done"),
      h("p", { class: "quiet" }, followUp
        ? "The study steps are complete. You can still ask the research lead about decisions, report changes or fixes."
        : "The files and the full report are in the panel beside the conversation."));
    // A run is in progress and nothing waits for the person: the team works, although no session runs.
    // The page tells the lead when the run ends, so there is nothing to press.
    if (study.running.length) return h("div", { class: "next quietnext", id: "next" },
      h("div", { class: "nexthead" }, "Study run in progress"),
      h("p", { id: "run-now" }, (study.running.length === 1 ? "Run " + study.running[0] + " is" : "Runs " + study.running.join(", ") + " are") + " in progress on this computer."),
      h("p", { class: "quiet" }, study.words.working),
      h("div", { class: "row" }, h("button", { id: "show-runs", onclick: () => showDetail("runs") }, "Show the runs")));
    if (study.starting?.length) return h("div", { class: "next quietnext", id: "next" },
      h("div", { class: "nexthead" }, "Starting the approved run"),
      h("p", { class: "quiet" }, "The computer is waiting for the job supervisor."));
    if (study.runs_need_check?.length) return h("div", { class: "next", id: "next" },
      h("div", { class: "nexthead" }, "Check the run status"),
      h("p", null, "Execution or settlement is unverified for " + study.runs_need_check.join(", ") + "."),
      h("button", { id: "show-runs", onclick: () => showDetail("runs") }, "Show the runs"));
    if (study.assistant_state?.selected?.mode === "chat") return h("p", { class: "quiet", id: "advisory" },
      "Chat only · Choose Research tools in Next to edit files or run tasks.");
    if (study.empty || !chat.entries.length) return null;
    const problem = h("p", { class: "error" });
    return h("div", { class: "next", id: "next" },
      h("div", { class: "nexthead" }, "Your next step"),
      h("p", null, study.words.stopped),
      h("div", { class: "row" }, h("button", { class: "go", id: "go-on", onclick: async () => {
        try {
          await say(study, "Go on with the next step.");
        } catch (error) {
          problem.textContent = error.message;
        }
      } }, "Go on with the next step")),
      problem);
  }

  function composer(study) {
    const path = study.path, state = batch(path);
    const advice = study.assistant_state?.selected?.mode === "chat";
    const box = h("textarea", { id: "say", rows: "1", placeholder: advice ? "Ask about the study or your files" : "Message the lead", "aria-label": "Your message to the research lead" });
    box.dataset.study = path;
    box.value = view.say;
    requestAnimationFrame(() => { if (box.isConnected) resizeMessageBox(box); });
    const problem = h("p", { class: "error" }, view.sayProblem);
    const chips = h("div", { class: "chips", id: "added-files" });
    const fileState = h("p", { class: "quiet small", id: "files-state", role: "status" });
    const fileProblem = h("p", { class: "error small", id: "files-problem", role: "alert" });
    const issue = (error) => { fileProblem.textContent = error.message; };
    const receive = (rows) => uploadSources(path, rows);
    const controls = fileControls("", (rows, message) => message ? issue(new Error(message)) : receive(rows).catch(issue), advice);
    const library = h("button", { type: "button", id: "study-files", onclick: () => studyFiles(study) }, workspaceIcon("search"), "Study files");
    const cancel = h("button", { type: "button", onclick: () => state.controller?.abort() }, "Stop upload");
    const send = async () => {
      if (state.busy) return;
      if (!box.value.trim() && !selectedSources(path).length) {
        box.focus();
        return;
      }
      try {
        await say(study, box.value.trim() || "I added files for you.");
      } catch (error) {
        view.sayProblem = error.message;
        problem.textContent = error.message;
      }
    };
    box.addEventListener("input", () => {
      view.say = box.value;
      resizeMessageBox(box);
      view.sayProblem = "";
      problem.textContent = "";
    });
    box.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        send();
      }
    });
    const button = h("button", { class: "go", id: "send", title: "Send message", "aria-label": "Send", onclick: send }, workspaceIcon("arrow"));
    const tracking = h("select", { id: "task-tracking", "aria-label": "Task tracking for this message", title: "Tracked instructions and file names stay in this study after clearing chat. Discussion skips registration for this message." },
      h("option", {value:"auto"}, "Auto tasks"), h("option", {value:"decision"}, "Before decision"),
      h("option", {value:"final"}, "By final step"), h("option", {value:"discussion"}, "Discussion only"));
    tracking.value = state.tracking || "auto";
    tracking.onchange = () => { state.tracking = tracking.value; };
    const whole = h("div", { class: "composer" }, chips,
      h("div", { class: "sayrow" }, box, button),
      h("div", { class: "source-actions" }, controls.filesButton, controls.folderButton, library, cancel, tracking),
      controls.picker, controls.folder, fileState, fileProblem, problem);
    function chip(name) {
      const fresh = state.fresh.has(name);
      const label = (fresh ? "Delete new upload from this study · " : "Detach from this message · ") + name;
      const remove = h("button", { class: "x", title: label, "aria-label": label, onclick: async () => {
        if (chatSending.has(path) || state.busy) return;
        remove.disabled = true;
        try {
          if (fresh) {
            state.busy = true;
            state.status = "Removing " + name;
            state.repaint?.();
            await api("/api/given/remove", { path, name });
            state.fresh.delete(name);
          }
          view.files[path] = selectedSources(path).filter((other) => other !== name);
        } catch (error) { state.errors.push(error.message); }
        finally { state.status = ""; state.busy = false; state.repaint?.(); }
      } }, fresh ? workspaceIcon("trash") : "×");
      return h("span", { class: "chip file" }, h("span", null, name), remove);
    }
    state.repaint = () => {
      for (const item of [controls.filesButton, controls.folderButton, library, button]) item.disabled = state.busy;
      cancel.hidden = !state.controller;
      fileState.textContent = state.status;
      fileProblem.textContent = "";
      if (state.busy) return;
      const selected = selectedSources(path);
      chips.replaceChildren(...selected.map(chip));
      fileProblem.textContent = state.errors.slice(0, 5).join(" · ") +
        (state.errors.length > 5 ? " and " + (state.errors.length - 5) + " more." : "");
      if (selected.length) fileState.textContent += " " + (advice
        ? "Press Send to review excerpts before sharing them."
        : "Write your message and press Send. The research lead gets the files with your message.");
      button.title = advice && selected.length ? "Review excerpts" : "Send message";
    };
    state.repaint();
    dropTarget(whole, receive, issue);
    return whole;
  }

  function size(bytes) {
    if (bytes >= 1024 * 1024 * 1024) return (bytes / 1024 / 1024 / 1024).toFixed(1) + " GB";
    if (bytes >= 1024 * 1024) return (bytes / 1024 / 1024).toFixed(1) + " MB";
    return Math.max(1, Math.round(bytes / 1024)) + " kB";
  }

  function locked() {
    show(
      h("section", { class: "card", "aria-labelledby": "reconnect-title" },
        h("h2", { id: "reconnect-title" }, "Reconnect to Research Framework"),
        h("p", null, "Select Open Research Framework to open your studies in a fresh browser tab."),
        h("div", { class: "row" },
          h("a", { class: "reconnect-action", href: "arf-open://browser" }, "Open Research Framework"),
          h("button", { onclick: () => { view.locked = false; render(); } }, "Try again")),
        h("p", { class: "quiet" }, "If a new tab does not open, select Research Framework from your applications menu."))
    );
  }

  function failed(error) {
    if (view.locked) return locked();
    show(h("h2", null, "That did not work"), h("p", { class: "error" }, error.message));
  }

  function copyLine(line) {
    const button = h("button", { onclick: async () => {
      try {
        await navigator.clipboard.writeText(line);
        button.textContent = "Copied";
      } catch (error) {
        button.textContent = "Select the line and copy it";
      }
    } }, "Copy this line");
    return [h("code", { class: "line" }, line), button];
  }

  // ---- start a study and browse saved studies --------------------------------------------------

  async function drawHome() {
    const overview = await workspaceOverview();
    if (view.tab !== "home" || view.locked) return;
    if (!overview.assistant) return go("settings");
    const name = h("input", { type: "text", id: "new-name", maxlength: "80", placeholder: "Study name or topic", autocomplete: "off" });
    name.value = view.draft;
    const problem = h("p", { class: "error", id: "new-problem", role: "status" }, view.newProblem);
    name.addEventListener("input", () => {
      view.draft = name.value;
      view.newProblem = "";
      problem.textContent = "";
    });
    const startButton = h("button", { type: "submit", class: "go", id: "start-study", title: "Start study" },
      h("span", null, "Start study"), workspaceIcon("arrow"));
    const form = h("form", { class: "topic-form", "aria-labelledby": "home-title" },
      h("label", { for: "new-name", class: "sr" }, "Research topic or short study name"),
      h("div", { class: "topic-row" }, name, startButton), problem);
    const queued = h("div", { class: "chips", role: "status", id: "queued-files" });
    const showQueue = () => {
      queued.replaceChildren();
      if (!beforeStudy.length) return;
      const roots = [...new Set(beforeStudy.map((row) => row.source.split("/")[0]))];
      queued.append(h("span", { class: "small quiet" }, count(beforeStudy.length, "file") + " to upload when you start · " +
        roots.slice(0, 3).join(", ") + (roots.length > 3 ? "…" : "")),
        h("button", { type: "button", class: "link", onclick: () => { beforeStudy = []; showQueue(); } }, "Clear"));
    };
    const stage = (rows, issue) => {
      if (view.tab !== "home" || !form.isConnected) return;
      problem.textContent = issue || (rows.length ? "" : "This folder has no files.");
      beforeStudy = beforeStudy.concat(rows);
      showQueue();
    };
    const controls = fileControls("home-", stage);
    const sources = h("div", { class: "home-sources" },
      h("div", { class: "source-actions" }, controls.filesButton, controls.folderButton), controls.picker, controls.folder, queued);
    showQueue();
    const drag = async (incoming) => {
      if (startButton.disabled) return;
      startButton.disabled = true;
      try { stage(await incoming); }
      finally { startButton.disabled = false; }
    };
    for (const target of [form, sources]) dropTarget(target, drag, (error) => { problem.textContent = error.message; });

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (startButton.disabled) return;
      startButton.disabled = true;
      try {
        const made = await api("/api/new-study", { name: name.value });
        view.draft = "";
        view.note = made.note;
        if (beforeStudy.length) {
          const queuedRows = beforeStudy;
          beforeStudy = [];
          uploadSources(made.path, queuedRows).catch((error) => batch(made.path).errors.push(error.message));
        }
        go("study", made.path);
      } catch (error) {
        if (view.locked) return locked();
        startButton.disabled = false;
        view.newProblem = error.message;
        problem.textContent = error.message;
      }
    });
    const recent = visibleConversations(overview).reverse().slice(0, 3);
    const examples = ["Sleep and memory", "Model reproducibility", "Retrieval methods"];
    const continued = recent.length ? h("section", { class: "continue-list", "aria-labelledby": "continue-heading" },
      h("div", { class: "list-heading" }, h("h3", { id: "continue-heading" }, "Continue a study"),
        h("button", { type: "button", class: "link", onclick: () => go("studies") }, "View all")),
      recent.map((item) => studyShortcut(item, () => go("study", item.path))))
      : h("div", { class: "examples" }, h("span", { class: "quiet" }, "Try a topic"),
          examples.map((text) => h("button", { type: "button", onclick: () => {
            name.value = text;
            name.dispatchEvent(new Event("input"));
            name.focus();
          } }, text)));
    show(h("div", { class: "home-inner" },
      h("h2", { id: "home-title" }, "What would you like to research?"),
      form, sources, continued));
  }

  let studyListRequest = 0;
  async function drawStudies() {
    const request = ++studyListRequest;
    const data = await workspaceOverview();
    if (view.tab !== "studies" || view.locked || request !== studyListRequest) return;
    const cards = data.studies.map((study) => {
      if (study.damaged) {
        return h("div", { class: "card study" },
          h("div", { class: "open" }, h("div", { class: "name" }, study.name), h("p", { class: "error" }, study.damaged)),
          removeParts(study));
      }
      return h("div", { class: "card study" },
        h("button", { class: "open", onclick: () => go("study", study.path) },
          h("div", { class: "name" }, study.name),
          h("p", null, study.stage_name ? "Step " + study.step + " of " + study.total + ": " + study.stage_name : "All " + study.total + " steps are done."),
          h("p", { class: "quiet" }, study.plain),
          h("p", { class: "quiet small" }, "Folder: " + study.folder + (study.changed ? " · Last change: " + study.changed : "")),
          study.waiting ? h("span", { class: "badge" }, "Waiting for you: " + study.waiting) : null),
        h("div", { class: "row study-actions" },
          study.has_history ? h("button", { class: "clear-study", onclick: () => historyAction(study, "clear") }, "Clear chat") : null,
          h("button", { class: "trash-study", onclick: () => historyAction(study, "trash") }, "Delete study")),
        removeParts(study));
    });
    show(
      h("div", { class: "saved-studies-heading" }, h("h2", null, "My studies"),
        h("div", { class: "row" },
          h("button", { id: "study-trash", onclick: () => trashDialog(data.trash) }, "Trash (" + data.trash.length + ")"),
          h("button", { id: "go-to-new-study", type: "button", onclick: () => go("home") }, "Start a new study"))),
      view.removalNotice ? h("p", { class: "done", role: "status" }, view.removalNotice) : null,
      cards.length ? cards : h("p", { class: "quiet" }, "You have no saved studies yet.")
    );
    view.note = "";
  }

  function trashDialog(items) {
    studyDialog("Trash",
      h("p", { class: "quiet" }, "Studies stay on disk until you decide. Restore a study to continue working."),
      items.length ? items.map((study) => h("article", { class: "memory-card" },
        h("b", null, study.name), h("p", { class: "quiet" }, study.path),
        h("p", { class: "quiet" }, new Date(study.at).toLocaleString()),
        h("div", { class: "row" },
          h("button", { class: "restore-study", onclick: () => historyAction(study, "restore") }, "Restore"),
          h("button", { onclick: () => historyAction(study, "forget") }, "Forget and keep files"),
          study.managed && study.can_purge ? h("button", { class: "purge-study", onclick: () => historyAction(study, "purge") }, "Delete permanently") : null),
        study.managed && !study.can_purge ? h("p", { class: "quiet" }, "This system cannot safely delete the entire folder through ARF. Forget keeps it on disk.") : null,
        !study.managed ? h("p", { class: "quiet" }, "External folder. ARF can clear its local chat and leave the research files in place.") : null))
        : h("p", null, "Trash is empty."));
  }

  async function historyAction(study, action) {
    const titles = { trash: "Move to Trash", restore: "Restore study", forget: "Forget and keep files",
      clear: "Clear chat history", purge: "Delete permanently" };
    const title = titles[action];
    const pending = studyDialog(title, h("p", { role: "status" }, "Checking the study and its history…"));
    try {
      const preview = await api("/api/history-action", { path: study.path, action });
      if (!pending.isConnected) return;
      const warning = h("p", { class: "error", role: "alert" });
      const typed = h("input", { id: "deletion-name", autocomplete: "off", spellcheck: "false" });
      const cancel = h("button", { onclick: closeDialog }, "Cancel");
      const confirm = h("button", { id: "confirm-history-action", class: "go", onclick: async () => {
        confirm.disabled = true;
        typed.disabled = true;
        cancel.disabled = true;
        warning.textContent = "Applying your choice…";
        try {
          const done = await api("/api/history-action", { nonce: preview.nonce, typed: typed.value });
          if (action !== "restore") {
            drafts.delete(preview.path);
            forgetSelection(preview.path);
            if (view.study === preview.path) view.say = "";
          }
          if (confirm.isConnected) closeDialog();
          go("studies");
          view.removalNotice = done.done;
        } catch (err) {
          cancel.disabled = false;
          warning.textContent = err.message + " Close this window and review again.";
        }
      } }, title);
      confirm.disabled = preview.typed;
      typed.oninput = () => { confirm.disabled = typed.value !== preview.name; };
      const count = (n, label) => n.toLocaleString() + " " + label + (n === 1 ? "" : "s");
      const impact = {
        restore: "This study, its chat and files will be available again.",
        trash: "Hide the study and chat from your workspace. Restore them from Trash or choose permanent deletion there. The folder stays on disk.",
        forget: "Remove this listing and clear the local chat, assistant session history and detailed traces. Keep all study files, tasks, memory and the research record. Opening the folder in ARF can list it again.",
        clear: "Permanently clear saved chat, local assistant session history and detailed traces. Detailed tracing turns off and the next conversation starts fresh. Study files, recorded decisions, questions, instructions, task descriptions, evidence and memory remain.",
        purge: "Permanently delete the entire folder, including your files, research record, memory, local chat and detailed traces. This cannot be undone."
      };
      studyDialog(title, h("p", null, h("b", null, preview.name)), h("p", { class: "quiet" }, preview.path),
        h("p", null, impact[action]),
        h("p", { class: "quiet" }, [count(preview.messages,"message"), count(preview.turns,"detailed turn"), count(preview.events,"research event"),count(preview.requirements||0,"task")].join(" · ")),
        action === "purge" ? h("p", null, count(preview.files, "file") + " · " + count(preview.bytes, "byte") + ". Check your backup first.") : null,
        ["clear","forget","purge"].includes(action) ? h("p", { class: "quiet" }, "Provider records, shared diagnostic logs, backups, external files and copies in other studies are unaffected.") : null,
        preview.typed ? h("label", null, "Type the exact study name to confirm", typed) : null,
        warning, h("div", { class: "row" }, cancel, confirm));
      cancel.focus();
    } catch (err) {
      if (pending.isConnected) studyDialog(title, h("p", { role: "alert" }, err.message), h("button", { onclick: closeDialog }, "Close"));
    }
  }


  // The Remove button of one card and, after it was pressed, the box that says what will happen.
  function removeParts(study) {
    const asked = view.removing && view.removing.path === study.path ? view.removing : null;
    return [
      h("button", { class: "remove", title: "Preview removal from this list", "aria-label": "Remove the study " + study.name, onclick: () => askRemove(study.path) }, study.empty ? "Remove…" : "Hide from list…"),
      asked ? h("div", { class: "askbox", id: "remove-box" },
        h("pre", null, asked.show),
        asked.nonce ? h("div", { class: "row" },
          h("button", { class: "go", id: "remove-yes", onclick: sayRemove }, asked.deletes ? "Yes, remove it" : "Yes, take it off the list"),
          h("button", { id: "remove-no", onclick: () => { view.removing = null; render(); } }, "No, keep it")) : null,
        asked.error ? h("p", { class: "error" }, asked.error) : null) : null];
  }

  // Removing a study: the page first shows what will happen, then the person says yes.
  async function askRemove(path) {
    view.removalNotice = "";
    try {
      const seen = await api("/api/remove-study", { path: path });
      view.removing = { path: path, nonce: seen.nonce, show: seen.show, deletes: seen.deletes, error: "" };
    } catch (error) {
      view.removing = { path: path, nonce: "", show: "This study cannot be removed now.", deletes: false, error: error.message };
    }
    render();
  }

  async function sayRemove() {
    const asked = view.removing;
    try {
      const done = await api("/api/remove-study", { nonce: asked.nonce });
      drafts.delete(asked.path);
      forgetSelection(asked.path);
      view.removing = null;
      view.removalNotice = done.done;
    } catch (error) {
      asked.error = error.message;
    }
    render();
  }

  // ---- one study ----------------------------------------------------------------------------------

  function choiceButton(study, choice, strong) {
    return h("button", { class: "plain" + (strong ? " go" : ""), onclick: () => decide(study, choice) }, choice.label);
  }

  async function studyDecisions(path) {
    const title = h("h2", { id: "dialog-title" }, "Decisions");
    const list = h("div", null, h("p", { class: "quiet", role: "status" }, "Checking for decisions…"));
    const close = h("button", { onclick: closeDialog }, "Close");
    const panel = h("div", { class: "box" }, title, list,
      h("div", { class: "row" }, close));
    openDialog(panel);
    try {
      const study = await api("/api/study?path=" + encodeURIComponent(path));
      if (!dialogEl.contains(panel)) return;
      const waiting = study.choices.filter((choice) => choice.waiting);
      if (!waiting.length) {
        list.replaceChildren(h("p", { class: "quiet" }, "No decisions are waiting for you."));
        return;
      }
      list.replaceChildren(...waiting.map((choice) => {
        const change = study.changes.find((item) => item.id === choice.preset.change);
        const label = choice.action === "decide" ? "Decide on change " + choice.preset.change : choice.label;
        return h("section", { class: "item pending-decision" },
          h("button", { onclick: () => decide(study, { ...choice, label }, () => studyDecisions(path)) }, label),
          change || choice.why ? h("p", { class: "quiet" }, change ? change.text : choice.why) : null);
      }));
      if (document.activeElement === close) list.querySelector("button")?.focus();
    } catch (error) {
      if (dialogEl.contains(panel)) list.replaceChildren(h("p", { class: "error", role: "alert" }, error.message));
    }
  }

  // One folded part of the side panel. It stays as the person left it while the page looks again.
  function part(key, title, count, body) {
    const open = Boolean(view.panel[key]);
    return h("section", { class: "part" + (open ? " on" : ""), id: key === "plan" ? "plan" : null },
      h("button", { class: "parthead", id: "panel-" + key, "aria-expanded": String(open), onclick: () => { view.panel[key] = !open; render(); } },
        h("span", null, title), count ? h("span", { class: "count" }, String(count)) : null, h("span", { class: "chev" }, open ? "–" : "+")),
      open ? h("div", { class: "partbody" }, body()) : null);
  }

  function download(study, source, label, name) {
    const query = new URLSearchParams({ path: study.path, source });
    if (name) query.set("name", name);
    return h("a", { href: "/api/download?" + query.toString(), download: "" }, label);
  }

  function reviewSettings(study) {
    const review = study.panel;
    if (!review?.can_select) return null;
    const select = (mode, label) => decide(study, {
      action: "panel-mode", label, preset: { mode, venue: "" },
      fields: mode === "standard" ? [] : [
        { kind: "text", name: "venue", ask: "Target venue, track and year", value: review.venue },
      ],
    }, () => studySettings(study));
    return h("section", null,
      h("h3", null, "Manuscript review"),
      h("p", null, "Current route · " + review.mode + (review.venue ? " · " + review.venue : "")),
      h("p", { class: "quiet" }, "Standard uses one contribution review. Conference and journal use three reviewers, an author reply, follow-ups and an area chair or handling editor. All reviews are internal."),
      h("div", { class: "row" }, ["standard", "conference", "journal"].map((mode) => {
        if (mode === "standard" && mode === review.mode) return null;
        const label = mode === review.mode ? "Change " + mode + " venue" : "Use " + mode + " review";
        return h("button", { id: "review-" + mode, onclick: () => select(mode, label) }, label);
      })));
  }

  function manuscriptPanel(study) {
    const review = study.panel;
    if (!review || (review.mode === "standard" && !review.rounds.length)) return null;
    const replies = (group) => Object.entries(group).map(([role, reply]) => reply.sealed
      ? h("p", { class: "quiet" }, role + " · submitted, awaiting remaining reports")
      : traceDisclosure(role + " · " + reply.verdict, reply.note + "\n\nEvidence · " + reply.evidence));
    return part("reviews", "Manuscript review · " + review.mode, review.rounds.length, () => [
      review.venue ? h("strong", null, review.venue + " · " + review.chair) : null,
      h("p", null, review.next || "Standard review is active. Earlier rounds are shown for reference."),
      [...review.rounds].reverse().map((r) => h("section", { class: "item" },
        h("h3", null, r.id + (r.id === review.current ? " · Current" : " · Historical") + " · " + r.packet.venue),
        traceDisclosure("Reviewed files and fingerprints", { digest: r.digest, ...r.packet, attachments: r.attachments }),
        replies(r.reviews),
        r.response ? traceDisclosure("Author response", r.response) : null,
        Object.keys(r.rechecks).length ? h("h4", null, "Follow-up reviews") : null,
        replies(r.rechecks),
        r.decision.by ? traceDisclosure(r.chair + " · " + r.decision.verdict,
          r.decision.note + "\n\nGrounds · " + r.decision.evidence) : null)),
    ]);
  }

  function studySettings(study) {
    const budget = study.choices.find((choice) => choice.action === "budget");
    const status = study.budget_issue ? "Choose a valid unit for the study budget." : study.budget
      ? study.budget.limit.toLocaleString() + " " + study.budget.unit + " total" : "No budget set.";
    openDialog(h("div", { class: "box" },
      h("h2", { id: "dialog-title" }, "Study settings"),
      study.assistant_state.error ? h("p", { class: "error" }, study.assistant_state.error) :
        h("button", { onclick: () => assistantDialog(study) }, "Study assistant · " + labelChoice(study.assistant_state.selected)),
      reviewSettings(study),
      h("h3", null, "Run budget"),
      h("p", { class: study.budget_issue ? "error" : "quiet" }, status),
      budget ? h("p", null, "This limit covers all runs in this study.") : null,
      h("div", { class: "row" },
        budget ? h("button", { class: "go", id: "study-budget", onclick: () => decide(study, budget) }, budget.label) : null,
        h("button", { onclick: closeDialog }, "Close"))));
  }

  function traceDisclosure(label, value) {
    const shown = typeof value === "string" ? value : JSON.stringify(value, null, 2);
    return h("details", { class: "trace-disclosure" }, h("summary", null, label),
      shown ? h("pre", null, shown) : null);
  }

  function traceEntry(entry, teams) {
    if (entry.type === "prompt") return traceDisclosure("Prompt sent to the assistant", entry.text);
    if (entry.type === "result") {
      const { at, type, result, ...details } = entry;
      return traceDisclosure(entry.is_error ? "Turn error and details" : "Turn details",
        entry.is_error ? { message: result, ...details } : details);
    }
    if (entry.type === "notice") return h("p", { class: "quiet" }, entry.text);
    if (entry.type === "exit") return entry.code ? h("p", { class: "error" }, "The turn ended with error " + entry.code + ".") : null;
    if (!entry.content) return null;
    const label = entry.type === "assistant"
      ? (teams.get(entry.parent) || (entry.parent ? "Team member" : "Research lead"))
      : "Tool response";
    return h("section", { class: "trace-entry" + (entry.parent ? " team-entry" : "") },
      h("strong", null, label),
      entry.content.map((block) => {
        if (block.type === "text") return h("div", { class: "said" }, rich(block.text || ""));
        if (block.type === "tool_use") {
          const role = block.input?.subagent_type;
          return traceDisclosure(role && teams.has(block.id) ? "Work order for " + role : "Tool call: " + block.name,
            block.input?.command || block.input);
        }
        return traceDisclosure(block.is_error ? "Tool result with an error" : "Tool result", block.content);
      }));
  }

  function detailedTurn(study, turn) {
    const date = new Date(turn.at * 1000).toLocaleString();
    const url = "/api/conversations/turn?" + new URLSearchParams({ path: study.path, turn: turn.id });
    const body = h("div", { class: "trace-body" });
    const section = h("details", { class: "trace-turn" },
      h("summary", null, date, " · ", turn.exported ? "Saved to MLflow" : "Saved on this computer"), body);
    section.addEventListener("toggle", async () => {
      if (!section.open || body.childNodes.length) return;
      body.append(h("p", { class: "quiet", role: "status" }, "Loading this conversation…"));
      try {
        const entries = await api(url);
        const teams = new Map();
        for (const entry of entries) {
          for (const block of entry.content || []) {
            if (["Agent", "Task"].includes(block.name) && block.id && block.input?.subagent_type) {
              teams.set(block.id, block.input.subagent_type);
            }
          }
        }
        body.replaceChildren(
          h("a", { href: url, download: "conversation-" + turn.id + ".json" }, "Download detailed conversation"),
          ...entries.map((entry) => traceEntry(entry, teams)).filter(Boolean));
      } catch (error) {
        body.replaceChildren(h("p", { class: "error", role: "alert" }, error.message));
      }
    });
    return section;
  }

  async function allConversations(study) {
    const url = "/api/conversations?" + new URLSearchParams({ path: study.path });
    const search = h("input", { type: "search", id: "conversation-search", placeholder: "Search messages" });
    const history = h("div", { class: "archive-history" });
    const detailed = h("div", { class: "archive-detail-body" });
    const status = h("p", { class: "quiet", role: "status" }, "Loading conversations…");
    const panel = h("div", { class: "archive-box archive-page" },
      h("div", { class: "archive-head" }, h("h2", { id: "history-title" }, "Conversation history"),
        h("div", { class: "study-buttons" },
          h("button", { onclick: () => load() }, "Refresh"),
          h("button", { id: "clear-history", onclick: () => historyAction(study, "clear") }, "Clear chat history"),
          h("button", { onclick: () => historyAction(study, "trash") }, "Delete study"),
          h("button", { onclick: () => go("study", study.path) }, "Back to study"))),
      status, h("details", { class: "archive-detail" },
        h("summary", null, "Detailed team activity"), detailed),
      h("label", { for: "conversation-search" }, "Search saved messages"), search, history);
    show(panel);
    let messages = [];
    const showHistory = () => {
      const term = search.value.trim().toLowerCase();
      const matches = messages.filter((entry) => (speaker(entry) + " " + entry.text).toLowerCase().includes(term));
      history.replaceChildren(...(matches.length ? talkNodes({ entries: matches }) : [
        h("p", { class: "quiet" }, term ? "No messages match your search." : "This study has no saved messages yet."),
      ]));
    };
    search.addEventListener("input", showHistory);
    const update = (data) => {
      if (!panel.isConnected) return;
      messages = data.history;
      showHistory();
      status.textContent = "Saved conversations for " + study.name + ".";
      const setup = data.setup;
      const description = setup === "installing" ? "Setting up MLflow on this computer. You can keep using your study."
        : data.enabled && setup === "ready" ? (data.export_problem ? "Detailed turns are saved here. Some are waiting for MLflow." :
          "MLflow saves detailed turns on this computer after the team replies.")
          : data.enabled ? "Detailed turns are saved here. MLflow setup did not finish."
            : "Save detailed messages and tool activity from future turns on this computer. The first use downloads MLflow.";
      const change = async (enabled, button) => {
        button.disabled = true;
        try {
          update(await api("/api/conversations", { path: study.path, enabled }));
        } catch (error) {
          status.textContent = error.message;
        } finally {
          button.disabled = false;
        }
      };
      detailed.replaceChildren(
        h("p", { class: "quiet" }, description),
        h("div", { class: "row" },
          !data.enabled && setup !== "installing" ? h("button", { class: "go", onclick: (event) => change(true, event.currentTarget) }, "Enable detailed tracing") : null,
          data.enabled && (setup === "failed" || data.export_problem) ? h("button", { onclick: (event) => change(true, event.currentTarget) }, "Try MLflow again") : null,
          data.enabled ? h("button", { onclick: (event) => change(false, event.currentTarget) }, "Turn off detailed tracing") : null),
        ...data.turns.map((turn) => detailedTurn(study, turn)));
      if (setup === "installing") setTimeout(load, 1800);
    };
    const load = async () => {
      if (!panel.isConnected) return;
      try {
        update(await api(url));
      } catch (error) {
        status.textContent = error.message;
      }
    };
    await load();
  }

  function proofLink(study, kind, name) {
    const query = new URLSearchParams({ path: study.path, kind });
    return h("a", { href: "/api/print?" + query, target: "_blank", rel: "noopener", "aria-label": "Open PDF preview for " + (name || "the project record") }, "Open PDF preview");
  }

  const REFERENCE_LABELS = {
    "parsed-fields-match": "Checked bibliography fields match",
    "identifier-resolved": "DOI found · check the bibliography details",
    "details-differ": "Bibliography details differ",
    "ambiguous": "Several records need a closer look",
    "record-unresolved": "Record unresolved",
    "lookup-unavailable": "Lookup unavailable",
    "needs-identification": "Review the reference details",
    "excluded-before-lookup": "Excluded by the study’s publisher policy",
    "unchecked": "Bibliography lookup pending",
    "excluded-publisher": "Excluded by the study’s publisher policy",
    "retraction-alert": "Possible retraction · check the official record",
    "publication-update": "Publication update flagged",
    "check-preprint-or-version": "Check the preprint or publication version",
    "needs-official-check": "Check publication type and venue eligibility",
    "abstract-available-for-review": "Abstract available for source review",
    "needs-source-review": "Check the claim against the source",
    "no-linked-citation": "No text linked for claim review",
    "duplicate-key": "Duplicate reference key",
    "no-citation-marker": "No matching citation marker found",
    "manual-mapping": "Find the citation in the manuscript",
  };

  function checkedSource(value, label) {
    try {
      const url = new URL(value);
      if (url.protocol === "https:" && !url.username && !url.password) {
        return h("a", { href: url.href, target: "_blank", rel: "noopener noreferrer" }, label);
      }
    } catch (error) {
      return null;
    }
    return null;
  }

  function referenceRows(report) {
    const label = (value) => REFERENCE_LABELS[value] || "Needs manual review";
    const lines = (values) => values.join(", ");
    const value = (text) => Array.isArray(text) ? text.join(", ") : text;
    return h("div", { class: "reference-rows" },
      (report.unlisted_markers || []).map((one) => h("p", { class: "error" },
        "Check citation ", one.key, " on manuscript lines ", lines(one.lines), ". The bibliography has no matching entry.")),
      (report.notes || []).map((note) => h("p", { class: "quiet" }, note)),
      report.rows.map((row) => h("details", { class: "trace-turn" },
        h("summary", null, row.key ? row.key + " · " : "", label(row.bibliography)),
        h("div", { class: "trace-body" },
          h("p", null, row.draft),
          h("p", { class: "quiet" }, (report.inputs.bibliography ? "Bibliography" : "Reference list"), " line ", row.line,
            row.citation_lines.length ? " · Manuscript lines " + lines(row.citation_lines) : ""),
          row.citation_links !== "linked" ? h("p", null, label(row.citation_links)) : null,
          h("p", null, label(row.eligibility), " · ", label(row.claim_support)),
          row.citation_lines.length && report.manuscript_excerpts ? h("details", null,
            h("summary", null, "Show the cited manuscript lines"),
            row.citation_lines.map((number) => h("p", null, "Line ", number, " · ", report.manuscript_excerpts[number]))) : null,
          (row.differences || []).map((one) => h("div", { class: "item" },
            h("strong", null, one.field),
            h("div", null, "Draft · ", value(one.draft)),
            h("div", null, "Record · ", value(one.record)))),
          row.record ? h("p", null, row.record.title, " · ", value(row.record.authors), " · ", value(row.record.years)) : null,
          row.checked_fields?.length ? h("p", { class: "quiet" }, "Compared fields · ", value(row.checked_fields)) : null,
          row.record?.abstract ? h("details", null, h("summary", null, "Read the available abstract excerpt"),
            h("p", null, row.record.abstract)) : null,
          checkedSource(row.link, row.record ? "Open source record" : "Check the supplied identifier"),
          (row.candidates || []).map((one) => h("p", null, checkedSource(one.url, one.title), " · ", value(one.years))),
          row.routes?.length ? h("p", { class: "quiet" }, "Lookups · ", value(row.routes)) : null))));
  }

  async function checkReferences(study) {
    const address = "/api/references?" + new URLSearchParams({ path: study.path });
    const status = h("p", { class: "quiet", role: "status" }, "Opening reference check…");
    const results = h("div", null);
    const problem = h("p", { class: "error", role: "alert" });
    const start = h("button", { class: "go", onclick: () => change("/api/references/check", { local_only: false }) }, "Start check");
    const local = h("button", { onclick: () => change("/api/references/check", { local_only: true }) }, "Check citation links only");
    const fasttrack = h("button", { onclick: () => change("/api/references/fasttrack", { enabled: !enabled }) }, "Enable FastTrack");
    const close = h("button", { onclick: closeDialog }, "Close");
    const panel = h("div", { class: "box archive-box" },
      h("h2", { id: "dialog-title" }, "Check references"),
      h("p", null, "Check whether the paper’s references match published records. The Evidence Verifier checks what each source supports."),
      h("div", { class: "row" }, start, local, close),
      h("details", { class: "item" }, h("summary", null, "Online lookup options"),
        h("p", null, "Start check sends public reference details to scholarly indexes. FastTrack is optional and can retain submitted reference text for about seven days."),
        fasttrack, " ", checkedSource("https://publish.researchfasttrack.com/privacy/", "FastTrack privacy information")),
      status, problem, results);
    let enabled = false;
    let loading = false;

    const controls = (disabled) => {
      start.disabled = local.disabled = fasttrack.disabled = disabled;
    };
    const update = (data) => {
      if (!dialogEl.contains(panel)) return;
      enabled = data.fasttrack;
      fasttrack.textContent = enabled ? "Turn off FastTrack" : "Enable FastTrack for this study";
      controls(data.running);
      const report = data.report;
      problem.textContent = data.error;
      if (!report) {
        status.textContent = "Choose Start check to make a report.";
        results.replaceChildren();
        return;
      }
      const total = report.rows.length;
      const checked = report.rows.filter((one) => one.bibliography !== "unchecked").length;
      const findings = report.rows.filter((one) => one.bibliography !== "parsed-fields-match" ||
        one.eligibility !== "needs-official-check" || one.citation_links !== "linked").length;
      if (data.running) status.textContent = "Checking references · " + checked + " of " + total + " entries. You can close this panel.";
      else if (!data.current) status.textContent = "This report is for a different draft version. Start a fresh check for this manuscript.";
      else if (report.state !== "finished") status.textContent = "Saved progress · " + checked + " of " + total + " entries.";
      else if (report.lookup_mode === "local-only") status.textContent = "Citation-link check finished · " + total + " entries. Online lookup is pending.";
      else status.textContent = "Reference lookup finished · " + checked + " of " + total + " entries checked or flagged · " + findings + " entries to review.";
      results.replaceChildren(h("div", null,
        h("div", { class: "row" },
          download(study, "extra", "Download reference check", report.path.replace(/^outputs\//, ""))),
        report.unavailable_routes?.length ? h("p", { class: "quiet" }, "Unavailable during this check · ", report.unavailable_routes.join(", ")) : null,
        data.running ? null : referenceRows(report)));
      if (data.running) setTimeout(load, 1600);
    };

    async function change(url, fields) {
      if (loading) return;
      loading = true;
      controls(true);
      try {
        update(await api(url, { path: study.path, ...fields }));
      } catch (error) {
        problem.textContent = error.message;
        controls(false);
      } finally {
        loading = false;
      }
    }

    async function load() {
      if (!dialogEl.contains(panel)) return;
      try {
        update(await api(address));
      } catch (error) {
        status.textContent = "";
        problem.textContent = error.message;
        controls(false);
      }
    }

    controls(true);
    openDialog(panel);
    await load();
  }

  function publicationOutputs(study) {
    const files = study.files.filter((file) => file.downloadable && ["manuscript", "report", "blueprint"].includes(file.kind));
    const pdfs = study.extra_outputs.filter((name) => /\.pdf$/i.test(name));
    const canCheck = files.some((file) => file.kind === "manuscript" && /\.m(?:d|arkdown)$/i.test(file.path));
    if (!files.length && !pdfs.length) return null;
    return h("section", { class: "publication-outputs", "aria-label": "Reports and downloads" },
      h("h3", null, "Reports and downloads"),
      canCheck ? h("button", { onclick: () => checkReferences(study) }, "Check references") : null,
      files.map((file) => h("p", null, download(study, "artifact", "Download " + file.path, file.kind),
        /\.m(?:d|arkdown)$/i.test(file.path) ? [" · ", proofLink(study, file.kind, file.path)] : null)),
      pdfs.map((name) => h("p", null, download(study, "extra", "Download " + name, name))));
  }

  function teamWork(study) {
    const tasks = study.team_tasks || [];
    if (!tasks.length && !study.team_task_issue) return null;
    const labels = { ready: "Ready", running: "Started", blocked: "Blocked", produced: "Files saved" };
    const row = (task) => {
      const owner = task.owner.charAt(0).toUpperCase() + task.owner.slice(1).replaceAll("-", " ");
      const links = task.current ? task.files.flatMap((path) => {
        const file = study.files.find((item) => item.downloadable && item.path.replaceAll("\\", "/") === path);
        if (file) return [download(study, "artifact", "Download " + path, file.kind)];
        const name = path.startsWith("outputs/") && path.slice("outputs/".length);
        return name && study.extra_outputs.includes(name) ? [download(study, "extra", "Download " + name, name)] : [];
      }) : [];
      return h("div", { class: "item" },
        h("div", { class: "tag" }, owner, " · ", task.id, " · ", task.current ? labels[task.status] : "Needs a fresh check"),
        h("div", null, task.objective),
        task.issue || task.note ? h("div", { class: "quiet" }, task.issue || task.note) : null,
        links.map((link) => h("div", null, link)));
    };
    return h("section", { class: "publication-outputs", id: "team-work", "aria-label": "Team work" },
      h("h3", null, "Team work"),
      study.team_task_issue ? h("p", { class: "error" }, study.team_task_issue) : null,
      tasks.slice(0, 2).map(row),
      tasks.length > 2 ? part("more-team-work", "More team work", tasks.length - 2, () => tasks.slice(2).map(row)) : null);
  }

  // Continuity controls distinguish the target of the next turn from observed host reports.
  function labelChoice(choice) {
    if (!choice) return "No report yet";
    if (!choice.host) return "Choose an assistant";
    return ASSISTANT[choice.host] + " · " + (choice.model || "host default")
      + (isLocal(choice.host) ? " · 127.0.0.1:" + choice.port + (choice.mode === "chat" ? " · Chat only" : " · Research tools") : "");
  }

  function continuityRow(study) {
    const a = study.assistant_state;
    if (a.error) return h("p", { class: "error" }, a.error);
    const working = a.status === "running";
    const hold = { limit: "Usage limit reached", interrupted: "Session interrupted", stopped: "Session stopped", failed: "Turn failed" }[a.status];
    return h("div", { class: "continuity-row" },
      h("button", { id: "study-assistant", title: "Choose an assistant for this study", onclick: () => assistantDialog(study) },
        (working ? "Running · " : "Next · ") + labelChoice(working ? a.attempt : a.selected), h("span", { "aria-hidden": "true" }, "⌄")),
      h("button", { id: "study-routing", title: "Configure model assignment for this study", onclick: () => routingDialog(study) },
        a.routing_mode === "unavailable" ? "Review models" : a.routing_mode === "hybrid" ? "Hybrid" : "Single model"),
      h("button", { id: "study-memory", onclick: () => memoryDialog(study) }, "Memory"),
      h("button", { id: "study-tasks", onclick: () => taskDialog(study), title: "View requirements and team checklists" },
        "Tasks" + (study.checklist?.error ? " · Check" : study.checklist?.total ? " · " + study.checklist.open + " open" : "")),
      hold ? h("span", { role: "status" }, hold + ". Review the handoff to resume or switch.") : null,
      a.different && !working ? h("span", null, "The default changed. Confirm your choice before sending.") : null);
  }

  function studyDialog(title, ...parts) {
    const panel = h("div", { class: "box continuity-box" },
      h("div", { class: "continuity-heading" }, h("h2", { id: "dialog-title" }, title),
        h("button", { class: "icon-button", "aria-label": "Close", onclick: closeDialog }, workspaceIcon("close"))),
      ...parts);
    openDialog(panel);
    dialogEl.scrollTop = 0;
    return panel;
  }


  function routingDialog(study) {
    // Opening the dialog reads saved settings only. Discovery, probes and changes are separate actions.
    const path = study ? study.path : "";
    const body = h("div", { id: "routing-panel" });
    const notice = h("p", { role: "status", class: "small quiet", tabindex: "-1" });
    const warning = h("p", { role: "alert", class: "error", tabindex: "-1" });
    const panel = studyDialog(study ? "Study models" : "New study defaults", notice, warning, body);
    panel.classList.add("routing-box");
    let locked = false;
    let dirty = false;
    let widget = null;
    let switchToHybrid = false;
    const display = ({ host, model }) => (ASSISTANT[host] || host) + " · " + model;
    const hint = text => h("p", { class: "small quiet" }, text);
    const call = (action, data = {}) => api("/api/routing", { path, action, ...data });
    body.addEventListener("input", () => { notice.textContent = ""; });

    // Never replace controls in a newer dialog or silently discard a hand-edited plan.
    async function request(action, data, message, external = false) {
      if (locked || !panel.isConnected) throw new Error("Wait for the previous request to finish.");
      locked = true;
      body.inert = true;
      body.setAttribute("aria-busy", "true");
      warning.textContent = "";
      notice.textContent = message;
      try {
        const form = await call(action, data);
        // The composer and Next share this state. Keep a draft valid immediately after a confirmed handoff.
        if (study && (action === "save" || action === "reconcile") && Number.isSafeInteger(form.selection_revision)) {
          study.assistant_state.revision = form.selection_revision;
          if (action === "save" && form.value.mode === "hybrid") {
            study.assistant_state.pinned = true;
            study.assistant_state.different = false;
          }
        }
        return form;
      } catch (err) {
        if (external) throw err;
        if (panel.isConnected) {
          warning.textContent = err.message;
          warning.focus();
        }
      } finally {
        notice.textContent = "";
        body.inert = false;
        body.removeAttribute("aria-busy");
        locked = false;
      }
    }

    async function update(action, data, message) {
      const progress = { approve: "Testing research tools…", view: "Loading model assignments…" };
      const result = await request(action, data, progress[action] || "Updating settings…");
      if (result && panel.isConnected) draw(result, message);
    }

    function authorize(id, text, label, submit) {
      const check = h("input", { type: "checkbox" });
      const proceed = h("button", { id, disabled: "", onclick: async () => {
        if (!check.checked || locked) return;
        proceed.disabled = true;
        check.checked = false;
        await submit();
      } }, label);
      check.addEventListener("change", () => { proceed.disabled = !check.checked; });
      return h("div", { class: "routing-confirm" }, h("label", { class: "memory-choice" }, check, text), proceed);
    }

    function inventory(form) {
      const choices = form.choices || [];
      const access = h("details", { class: "routing-group", id: "routing-access" },
        h("summary", null, "Approved models · " + choices.length),
        hint("Approvals are shared across studies. Hybrid requires every model, including your primary, to pass a tool test. Discover models and approve each one before assigning roles. Study access requires separate authorization when you save Hybrid."));
      access.open = Boolean((form.value.mode === "hybrid" || switchToHybrid) && (form.primary?.disabled || choices.length < 2));
      const provider = h("select", { id: "routing-host" }, h("option", { value: "" }, "Choose a provider"),
        Object.entries(ASSISTANT).map(([host, title]) => h("option", { value: host }, title)));
      const found = h("div", { id: "routing-results", "aria-live": "polite" });
      const discover = h("button", { id: "routing-discover", disabled: "", onclick: async () => {
        const host = provider.value;
        if (!host || locked) return;
        found.replaceChildren(hint("Finding models…"));
        const data = await request("discover", { host }, "Checking " + ASSISTANT[host] + "…");
        if (!found.isConnected) return;
        const models = (data?.models || []).filter(row => row.host === host && row.model && row.expected);
        found.replaceChildren();
        if (!data) return;
        if (!models.length) {
          found.append(hint("No eligible models found for " + ASSISTANT[host] + ". Check the provider connection and refresh."));
          return;
        }
        const select = h("select", { id: "routing-model" }, h("option", { value: "" }, "Choose a model"),
          models.map(item => h("option", { value: item.model }, item.model)));
        const consent = h("div");
        select.addEventListener("change", () => {
          consent.replaceChildren();
          const target = models.find(row => row.model === select.value);
          if (!target) return;
          consent.append(authorize("routing-approve",
            "I authorize a synthetic research-tool test on " + display(target) + ". It uses no study content and may count toward my provider usage.",
            "Test and approve", () => update("approve",
              { host, model: target.model, expected: target.expected, consent: true }, "Model approved for Hybrid.")));
        });
        found.append(h("label", { for: "routing-model" }, "Discovered models"), select, consent);
      } }, "Discover models");
      provider.addEventListener("change", () => {
        discover.disabled = !provider.value;
        found.replaceChildren();
      });
      access.append(h("label", { for: "routing-host" }, "Provider"), h("div", { class: "routing-picker" }, provider, discover), found);
      if (choices.length) {
        const remove = h("div");
        const selected = h("select", { id: "routing-approved" }, h("option", { value: "" }, "Choose an approval to manage"),
          choices.map((item, index) => h("option", { value: index }, display(item))));
        selected.addEventListener("change", () => {
          remove.replaceChildren();
          if (!selected.value) return;
          const target = choices[Number(selected.value)];
          remove.append(authorize("routing-revoke",
            "Revoke " + display(target) + " for all studies. Hybrid assignments that use this model may pause.",
            "Revoke approval", () => update("revoke", { host: target.host, model: target.model, expected: form.expected, confirmed: true },
              "Model approval revoked.")));
        });
        access.append(h("label", { for: "routing-approved" }, "Manage approvals"), selected, remove);
      }
      return access;
    }

    function usageGroup(title, counts) {
      const rows = Object.entries(counts || {});
      if (!rows.length) return null;
      return h("details", null, h("summary", null, title), rows.map(([name, row]) => {
        const counts = [row.attempts + " attempts", row.tool_calls + " tool calls",
          row.successful + " successful", row.failed + " failed", row.interrupted + " interrupted"];
        if (row.active) counts.push(row.active + " active");
        if (row.elapsed_ns) counts.push((row.elapsed_ns / 1e9).toFixed(1) + " s");
        return h("div", { class: "routing-entry" }, h("strong", null, name), hint(counts.join(" · ")),
          row.usage_reports ? hint("Reported tokens · " + row.input_tokens + " in · " + row.output_tokens +
            " out · " + row.usage_reports + " of " + row.attempts + " attempts reported usage") : null);
      }));
    }

    function activity(form) {
      const { usage, pending = [], history = [] } = form;
      const held = pending.filter(row => row.status !== "reconciled").length;
      const resume = pending.length - held;
      const needsReview = Boolean(form.busy || held || usage?.active > 0 || usage?.pending?.length);
      const label = !held && needsReview ? "Review active work" : held + " pending";
      const group = h("details", { class: "routing-group", id: "routing-activity" },
        h("summary", null, "Activity and handoffs · " + label + (resume ? " · " + resume + " ready to resume" : "")));
      group.open = needsReview;
      if (usage) {
        group.append(h("div", { class: "continuity-summary" },
          [["Attempts", usage.attempts], ["Tool calls", usage.tool_calls], ["Active", usage.active],
           ["Successful", usage.successful], ["Failed", usage.failed], ["Interrupted", usage.interrupted]]
            .map(([title, total]) => h("div", null, title, h("strong", null, total ?? "—")))),
          usageGroup("Usage by role", usage.by_role) || "", usageGroup("Usage by model", usage.by_model) || "");
      }
      if (pending.length) group.append(h("h3", null, "Worker handoffs"));
      for (const item of pending) {
        group.append(h("div", { class: "routing-entry" },
          h("strong", null, [item.role, item.status].join(" · ")), hint(display(item)),
          traceDisclosure("Work and evidence", item)));
      }
      if (needsReview) {
        if (usage?.pending?.length) group.append(traceDisclosure("Open attempts", usage.pending));
        group.append(hint("Check every pending operation and its result before clearing a hold. This does not complete tasks or retry work."),
          authorize("routing-reconcile", "I checked the results and confirmed that all affected workers have stopped.",
            "Reconcile holds", () => update("reconcile", { expected: form.expected, confirmed: true }, "Holds reconciled.")));
      }
      group.append(h("h3", null, "Assignment history"));
      if (!history.length) group.append(hint("No routing activity recorded."));
      for (const row of history) {
        group.append(h("div", { class: "routing-entry" },
          h("strong", null, [row.event, row.task, row.verdict, row.role, row.category].filter(Boolean).join(" · ")),
          hint([row.model && display(row), row.at && new Date(row.at * 1000).toLocaleString(), row.revision != null && "Revision " + row.revision].filter(Boolean).join(" · "))));
      }
      return group;
    }

    function draw(form, message = "", confirmed = false) {
      if (!panel.isConnected) return;
      widget?.destroy();
      dirty = false;
      body.replaceChildren();
      dialogEl.scrollTop = 0;
      try {
        if (!form.expected || form.scope !== (study ? "study" : "global")) throw new Error("Settings could not be verified. Reopen this page.");
        const recovery = study?.assistant_state.routing_mode === "unavailable" && !confirmed;
        if (study && view.study === path && !recovery) {
          const control = document.getElementById("study-routing");
          if (control) {
            control.textContent = form.value.mode === "hybrid" ? "Hybrid" : "Single model";
            study.assistant_state.routing_mode = form.value.mode;
          }
        }
        const slot = h("div", { id: "routing-editor" });
        const access = inventory(form);
        const admin = h("div", null, access);
        if (study) admin.append(activity(form));
        const changed = hint("Save your changes or choose Discard edits and refresh below before changing approvals or reconciling work.");
        changed.hidden = true;
        const refresh = h("button", { id: "routing-refresh", onclick: () => update("view", {}, "Settings refreshed.") }, "Refresh");
        slot.addEventListener("input", event => {
          if (dirty || !event.target.closest(".ar-edit") || event.target.closest(".ar-probe")) return;
          if (event.target.closest(".ar-mode")) {
            switchToHybrid = event.target.value === "hybrid";
            if (switchToHybrid && (form.primary?.disabled || form.choices.length < 2)) access.open = true;
            return;
          }
          dirty = true;
          refresh.textContent = "Discard edits and refresh";
          access.open = false;
          admin.querySelectorAll("button, input, select").forEach(control => { control.disabled = true; });
          changed.hidden = false;
        });
        if (recovery) body.append(h("p", { class: "error", role: "alert" },
          "The study and its saved assignment could not be matched. Review and save the models before continuing."));
        if (form.errors?.length) body.append(h("div", { role: "alert" }, form.errors.map(text => h("p", { class: "error" }, text))));
        body.append(changed, admin, slot, h("div", { class: "routing-bottom" },
          hint(form.value.mode === "hybrid" ? "Save Single model before changing your primary." :
            study ? "Change the primary from Next in the study." : "Change the primary under Research assistant and model."), refresh));
        widget = window.ARFRouting.mount(slot, { ...form,
          onBenchmark: ({ target, workload }) => request("benchmark",
            { target, workload, approved: true, expected: form.expected }, "Running a synthetic benchmark…", true),
          onSave: async (value, consent) => {
            const result = await request("save", { expected: form.expected, value, consent }, "Saving model assignment…", true);
            switchToHybrid = false;
            draw(result, "Model assignment saved.", true);
          }
        });
        if (switchToHybrid && form.value.mode === "single") slot.querySelector('input[value="hybrid"]').click();
        notice.textContent = message;
        if (message) notice.focus();
      } catch (err) {
        warning.textContent = err.message;
        warning.focus();
      }
    }

    update("view", {}, "");
  }

  function taskDialog(study) {
    const path = study.path;
    const body = h("div", { id: "task-panel" });
    const status = h("p", { class: "quiet small", role:"status" }, "Checking tasks and evidence…");
    const panel = studyDialog("Tasks", status, body);
    panel.classList.add("task-dialog");
    const request = (fields) => api("/api/tasks", { path, ...fields });
    let data, scope = "", term = "", state = "all", offset = 0;
    const option = (value, label) => h("option", { value }, label);
    const label = (role) => role.replaceAll("-", " ").replace(/^./, x => x.toUpperCase());
    const button = (title, onclick, attrs = {}) => h("button", { type: "button", onclick, ...attrs }, title);
    const finished = (row) => ["verified", "waived"].includes(row.status);
    const deadline = (row) => row.due === "decision" ? "Before next decision" : row.due === "final" ? "By final step" : "By step " + row.step;
    function problem(err) {
      if (!panel.isConnected) return;
      status.className = "error"; status.textContent = err.message;
      dialogEl.scrollTop = 0;
    }
    async function reload() {
      try {
        data = await request({action:"list"});
        if (panel.isConnected) draw();
      } catch (err) { problem(err); }
    }
    function form(action, row, parent = "") {
      const adding = action === "add";
      const headline = {add:parent ? "Add steps under " + parent : "Add requirements", waive:"Waive requirement", reopen:"Reopen task", assign:"Change owner"}[action];
      const owner = h("select", {id:"task-owner"}, data.owners.map(name => option(name, label(name))));
      owner.value = row?.owner || "research-lead";
      const due = h("select", {id:"task-due"}, option("final", parent ? "Same deadline as parent" : "By final step"),
        option("decision","Before next decision"), parent ? [] : study.steps.map(step => option(String(step.n), "By step " + step.n + " · " + step.name)));
      const text = h("textarea", {id:"task-text", rows:adding ? 4 : 2, maxlength:adding ? 20000 : 4000, placeholder:adding ? "One task per line" : "Record the reason for this change"});
      const depends = h("input", {id:"task-depends", placeholder:"For example, T2, W1"});
      const cancel = () => draw();
      const preview = button("Review change", async () => {
        preview.disabled = true;
        try {
          const plan = await request({action, id:row?.id, expected:data.stamp, parent, owner:owner.value,
            due:due.value, text:text.value, note:text.value, depends:depends.value.toUpperCase().split(/[\s,]+/).filter(Boolean)});
          if (!panel.isConnected || !preview.isConnected) return;
          const confirm = button("Confirm change", async () => {
            confirm.disabled = true;
            try {
              data = await request({nonce:plan.nonce});
              state = "all"; term = ""; scope = ""; offset = 0;
              view.mark = "";
              if (panel.isConnected) draw();
              if (view.study === path) render();
            } catch (err) { problem(err); }
          }, {class:"go",id:"confirm-task"});
          status.textContent = "Check the exact change before saving.";
          body.replaceChildren(h("pre", null, plan.show), h("div", {class:"row"}, confirm, button("Cancel", cancel)));
        } catch (err) { problem(err); preview.disabled = false; }
      }, {class:"go",id:"preview-task"});
      status.textContent = row ? row.id + " · " + row.title : "Saved with this study, including after chat is cleared.";
      body.replaceChildren(h("h3", null, headline), h("label", null, adding ? "Requirements" : "Reason", text));
      if (adding || action==="assign") body.append(h("label", null, "Owner", owner));
      if (adding) body.append(h("label", null, "Deadline", due));
      if (adding && !parent) body.append(h("label", null, "Prerequisite task IDs (optional)", depends));
      body.append(h("div", {class:"row"}, preview, button("Cancel", cancel), button("Refresh tasks",reload)));
      text.focus();
    }
    function card(row) {
      const events = [...(row.team_history || []), ...row.history];
      const evidence = row.proof || {};
      const pages = Object.entries(row.pages || {});
      const related = [...row.depends,...row.children];
      const actions = h("div",{class:"row"});
      if (!finished(row)) {
        if (!["verified","waived"].includes(row.recorded)) actions.append(button("Add step", () => form("add",row,row.id)));
        if (row.status !== "submitted" && row.id.startsWith("T")) actions.append(button("Reassign", () => form("assign",row)));
        actions.append(button("Waive", () => form("waive",row)));
      } else actions.append(button("Reopen", () => form("reopen",row)));
      const last = events.at(-1);
      return h("details", {class:"task-card", "data-task":row.id},
        h("summary", null, h("span", {class:"task-key"}, row.id), h("span", null, row.title),
          h("span",{class:"task-label"},label(row.status))),
        h("p",{class:"quiet small"},label(row.owner) + " · " + deadline(row) + (row.parent ? " · Parent " + row.parent : "")),
        row.issue ? h("p",{class:"error"},row.issue) : null,
        last?.note ? h("p",null,last.note) : null,
        related.length ? h("p",null,"Requires " + related.join(", ")) : null,
        row.source ? h("p",null,row.source) : null,
        row.checks?.map((check,i) => h("p",null,"Check " + (i + 1) + " · " + check)),
        pages.map(([name,seen]) => h("p",{class:"small"},label(name) + " · Pages retrieved " + seen.join(", "))),
        evidence.location ? h("p",null,"Evidence · " + evidence.location) : null,
        evidence.note && evidence.note !== last?.note ? h("p",null,evidence.note) : null,
        Object.entries(evidence.files || {}).map(([name,sha]) => h("p",{class:"small"},name," · SHA-256 ",sha)),
        row.status==="submitted" ? h("p",null,"Awaiting independent review by " + (row.owner==="evidence-verifier" ? "Adjudicator" : "Evidence verifier")) : null,
        h("details",null,h("summary",null,"History (" + events.length + ")"),
          events.slice().reverse().map(event => h("p",{class:"small"},event.at + " · " + label(event.by) + " · " + event.action + (event.note ? " · " + event.note : "")))),
        actions);
    }
    function draw() {
      const s = data.summary;
      status.className = "quiet small";
      status.textContent = "Study · " + s.verified + "/" + s.total + " verified · " + s.open + " open · " + s.waived + " waived" +
        (s.urgent ? " · " + s.urgent + " before decision" : "") +
        (s.attention?.length ? " · Check " + s.attention.map(item => item.replaceAll("-", " ")).join(", ") : "") +
        (s.more_attention ? " and " + s.more_attention + " more" : "") +
        (s.files ? " · File reviews " + s.files_verified + "/" + s.files + " verified" : "");
      const roles = [...new Set(data.items.map(row => row.owner))];
      const who = h("select", {id:"task-scope", "aria-label":"Team scope"}, option("","All teams"),roles.map(r => option(r,label(r))));
      who.value = scope;
      const filter = h("select",{id:"task-filter","aria-label":"Task status"},option("all","All tasks"),option("open","Outstanding"),
        option("urgent","Before decision"),option("files","File reviews"),
        ["blocked","partial","stale","submitted","returned","verified","waived"].map(tag => option(tag,label(tag))));
      filter.value = state;
      const search = h("input",{type:"search",id:"task-search",placeholder:"Find a task","aria-label":"Find a task"});
      search.value = term;
      const list = h("div", {class:"task-list"});
      const count = h("p", {class:"small quiet",role:"status"});
      const more = button("Show more", () => { offset+=40; fill(); });
      const fill = () => {
        const local = data.items.filter(row => !scope || row.owner===scope);
        const matches = local.filter(row => (state==="all" || (state==="open" && !finished(row)) ||
          (state==="urgent" && row.due==="decision" && !finished(row)) || (state==="files" && row.source) || row.status===state)
          && [row.id,row.title,row.owner,row.parent,row.source].join(" ").toLowerCase().includes(term.toLowerCase()));
        count.textContent = (scope ? label(scope) : "All teams") + " · " + local.filter(r=>!finished(r)).length + " open of " + local.length + " · " + matches.length + " shown by filter";
        const shown = matches.slice(0,offset+40);
        list.replaceChildren(...shown.map(card));
        if (!shown.length) list.append(h("p",{class:"quiet"},data.items.length ? "No matching tasks." : "Add a requirement or send a work request. Each selected file gets its own review task."));
        more.hidden = shown.length>=matches.length;
      };
      who.onchange = () => { scope=who.value; offset=0; fill(); };
      filter.onchange = () => { state=filter.value; offset=0; fill(); };
      search.oninput = () => { term=search.value; offset=0; fill(); };
      body.replaceChildren(
        h("div",{class:"row"},button("Add tasks",()=>form("add"),{id:"new-task",class:"go"}),button("Refresh",reload)),
        h("div",{class:"task-filters"},who,filter,search),count,list,more,
        h("p",{class:"quiet small"},study.assistant_state.selected.mode==="chat" ?
          "Chat only cannot execute or verify tasks. Switch to a tool-enabled assistant in Next." :
          "The lead coordinates work. Only independent checks count as verified. Waivers stay visible."));
      fill();
    }
    reload();
  }


  function assistantDialog(study) {
    const a = study.assistant_state;
    const host = h("select", { id: "transfer-host" },
      Object.entries(ASSISTANT).map(([key, label]) => h("option", { value: key }, label)));
    if (!a.selected.host) host.prepend(h("option", { value: "", disabled: "" }, "Choose an assistant"));
    host.value = a.selected.host;
    const model = h("select", { id: "transfer-model" });
    const local = localControls("transfer-access");
    const custom = h("input", { id: "transfer-custom", placeholder: "Claude model name", "aria-label": "Claude model name" });
    custom.hidden = true;
    const note = h("div", { class: "quiet", role: "status" });
    const issue = h("div", { class: "error", role: "alert" });
    const mode = h("select", { id: "transfer-mode" },
      h("option", { value: "save" }, "Save for my next message"),
      h("option", { value: "resume" }, "Start a fresh session now"));
    const preview = h("button", { class: "go", id: "preview-transfer", onclick: prepare }, "Review handoff");
    const refreshLocal = h("button", { id: "transfer-refresh", onclick: () => load() }, "Refresh models");
    local.box.append(refreshLocal);
    const working = a.status === "running";
    const panel = studyDialog("Study assistant",
      h("p", { class: "quiet" }, study.name + " · " + (a.pinned ? "Study selection" : "Following defaults")),
      h("div", { class: "continuity-summary" },
        h("div", null, "Default for new studies", h("strong", null, labelChoice(a.default))),
        h("div", null, "Last reported", h("strong", null, labelChoice(a.last)))),
      working ? h("p", null, a.local ? "Finish this turn or press Stop in the study first. Independent runs keep going." :
        "Another window is supervising this study. Stop it there or wait for it to finish.") : null,
      a.routing_mode === "hybrid" ? h("p", { class: "quiet" }, "Before changing this primary, open Hybrid in the study and save Single model.") : null,
      h("div", { class: "continuity-grid" }, h("label", null, "Assistant", host), h("label", null, "Model", model, custom)),
      local.box, note, h("label", null, "After confirmation", mode), issue,
      h("div", { class: "row" }, preview, h("button", { onclick: closeDialog }, "Cancel")));
    let request = 0;
    async function load() {
      const token = ++request;
      model.disabled = preview.disabled = true;
      local.box.hidden = true;
      custom.hidden = true;
      if (!host.value) {
        model.replaceChildren(h("option", { value: "" }, "Choose an assistant first"));
        return;
      }
      model.replaceChildren(h("option", null, "Loading…"));
      note.textContent = "";
      issue.textContent = "";
      try {
        const data = await api("/api/models?assistant=" + host.value);
        if (token !== request) return;
        local.show(data, host.value === a.selected.host ? a.selected.mode : null);
        const selected = host.value === a.selected.host ? a.selected.model : data.model;
        const options = [...data.options];
        if (host.value === "claude") options.push(["--custom", "Enter another model"]);
        model.replaceChildren(...options.map(([value, name]) => h("option", { value }, name)));
        const known = options.some(([value]) => value === selected);
        if (known) model.value = selected;
        else if (host.value === "claude") { model.value = "--custom"; custom.value = selected; custom.hidden = false; }
        else if (isLocal(host.value) && !selected && options.length) model.selectedIndex = 0;
        else model.selectedIndex = -1;
        note.textContent = data.issue || ((known || model.selectedIndex >= 0) ? "A fresh session starts with the checked handoff." : "Check the model name before continuing.");
        model.disabled = !data.available;
        preview.disabled = working || !data.available;
      } catch (error) { if (token === request) issue.textContent = error.message; }
    }
    model.onchange = () => { custom.hidden = model.value !== "--custom"; };
    host.onchange = load;
    load();
    async function prepare() {
      if (model.selectedIndex < 0 || (!custom.hidden && !custom.value.trim())) { issue.textContent = "Choose a model first."; return; }
      preview.disabled = host.disabled = mode.disabled = model.disabled = refreshLocal.disabled = local.mode.disabled = custom.disabled = true;
      if (isLocal(host.value)) note.textContent = "Testing with a sample request. No study data is sent during this check.";
      issue.textContent = "";
      try {
        const plan = await api("/api/assistant", { path: study.path, host: host.value,
          model: custom.hidden ? model.value : custom.value.trim(), ...local.payload(), resume: mode.value === "resume" });
        if (!panel.isConnected) return;
        const errorBox = h("p", { role: "alert", class: "error" });
        const confirm = h("button", { id: "confirm-transfer", class: "go", onclick: async () => {
          confirm.disabled = true;
          try {
            const result = await api("/api/assistant", { nonce: plan.nonce });
            if (!confirm.isConnected) return;
            closeDialog();
            view.note = (result.started ? "Starting " : "Saved for the next message · ") + labelChoice(result.selected);
            render();
          } catch (error) { errorBox.textContent = error.message; }
        } }, plan.resume ? "Confirm and resume" : "Confirm selection");
        studyDialog("Review handoff",
          h("p", { class: "quiet" }, study.name + " · " + plan.stage + " · E" + plan.events),
          h("h3", null, labelChoice(plan.target)),
          h("p", null, plan.resume ? "This starts a fresh turn and sends the checked context to the selected assistant now." :
            "No message will be sent now. The selected assistant receives current study context when you next send a message."),
          plan.target.mode === "chat" ? null : h("p", { class: "quiet" }, "The assistant can request relevant study files, saved dialogue and memory. Existing runs keep their IDs and budget. No task is retried by switching."),
          plan.warning ? h("p", null, plan.warning) : null,
          plan.pending.length ? h("p", null, "Waiting for you · " + plan.pending.join(" · ")) : null,
          plan.issues.map((item) => h("p", { class: "error" }, item)),
          h("details", null, h("summary", null, "Read handoff.md"), h("pre", null, plan.text)),
          errorBox, h("div", { class: "row" }, confirm, h("button", { onclick: () => assistantDialog(study) }, "Back")));
      } catch (error) { issue.textContent = error.message; note.textContent = ""; }
      finally { preview.disabled = host.disabled = mode.disabled = model.disabled = refreshLocal.disabled = local.mode.disabled = custom.disabled = false; }
    }
  }

  function memoryDialog(study, initial = "search", term = "") {
    const path = study.path;
    const modes = { search: "All notes", recall: "Ready to use", pending: "Pending", failures: "Failed approaches",
      conflicts: "Conflicts", health: "Needs review", semantic: "Semantic search", timeline: "Study timeline" };
    const options = (rows) => rows.map(([key, label]) => h("option", { value: key }, label));
    const filter = h("select", { id: "memory-mode", "aria-label": "Memory view" }, options(Object.entries(modes)));
    filter.value = initial;
    const search = h("input", { id: "memory-query", type: "search", "aria-label": "Search memory", placeholder: "Search notes or evidence", value: term });
    const note = h("p", { class: "quiet", role: "status" });
    const fields = ["category", "tag", "scope", "state", "source", "author", "confidence", "topic", "claim", "related"];
    const inputs = {};
    const choices = { category: ["working","episodic","semantic","procedural","decision","negative","prospective"],
      state: ["proposed","verified","rejected","invalidated","superseded","resolved"],
      scope: ["study","private","reviewer"], confidence: ["low","medium","high"] };
    const details = h("details", { id: "memory-filters" }, h("summary", null, "Filter by category, tag, source or status"),
      h("div", { class: "continuity-grid" }, fields.map((key) => {
        const id = "filter-" + key;
        const input = choices[key] ? h("select", { id }, options([["","Any"], ...choices[key].map((v) => [v,v])]))
          : h("input", { id, maxlength: "120" });
        inputs[key] = input;
        input.onchange = () => load();
        return h("label", null, key[0].toUpperCase() + key.slice(1), input);
      })), h("button", { onclick: () => { fields.forEach((f) => { inputs[f].value = ""; }); load(); } }, "Reset filters"));
    const list = h("div", { id: "memory-results" });
    const newNote = h("button", { class: "go", id: "new-note", onclick: propose }, "Add note");
    newNote.disabled = true;
    const panel = studyDialog("Study memory", h("p", { class: "quiet" }, study.name + " · Reviewed notes support the work. The study record governs decisions."),
      h("div", { class: "row" }, newNote, h("button", { id: "open-handoff", onclick: handoff }, "Handoff"),
        h("button", { id: "compare-studies", onclick: compareStudies }, "Compare studies"),
        h("button", { onclick: () => transferNote() }, "Import note"),
        h("button", { onclick: async () => {
          try { note.textContent = (await api("/api/memory", { path, action: "export" })).message; }
          catch (error) { note.textContent = error.message; }
        } }, "Export Markdown")),
      h("div", { class: "memory-search" }, filter, search, h("button", { onclick: () => load() }, "Search")), details, note, list);
    const back = () => memoryDialog(study, filter.value, search.value);
    let results, serial = 0;
    async function load(offset = 0) {
      const token = ++serial;
      note.textContent = "Reading memory…";
      list.replaceChildren();
      newNote.disabled = true;
      try {
        details.hidden = filter.value === "timeline";
        const params = new URLSearchParams({ path, mode: filter.value, q: search.value, offset });
        if (!details.hidden) fields.forEach((key) => { if (inputs[key].value) params.set(key, inputs[key].value.trim()); });
        const page = await api("/api/memory?" + params);
        if (token !== serial || !panel.isConnected) return;
        results = page;
        newNote.disabled = false;
        note.textContent = page.total ? (page.offset + 1) + "–" + (page.offset + page.items.length) + " of " + page.total : "No matching records. Add an observation or check the study timeline.";
        if (filter.value === "semantic") note.textContent += " · " + page.engine + " · Reviewed notes only";
        list.replaceChildren(...page.items.map(card),
          h("div", { class: "row" }, offset ? h("button", { onclick: () => load(offset - 12) }, "Previous") : null,
            page.total > offset + 12 ? h("button", { onclick: () => load(offset + 12) }, "Next page") : null));
      } catch (error) { if (token === serial) note.textContent = error.message; }
    }
    filter.onchange = () => load();
    search.onkeydown = (e) => { if (e.key === "Enter") load(); };
    load();
    async function handoff() {
      try {
        const view = await api("/api/handoff?path=" + encodeURIComponent(path));
        if (!panel.isConnected) return;
        studyDialog("Study handoff", h("p", { class: "quiet" }, "Freshly checked against the study record and registered files."),
          h("pre", { id: "handoff-text" }, view.text),
          view.transfers.length ? h("details", null, h("summary", null, "Recent selections"),
            view.transfers.slice().reverse().map((t) => h("p", null, t.at + " · " + labelChoice(t.to) + (t.resume ? " · Resume" : " · Saved")))) : null,
          h("div", { class: "row" }, h("button", { onclick: back }, "Back to memory"), h("button", { onclick: () => assistantDialog(study) }, "Study assistant")));
      } catch (error) { note.textContent = error.message; }
    }
    function card(n) {
      const actions = n.state === "proposed" ? (n.stale ? ["reject"] : ["verify", "reject"])
        : n.state === "verified" ? ["invalidate", "supersede", ...(n.category === "prospective" ? ["resolve"] : [])] : [];
      const info = [n.id, n.category, n.author, n.state, n.stale && "stale", n.scope === "reviewer" && "reviewer only", n.scope === "private" && "only you"].filter(Boolean);
      return h("article", { class: "memory-card" },
        h("div", { class: "quiet" }, info.join(" · ")), h("p", null, n.text),
        n.evidence ? h("p", { class: "quiet" }, n.source + " · " + n.evidence) : null,
        n.tags?.length ? h("div", { class: "row" }, n.tags.map((tag) => n.comparing ? h("span", { class: "quiet" }, "#" + tag) : h("button", { class: "tag-filter", onclick: () => {
          inputs.tag.value = tag; details.open = true; load();
        } }, "#" + tag))) : null,
        n.claim ? h("p", null, n.claim + " = " + n.value) : null,
        n.match ? h("p", { class: "quiet" }, "Retrieved by " + n.match.signals.join(" · ")) : null,
        n.issues?.length ? h("p", null, "Withheld · " + n.issues.join(" · ")) : null,
        n.conflicts?.length ? h("div", null, h("p", null, "Withheld · possible conflict"),
          n.conflicts.map((id) => h("button", { class: "compare-note", onclick: () => compareNote(n, id) },
            "Compare " + id + " · " + n.checks.filter((c) => c.other === id).map((c) => c.rule).join(", ")))) : null,
        n.origin ? h("p", null, "Imported from " + n.origin.project + " · " + n.origin.id) : null,
        n.history ? h("details", null, h("summary", null, "Source and history"),
          h("p", null, "Confidence · " + n.confidence + " · Brief v" + n.brief + (n.topic ? " · " + n.topic : "") + (n.related ? " · Related to " + n.related : "")),
          h("pre", null, JSON.stringify(n.reference, null, 2), n.origin ? "\n" + JSON.stringify(n.origin, null, 2) : ""),
          n.history.map((row) => h("p", null, [row.action, row.actor, row.at, row.reason, row.replacement].filter(Boolean).join(" · ")))) : null,
        actions.length ? h("div", { class: "row" }, actions.map((action) =>
          h("button", { onclick: () => review(n, action) }, action[0].toUpperCase() + action.slice(1)))) : null);
    }
    async function compareNote(n, id) {
      try {
        const pair = await Promise.all([n.id,id].map(async (q) => (await api("/api/memory?" +
          new URLSearchParams({ path, mode: "history", q }))).items[0]));
        if (!panel.isConnected) return;
        if (!pair[0]?.conflicts.includes(id) || !pair[1]?.conflicts.includes(n.id)) {
          note.textContent = "This conflict has changed. Refresh the results."; return;
        }
        studyDialog("Review conflict", h("p", { class: "quiet" }, "Check both sources. Reject an incorrect proposal or invalidate an obsolete verified note. Verify a replacement before superseding the old one."),
          pair.map((r) => card({ ...r, conflicts: [], comparing: true })),
          h("div", { class: "row" }, pair.every((r) => r.state === "verified") ? h("button", { id: "distinguish", onclick: () => {
            const reason = h("textarea", { id: "note-reason", rows: "3", maxlength: "700" });
            submit("Keep both", () => ({ action: "distinguish", id: pair[0].id, revision: pair[0].revision,
              other: pair[1].id, other_revision: pair[1].revision, reason: reason.value }),
              pair.map((r) => h("p", null, r.id + " · " + r.text)),
              h("label", null, "Explain why these verified notes apply to different contexts", reason));
          } }, "Different contexts") : null, h("button", { onclick: back }, "Back to memory")));
      } catch (err) { note.textContent = err.message; }
    }
    function submit(title, data, ...fields) {
      const warning = h("p", { role: "alert", class: "error" });
      const button = h("button", { id: "save-note", class: "go", onclick: async () => {
        button.disabled = true;
        try {
          await api("/api/memory", { path, ...data() });
          if (button.isConnected) memoryDialog(study);
        } catch (error) { warning.textContent = error.message; button.disabled = false; }
      } }, title);
      studyDialog(title, ...fields, warning, h("div", { class: "row" }, button, h("button", { onclick: back }, "Cancel")));
    }
    function review(n, action) {
      const reason = h("textarea", { id: "note-reason", rows: "3", maxlength: "700" });
      const replacement = h("input", { placeholder: "M0002" });
      submit(action[0].toUpperCase() + action.slice(1) + " note",
        () => ({ action, id: n.id, revision: n.revision, reason: reason.value, replacement: replacement.value.trim() }),
        h("p", null, n.id + " · " + n.text), h("p", { class: "quiet" }, n.source + " · " + n.evidence),
        action === "supersede" ? h("label", null, "Verified replacement ID", replacement) : null,
        h("label", null, "Reason for this decision", reason));
    }
    function propose() {
      const category = h("select", { id: "note-category" }, options(results.categories.map((c) => [c, c[0].toUpperCase() + c.slice(1)])));
      const text = h("textarea", { id: "note-text", maxlength: "2400", rows: "3" });
      const source = h("input", { id: "note-source", list: "source-options", value: results.event });
      const sources = h("datalist", { id: "source-options" }, [results.event, ...results.sources].map((value) => h("option", { value })));
      const evidence = h("input", { id: "note-evidence", maxlength: "700", placeholder: "File, section or observed outcome" });
      const confidence = h("select", null, options([["medium", "Medium"], ["low", "Low"], ["high", "High"]]));
      const topic = h("input", { maxlength: "96", placeholder: "Optional assertion key" });
      const related = h("input", { placeholder: "Optional note ID" });
      const tags = h("input", { id: "note-tags", placeholder: "split, reproducibility", maxlength: "588" });
      const claim = h("input", { id: "note-claim", placeholder: "Test accuracy · run 3", maxlength: "120" });
      const value = h("input", { id: "note-value", placeholder: "81%", maxlength: "200" });
      const privateNote = h("input", { type: "checkbox", id: "private-note" });
      submit("Propose note", () => ({ action: "propose", head: results.head, category: category.value, text: text.value, source: source.value,
        evidence: evidence.value, confidence: confidence.value, topic: topic.value, related: related.value, tags: tags.value, claim: claim.value, value: value.value, private: privateNote.checked }),
        h("div", { class: "continuity-grid" }, h("label", null, "Category", category), h("label", null, "Confidence", confidence)),
        h("label", null, "Observation", text), h("label", null, "Artifact, run ID or timeline event", source, sources),
        h("label", null, "Evidence", evidence),
        h("div", { class: "continuity-grid" }, h("label", null, "Topic", topic), h("label", null, "Related note", related)),
        h("label", null, "Tags, separated by commas", tags),
        h("div", { class: "continuity-grid" }, h("label", null, "Optional claim", claim), h("label", null, "Value", value)),
        h("label", { class: "memory-choice" }, privateNote, "Only me · exclude from assistants, exports and other studies"),
        h("p", { class: "quiet" }, "Two different statements with the same topic are held for review. Exclude secrets and private review material."));
    }
    async function compareStudies() {
      try {
        const overview = await api("/api/overview");
        if (!panel.isConnected) return;
        const choices = overview.studies.filter((s) => s.path !== path && !s.damaged);
        const boxes = choices.map(() => h("input", { type: "checkbox" }));
        const lookup = h("input", { type: "search", id: "comparison-query", placeholder: "Example · How to avoid data leakage" });
        const warning = h("p", { role: "status", class: "quiet" });
        const matches = h("div", { id: "comparison-results" });
        let serial = 0;
        const reset = () => { serial++; matches.replaceChildren(); warning.textContent = ""; };
        lookup.oninput = reset;
        boxes.forEach((b) => { b.onchange = reset; });
        const run = h("button", { id: "search-comparison", class: "go", onclick: async () => {
          reset();
          const token = serial;
          const studies = choices.filter((s,i) => boxes[i].checked).map((s) => s.path);
          if (!studies.length || studies.length > 8 || !lookup.value.trim()) {
            warning.textContent = "Select one to eight studies and enter a search."; return;
          }
          warning.textContent = "Checking reviewed notes…";
          try {
            const page = await api("/api/memory/compare", { path, studies, q: lookup.value, consent: true });
            if (!matches.isConnected || token !== serial) return;
            warning.textContent = page.engine + " · " + page.total + (page.total === 1 ? " match" : " matches") + (page.total > 24 ? " · Showing the first 24" : "");
            matches.replaceChildren(...page.items.map((n) => h("article", { class: "memory-card" },
              h("div", { class: "quiet" }, [n.project, n.id, n.category, n.match.signals.join(", ")].join(" · ")),
              h("p", null, n.text), h("p", { class: "quiet" }, n.source + " · " + n.evidence),
              h("button", { onclick: () => submit("Import as proposal",
                () => ({ action: "import", from: n.from, id: n.id, revision: n.revision, study: n.study, head: page.head }),
                h("p", null, n.from + " → " + study.name), h("p", null, n.text),
                h("p", null, n.source + " · " + n.evidence),
                n.claim ? h("p", null, n.claim + " = " + n.value) : null,
                h("p", { class: "quiet" }, "Copy this observation and evidence locator into this study for independent review. Later changes and deletions do not sync."))
              }, "Review import"))));
          } catch (err) { if (token === serial) warning.textContent = err.message; }
        } }, "Search selected studies");
        studyDialog("Compare studies", h("p", { class: "quiet" },
          "One local search of verified methods, definitions and failed approaches. Private, disputed, outdated and imported notes are excluded. No results enter this study or its assistant until you choose to import."),
          choices.length ? choices.map((s,i) => h("label", { class: "memory-choice" }, boxes[i],
            h("span", null, s.name, h("small", null, s.path)))) : h("p", null, "No other studies are available."),
          h("label", null, "Find related knowledge", lookup),
          h("div", { class: "row" }, choices.length ? run : null, h("button", { onclick: back }, "Back")), warning, matches);
      } catch (err) { note.textContent = err.message; }
    }

    async function transferNote() {
      try {
        const overview = await api("/api/overview");
        if (!panel.isConnected) return;
        const choices = overview.studies.filter((s) => s.path !== path && !s.damaged);
        if (!choices.length) { note.textContent = "No other study is available."; return; }
        const from = h("select", null, options(choices.map((s) => [s.path, s.name + " · " + s.folder])));
        const id = h("input", { placeholder: "M0001" });
        const error = h("p", { class: "error", role: "alert" });
        const inspect = h("button", { onclick: async () => {
          const source = from.value;
          try {
            const query = new URLSearchParams({ path: source, mode: "history", q: id.value.trim() });
            const n = (await api("/api/memory?" + query)).items[0];
            if (!inspect.isConnected) return;
            if (!n?.usable || n.id !== id.value.trim().toUpperCase() || n.scope !== "study" || !["procedural", "negative", "semantic"].includes(n.category))
              throw new Error("Choose a current reviewed method, lesson or definition.");
            submit("Import as proposal", () => ({ action: "import", from: source, id: n.id, revision: n.revision }),
              h("p", null, source + " → " + study.name), h("p", null, n.text), h("p", null, n.evidence),
              h("p", { class: "quiet" }, "This copies the note and evidence locator. It requires fresh review here. Later changes do not sync."));
          } catch (e) { error.textContent = e.message; }
        } }, "Preview note");
        studyDialog("Import a note", h("p", { class: "quiet" }, "Choose a verified procedural, negative or semantic note from a study you own."),
          h("label", null, "Source study", from), h("label", null, "Note ID", id), error, h("div", { class: "row" }, inspect, h("button", { onclick: back }, "Back")));
      } catch (error) { note.textContent = error.message; }
    }
  }

  async function drawStudy(quietly) {
    const path = view.study;
    if (quietly && batches.get(path)?.busy) return;
    const study = await api("/api/study?path=" + encodeURIComponent(path));
    if (view.tab !== "study" || view.study !== path || view.locked) return;
    const chat = await api("/api/chat?path=" + encodeURIComponent(path));
    if (view.tab !== "study" || view.study !== path || view.locked) return;
    const mark = JSON.stringify([study, chat.entries.length, chat.busy, chat.model]);
    if (quietly && mark === view.mark) return;  // nothing moved: the page stays as the person is reading it
    view.mark = mark;
    const old = document.getElementById("talk");
    const wasAt = old ? old.scrollTop : null;
    const wasAtEnd = !old || old.scrollHeight - old.scrollTop - old.clientHeight < 80;
    const other = study.choices.filter((choice) => !choice.waiting);
    const open = study.findings.filter((finding) => finding.status === "open");
    const changes = study.changes.filter((change) => change.status === "open");
    const need = study.question || study.choices.some((choice) => choice.waiting);
    const pill = chat.busy || (study.running.length && !need) ? ["working", chat.busy ? "Research session running" : "Study run in progress"] : need ? ["you", "Waiting for you"] : study.finished ? ["done", "Finished"] : ["idle", "Nothing is running"];
    const talk = h("div", { id: "talk", "aria-label": "Study conversation", role: "region", tabindex: "0" }, talkNodes(chat, study.path));
    view.busy = chat.busy;
    const stepNow = study.steps.find((step) => step.state === "now" || step.state === "again");
    const followUp = study.finished && !study.choices.some((choice) => choice.action === "resume");
    const hasDecision = study.choices.some((choice) => choice.waiting);
    const actions = [
      { id: "study-decisions", label: "Decisions", primary: hasDecision, open: () => studyDecisions(study.path) },
      { id: "study-settings", label: "Study settings", primary: false, open: () => studySettings(study) },
      { id: "all-conversations", label: "Chat history", primary: false, open: () => go("history", study.path) },
    ];
    const toggle = h("button", { id: "toggle-details", class: "icon-button", "aria-controls": "study-details",
      "aria-expanded": String(!hideDetails), "aria-label": hideDetails ? "Show study details" : "Hide study details",
      title: hideDetails ? "Show study details" : "Hide study details", onclick: () => {
        hideDetails = !hideDetails;
        if (!stackedStudy.matches) desktopDetails = !hideDetails;
        applyDetails();
        if (!hideDetails && stackedStudy.matches) {
          const details = document.getElementById("study-details");
          details.focus({ preventScroll: true });
          details.scrollIntoView({ block: "start" });
        }
      } }, workspaceIcon("details"));
    const toolbar = h("div", { class: "study-buttons" + (hasDecision ? " pending" : "") },
      actions.map(({ id, label, open }) => h("button", { id, onclick: open }, label)));
    show(
      h("header", { class: "study-heading" },
        h("div", { class: "studybar" },
        h("h2", { title: study.name }, study.name),
        h("div", { class: "chips" },
          h("span", { class: "chip" }, study.finished ? "All " + study.total + " steps done" : "Step " + study.step + " of " + study.total + (stepNow ? ": " + stepNow.name : "")),
          h("span", { class: "chip pill " + pill[0], id: "pill" }, pill[1]),
          h("span", { class: "chip", id: "assistant", ...(!chat.model ? { hidden: "" } : {}) }, chat.model ? "Last reported · " + ASSISTANT[chat.assistant] : ""),
          h("span", { class: "chip", id: "model" }, "Model: " + (chat.model || "not used yet"))),
        continuityRow(study)),
      h("nav", { class: "study-actions", "aria-label": "Study actions" },
        toolbar, toggle,
        study.budget_issue ? h("span", { class: "budget-alert" }, "Budget needs correction") : null)),
      view.note ? h("p", { class: "done" }, view.note) : null,
      h("div", { class: "desk" },
        h("div", { class: "main", id: "chat" },
          publicationOutputs(study), manuscriptPanel(study), teamWork(study), talk,
          nextStep(study, chat, followUp),
          !study.finished || followUp ? composer(study) : null),
        h("aside", { class: "side", id: "study-details", tabindex: "-1", "aria-label": "About this study" },
          h("div", { class: "sidetitle" }, "Study progress", h("span", { class: "quiet" },
            study.steps.filter((step) => step.state === "done").length + " / " + study.total)),
          h("div", { class: "progress-track", "aria-hidden": "true" },
            study.steps.map((step) => h("span", { class: "segment-" + step.state }))),
          h("ol", { class: "steps" }, study.steps.map((step) =>
            h("li", { class: step.state, title: step.plain }, h("span", { class: "dot", "aria-hidden": "true" }),
              h("span", null, step.name, step.state === "now" || step.state === "again" ? h("span", { class: "plainline" }, step.plain) : null,
                h("span", { class: "sr" }, " (" + STEP_WORD[step.state] + ")"))))),
          study.blockers.length && !study.finished ? part("needs", "What this step still needs", study.blockers.length, () =>
            study.blockers.map((line) => h("div", { class: "item" }, line))) : null,
          study.brief.version ? part("plan", "The plan" + (study.brief.confirmed ? " (you said yes)" : " (waits for your yes)"), 0, () =>
            Object.entries(study.brief.fields).map(([key, value]) => h("div", { class: "item" }, h("div", { class: "tag" }, key), h("div", { class: "plantext" }, rich(value))))) : null,
          study.files.length ? h("div", { id: "files" }, part("files", "What the team has written", study.files.length, () =>
            study.files.map((file) => h("div", { class: "item" },
              h("div", null, h("span", { class: "state" }, file.kind), " (step " + file.step + ")"),
              file.downloadable ? h("div", null, download(study, "artifact", "Download " + file.path, file.kind))
                : h("p", { class: "quiet" }, "Saved file unavailable: " + file.path),
              reader("file:" + file.kind, "/api/file?path=" + encodeURIComponent(study.path) + "&kind=" + encodeURIComponent(file.kind), "Read it",
                (got) => (got.same ? "" : "This file changed after the team handed it in.\n\n") + got.text + (got.cut ? "\n\n(This preview shows the beginning. Download the complete file above.)" : "")))))) : null,
          study.extra_outputs.length ? part("extra-outputs", "Additional saved outputs", study.extra_outputs.length, () =>
            study.extra_outputs.map((name) => h("div", { class: "item" }, download(study, "extra", "Download " + name, name)))) : null,
          study.given.length ? h("div", { id: "given" }, part("given", "Your files for the team", study.given.length, () => [
            h("p", { class: "quiet" }, "Stored under " + study.given_dir + ". Use Study files to search and reattach saved sources."),
            study.given.map((file) => h("div", { class: "item" }, file.name, h("span", { class: "quiet small" }, file.folder ? " · Folder" : " · " + size(file.size))))])) : null,
          study.runs.length ? h("div", { id: "runs" }, part("runs", "Runs on this computer", study.runs.length, () => [
            h("p", { class: "quiet" }, study.runs_mode === "auto"
              ? "The team starts runs without asking you, inside the budget."
              : "The team asks you before each run. Nothing starts without your yes."),
            study.runs.map((run) => {
              const look = reader("run:" + run.id, "/api/run-output?path=" + encodeURIComponent(study.path) + "&job=" + encodeURIComponent(run.id),
                "Show what it printed", (got) => got.text || "Nothing was printed yet.");
              return h("div", { class: "item" },
                h("div", null, h("span", { class: "state" }, run.id + ": " + run.state), run.experiment ? " (" + run.experiment + ")" : ""),
                h("code", { class: "line" }, run.command),
                run.expect ? h("div", { class: "quiet" }, "The team expects: " + run.expect) : null,
                run.results.map((result) => h("div", null, "Result: " + result.name + " = " + result.value + (result.note ? " (" + result.note + ")" : ""))),
                run.log_available ? h("div", null, download(study, "run-log", "Download " + run.id + " output log", run.id)) : null,
                run.state === "waits for your yes" || run.state === "ready to start" ? null : look);
            })])) : null,
          open.length ? part("findings", "Problems the reviewers found", open.length, () =>
            open.map((finding) => h("div", { class: "item" },
              h("div", { class: "tag " + finding.severity }, finding.id + ", " + finding.severity + ", by " + finding.by),
              h("div", null, finding.text)))) : null,
          changes.length ? part("changes", "Changes you asked for", changes.length, () =>
            changes.map((change) => h("div", { class: "item" },
              h("div", { class: "tag" }, change.id),
              h("div", null, change.text),
              h("div", { class: "quiet" }, change.impact ? "What it would cost: " + change.impact : "The lead is still writing what it would cost.")))) : null,
          part("more", "Other things you can do", 0, () => other.map((choice) => choiceButton(study, choice, false))),
          part("numbers", "Numbers", 0, () => [
            h("div", { class: "item" }, study.budget ? "Budget: " + study.budget.committed + " of " + study.budget.limit + " " + study.budget.unit + " used or set aside." : "Budget: none set."),
            study.exposure ? h("div", { class: "item" }, "Exposure Score: " + study.exposure.low + " to " + study.exposure.high + " of 100. Higher means more open weak points. It is not a chance of being right.") : null,
            h("div", { class: "item" }, "The guard has refused " + study.guard_denials + " step(s) in this study."),
            h("div", { class: "item" }, "Decisions you took on this page: " + study.web_decisions + "."),
            study.skills_used.length ? h("div", { class: "item" }, "Skills of the library that the team used: " + study.skills_used.join(", ") + ".") : null]),
          part("report", "The full report", 0, () => [
            h("div", { class: "item" }, download(study, "project-report", "Download project record (Markdown)")),
            h("div", { class: "item" }, proofLink(study, "project-record")),
            h("pre", { id: "report" }, study.report)]),
          part("about", "About this study and this conversation", 0, () => h("div", { id: "other" },
            h("p", null, "The conversation uses the assistant shown in Next. Use Settings to change the default for new studies. ARF shows your study decisions and the commands waiting for your permission."),
            h("p", null, "The folder of this study on your computer:"),
            h("code", { class: "line" }, study.folder),
            chat.total ? h("p", null, download(study, "conversation", "Download saved conversation (JSON)")) : null,
            study.session_log_available ? h("p", null, download(study, "session-log", "Download app session log (all studies)")) : null,
            h("p", null, "Use the conversation above for the selected assistant. The command below opens the study in a separate Claude Code window."),
            copyLine(study.claude_line))))));
    applyDetails();
    if (window.arfStudyActions) releaseStudyActions = window.arfStudyActions(toolbar, actions);
    if (view.follow || wasAtEnd) talk.scrollTop = talk.scrollHeight;
    else talk.scrollTop = wasAt;
    view.follow = false;
    view.note = "";
  }

  // ---- a decision: fill in, see it, say yes -----------------------------------------------------------

  function closeDialog() {
    dialogEl.className = "hidden";
    dialogEl.replaceChildren();
    document.querySelector(".workspace-content").inert = false;
    document.getElementById("workspace-sidebar").inert = false;
    if (dialogSource?.isConnected) dialogSource.focus();
    else if (dialogSource && !view.locked) document.getElementById("study-decisions")?.focus({ preventScroll: true });
    dialogSource = null;
  }

  function openDialog(content) {
    if (dialogEl.className === "hidden") dialogSource = document.activeElement;
    dialogEl.replaceChildren(content);
    dialogEl.setAttribute("aria-labelledby", "dialog-title");
    dialogEl.className = "";
    document.querySelector(".workspace-content").inert = true;
    document.getElementById("workspace-sidebar").inert = true;
    dialogEl.querySelector("input, select, button")?.focus();
  }

  function decide(study, choice, goBack = closeDialog) {
    const inputs = {};
    const widgets = {};
    const problem = h("p", { class: "error", id: "decision-error", role: "alert" });
    const rows = choice.fields.map((field) => {
      if (field.kind === "pick") {
        const radios = field.options.map(([value, label], index) => {
          const radio = h("input", { type: "radio", name: field.name, value: value, id: field.name + index });
          return h("label", { class: "choice", for: field.name + index }, radio, label);
        });
        inputs[field.name] = () => {
          const picked = dialogEl.querySelector('input[name="' + field.name + '"]:checked');
          return picked ? picked.value : "";
        };
        return h("div", null, h("label", null, field.ask), radios);
      }
      const id = "f-" + field.name;
      const input = field.kind === "select"
        ? h("select", { id, required: "" }, h("option", { value: "" }, "Choose a unit"),
            field.options.map(([value, label]) => h("option", { value }, label)))
        : h("input", { type: "text", id, inputmode: field.kind === "number" ? "numeric" : "text" });
      input.value = field.value ?? "";
      input.setAttribute("aria-describedby", "decision-error");
      input.addEventListener("input", () => { input.removeAttribute("aria-invalid"); problem.textContent = ""; });
      widgets[field.name] = input;
      inputs[field.name] = () => {
        const value = input.value.trim();
        if (field.kind !== "number") return value;
        if (!/^(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)$/.test(value)) return NaN;
        const number = Number(value.replaceAll(",", ""));
        return Number.isSafeInteger(number) && number > 0 ? number : NaN;
      };
      return h("div", null, h("label", { for: id }, field.label || field.ask.replace(/:\s*$/, "")), input);
    });
    const preview = async () => {
      const fields = Object.assign({}, choice.preset);
      for (const [name, read] of Object.entries(inputs)) {
        const value = read();
        if (value === "" || Number.isNaN(value)) {
          problem.textContent = name === "limit" ? "Enter a whole number greater than zero, such as 60."
            : name === "unit" ? "Choose a unit from the list." : "Write an answer in each box.";
          widgets[name]?.setAttribute("aria-invalid", "true");
          widgets[name]?.focus();
          return;
        }
        fields[name] = value;
      }
      try {
        const seen = await api("/api/preview", { path: study.path, action: choice.action, fields: fields });
        if (dialogEl.contains(problem)) confirmStep(seen);
      } catch (error) {
        problem.textContent = error.message;
      }
    };
    const confirmStep = (seen) => {
      const again = h("p", { class: "error", role: "alert" });
      const yes = h("button", { class: "go", id: "say-yes", onclick: async () => {
        yes.disabled = true;
        try {
          const done = await api("/api/commit", { nonce: seen.nonce });
          closeDialog();
          view.note = done.after;
          render();
        } catch (error) {
          if (error.status === 409) {
            // Refresh the underlying study too, even if the user leaves with Escape.
            render(true);
            const review = h("button", { id: "review-latest", class: "go", onclick: async () => {
              review.disabled = true;
              try {
                const fresh = await api("/api/study?path=" + encodeURIComponent(study.path));
                if (!review.isConnected) return;
                const next = fresh.choices.find((item) => item.action === choice.action &&
                  (item.action === "confirm" || (item.action === "allow" && item.preset.job === choice.preset.job)));
                if (next) decide(fresh, next, () => studyDecisions(study.path));
                else { closeDialog(); render(); }
              } catch (reloadError) {
                review.disabled = false;
                again.textContent = reloadError.message;
              }
            } }, "Review latest");
            openDialog(h("div", { class: "box conflict" },
              h("h2", { id: "dialog-title" }, "Approval stopped"),
              h("p", { role: "alert" }, error.message), again,
              h("div", { class: "row" }, review, h("button", { onclick: () => { closeDialog(); render(); } }, "Close"))));
          } else {
            again.textContent = error.message;
            yes.disabled = false;
          }
        }
      } }, seen.explain.yes);
      // What the decision does, in short sentences. The exact text is shown only where the person must read
      // something before they decide: the plan, a command, a change, a problem.
      openDialog(h("div", { class: "box" },
        h("h2", { id: "dialog-title" }, seen.explain.title),
        seen.explain.lines.map((line) => h("p", null, line)),
        ["panel-mode", "confirm", "allow", "decide", "overrule", "instruct", "close"].includes(choice.action) ? h("pre", { id: "preview" }, seen.show) : null,
        h("div", { class: "row" }, yes, h("button", { id: "say-no", onclick: goBack }, seen.explain.no)),
        again));
      yes.focus();
    };
    if (!choice.fields.length) {  // nothing to fill in: go straight to what the decision does
      openDialog(h("div", { class: "box" }, h("h2", { id: "dialog-title" }, choice.label),
        h("p", { class: "quiet" }, "Checking this decision…"), problem,
        h("button", { onclick: goBack }, "Go back")));
      preview();
      return;
    }
    openDialog(h("div", { class: "box" },
      h("h2", { id: "dialog-title" }, choice.label),
      choice.action === "budget" ? h("p", { class: "quiet" }, choice.why) : null,
      rows,
      h("div", { class: "row" },
        h("button", { class: "go", id: "continue", onclick: preview }, "Continue"),
        h("button", { onclick: goBack }, "Go back")),
      problem));
  }

  // ---- check my setup -----------------------------------------------------------------------------------

  function stateRows(items) {
    return items.map((check) => h("div", { class: "item" },
      h("div", null, h("span", { class: "state " + check.state }, STATE_WORD[check.state]), " · ", check.title),
      h("div", { class: "quiet" }, check.detail),
      check.state !== "ok" && check.fix ? h("div", null, "What to do: " + check.fix) : null));
  }

  async function drawSetup() {
    const live = await api("/api/live");
    if (view.tab !== "setup" || view.locked) return;
    view.live = live.running;
    if (!live.assistant) {
      show(h("h2", null, "Check my setup"),
        h("p", null, "Choose an assistant and model before testing the connection."),
        h("button", { class: "go", id: "choose-assistant", onclick: () => go("settings") }, "Open Settings"));
      return;
    }
    const lib = await api("/api/skills");
    const libSaid = h("p", { class: "quiet" });
    const libAct = (label, id, path, after) => h("button", { id: id, onclick: async (event) => {
      event.target.disabled = true;
      libSaid.className = "quiet";
      libSaid.textContent = "Working… this needs the internet.";
      try {
        const got = await api(path, {});
        view.libNote = after(got);
        render();
      } catch (error) {
        event.target.disabled = false;
        libSaid.className = "error";
        libSaid.textContent = error.message;
      }
    } }, label);
    const libCard = h("div", { class: "card", id: "library" },
      lib.installed
        ? [h("div", { class: "item" }, h("span", { class: "state ok" }, "Installed"), " · " + lib.skills + " skills, version " +
            (lib.at_reviewed_version ? lib.version + " (the version this framework was reviewed with)" : "newer than " + lib.version)),
          lib.changed.length || lib.new.length ? h("div", { class: "item" }, "Not reviewed by this framework: " +
            lib.changed.length + " changed, " + lib.new.length + " new. The team is told so when it uses one.") : null,
          lib.adapted_changed.length ? h("div", { class: "item" }, "Parts of this framework were built from library files that have changed: " +
            lib.adapted_changed.join(", ") + ". Tell the builder.") : null,
          h("div", { class: "item" }, lib.updates === "auto"
            ? "It keeps itself up to date. You do not have to do anything." + (lib.last_update ? " Last update: " + lib.last_update.when + " (" + lib.last_update.changed.length + " skills changed, " + lib.last_update.new.length + " new)." : "")
            : "Automatic updates are off. You can turn them on under Settings."),
          lib.held_back.length ? h("div", { class: "item" }, "Held back, because they tell the agent to work without you: " + lib.held_back.join(", ") + ".") : null,
          lib.note ? h("div", { class: "item" }, lib.note) : null,
          lib.newer ? h("div", { class: "item" }, h("span", { class: "state unknown" }, "A newer version exists"), lib.checked ? " · seen " + lib.checked : "") : null]
        : h("div", { class: "item" }, h("span", { class: "state problem" }, "Not installed"), " · The team has no ML tool knowledge without it."),
      view.libNote ? h("p", { class: "done" }, view.libNote) : null,
      h("div", { class: "row" },
        lib.installed ? libAct(lib.updates === "auto" ? "Look for a newer version now" : "Look for a newer version", "lib-check", "/api/skills/check", (got) => "Checked: " + got.note + ".") : null,
        lib.installed && lib.newer && lib.updates !== "auto" ? libAct("Move to the newer version", "lib-update", "/api/skills/update", (got) =>
          "Moved to the newer version. Changed: " + (got.report.changed.join(", ") || "none") + ". New: " + (got.report.new.join(", ") || "none") + ". " + got.report.warnings.join(" ")) : null,
        lib.installed ? null : libAct("Download the skill library", "lib-install", "/api/skills/install", () => "The skill library is installed.")),
      libSaid);
    view.libNote = "";
    const moreLibs = h("div", { class: "card", id: "libraries" }, lib.libraries.map((one) =>
      h("div", { class: "item" },
        h("span", { class: "state " + (one.on && one.installed ? "ok" : one.on ? "unknown" : "off") },
          one.on && one.installed ? "In use" : one.on ? "Not downloaded yet" : "Switched off"),
        " · " + one.title + (one.on && one.installed ? " · " + count(one.skills, "skill") : "") + " · licence: " + one.licence)));
    const liveProblem = h("p", { class: "error" });
    const runLive = h("button", { class: "go", id: "run-live", onclick: async () => {
      try {
        await api("/api/live/start", {});
        view.live = true;
        render();
      } catch (error) {
        liveProblem.textContent = error.message;
      }
    } }, live.steps.length ? "Run the live test again" : "Run the live test");
    if (live.running) {
      runLive.disabled = true;
      runLive.textContent = "Running… " + live.steps.length + " of " + live.total + " done";
    }
    const liveText = "Research Framework live test" + (live.finished ? " (" + live.finished + ")" : "") + "\n" +
      live.steps.map((step) => STATE_WORD[step.state] + " | " + step.title + " | " + step.detail).join("\n");
    const copyLive = h("button", { id: "copy-live", onclick: async () => {
      try {
        await navigator.clipboard.writeText(liveText);
        copyLive.textContent = "Copied";
      } catch (error) {
        copyLive.textContent = "Select the text below and copy it";
      }
    } }, "Copy the results");
    const problem = h("p", { class: "error" });
    const list = h("div", { class: "card", id: "checks" },
      view.checks ? stateRows(view.checks) : h("p", { class: "quiet" }, "Press the button. It takes a few seconds."));
    const run = h("button", { class: "go", id: "run-checks", onclick: async () => {
      run.disabled = true;
      run.textContent = "Checking…";
      try {
        view.checks = (await api("/api/check", {})).checks;
        render();
      } catch (error) {
        run.disabled = false;
        run.textContent = "Check now";
        problem.textContent = error.message;
      }
    } }, view.checks ? "Check again" : "Check now");
    const practice = h("button", { id: "practice", onclick: async () => {
      try {
        const made = await api("/api/new-study", { name: "", practice: true });
        view.note = made.note;
        if (beforeStudy.length) {
          const queuedRows = beforeStudy;
          beforeStudy = [];
          uploadSources(made.path, queuedRows).catch((error) => batch(made.path).errors.push(error.message));
        }
        go("study", made.path);
      } catch (error) {
        problem.textContent = error.message;
      }
    } }, "Make a practice study");
    show(
      h("h2", null, "Check my setup"),
      h("p", null, "This looks at each part and says if it works. \"Not known yet\" means the page could not see it. It does not mean that it works."),
      h("div", { class: "row" }, run),
      problem,
      list,
      h("h3", null, "The AI and ML skill library"),
      h("p", null, "The built-in research guidance is ready. Choose individual tools and writing guides under Settings → Research skills. Existing library controls are below."),
      libCard,
      h("p", { class: "quiet" }, "Beside it, the framework takes chosen skills from further libraries: research method, statistics, literature, scientific writing and review. You switch a library on or off under Settings."),
      moreLibs,
      h("h3", null, "The live test"),
      h("p", null, isLocal(live.assistant)
        ? "Check the local model with a sample chat and, in Research tools mode, a harmless tool request. This sends no study files."
        : live.assistant === "codex"
        ? "Run your selected Codex model on a practice study and verify that it can read ARF's status."
        : "Run Claude Code on practice studies to check the connection, the guard, and a separate reviewer."),
      h("div", { class: "row" }, runLive, live.steps.length && !live.running ? copyLive : null),
      liveProblem,
      live.steps.length ? h("div", { class: "card", id: "live" }, stateRows(live.steps)) : null,
      live.steps.length && !live.running ? h("pre", { id: "live-text" }, liveText) : null,
      h("h3", null, "Try it without risk"),
      h("p", null, "A practice study lets you press the buttons and see what happens. Nothing in it is real."),
      practice
    );
  }

  // ---- settings ----------------------------------------------------------------------------------------------

  async function drawSettings() {
    const data = await workspaceOverview();
    const folder = h("input", { type: "text", id: "studies-dir" });
    folder.value = data.settings.studies_dir;
    const said = h("p", { class: "quiet" });
    const said2 = h("p", { class: "quiet", id: "model-said" });
    const host = h("select", { id: "assistant-pick", "aria-label": "Research assistant" },
      data.assistants.map(([value, label]) => h("option", { value }, label)));
    let firstSetup = !data.assistant;
    if (firstSetup) host.prepend(h("option", { value: "", disabled: "" }, "Choose an assistant"));
    host.value = data.assistant;
    const intro = h("p", { class: "quiet", id: "assistant-intro" }, firstSetup
      ? "Choose how to run your studies. Use an existing Claude Code or Codex account, or connect to Ollama or vLLM on this computer."
      : "Default for new studies. To switch an existing study, open its Next control. Pinned studies keep their own selection.");
    const ready = h("div", { id: "setup-next" });
    const local = localControls("local-access");
    const pick = h("select", { id: "model-pick", "aria-label": "Model" });
    const name = h("input", { type: "text", id: "model-name", class: "hidden", "aria-label": "Name of the Claude Code model" });
    const desktopHint = h("p", { class: "small quiet", id: "desktop-hint" });
    const catalogStatus = h("p", { class: "quiet", id: "model-catalog-status", role: "status" });
    const setupStatus = h("p", { class: "quiet", id: "codex-setup-status", role: "status" });
    const setupCodex = h("button", { class: "go", id: "setup-codex", onclick: async () => {
      const request = loading;
      setupCodex.disabled = true;
      setupStatus.textContent = "Starting Codex setup…";
      try {
        await followSetup(await api("/api/codex/setup", {}), request, true);
      } catch (error) {
        if (request !== loading) return;
        setupStatus.textContent = error.message;
        setupCodex.disabled = false;
      }
    } }, "Set up Codex");
    const setupPanel = h("div", { class: "hidden" },
      h("p", { class: "quiet" }, "Download Codex to use with Research Framework. This needs internet access and about 1 GB of free space."),
      h("div", { class: "row" }, setupCodex), setupStatus);
    const custom = "--custom";
    let loading = 0;
    const choose = "--choose";
    const saveAssistant = h("button", { class: "go", id: "save-model", onclick: async () => {
      if (!host.value || pick.selectedIndex < 0 || pick.value === choose || (pick.value === custom && !name.value.trim())) {
        said2.className = "error";
        said2.textContent = "Choose an assistant and a model before saving.";
        return;
      }
      saveAssistant.disabled = host.disabled = refresh.disabled = pick.disabled = local.mode.disabled = true;
      if (isLocal(host.value)) { said2.className="quiet"; said2.textContent="Testing the selected model without study data…"; }
      try {
        const saved = await api("/api/settings", { assistant: host.value, ...local.payload(), model: pick.value === custom ? name.value.trim() : pick.value });
        view.checks = null;
        if (firstSetup) {
          firstSetup = false;
          intro.textContent = "This selection applies to new studies. Existing study selections are preserved.";
          ready.replaceChildren(h("div", { class: "row" },
            h("button", { class: "go", id: "setup-home", onclick: () => go("home") }, "Start a study"),
            h("button", { id: "setup-test", onclick: () => go("setup") }, "Check my setup")));
        }
        said2.className = "done";
        said2.textContent = "Saved for new studies and studies following defaults · " + (saved.model ? saved.model + " in " : "the default model in ")
          + ASSISTANT[saved.assistant] + ". Use Next in an open study to change its assistant.";
      } catch (error) {
        said2.className = "error";
        said2.textContent = error.message;
      } finally {
        saveAssistant.disabled = host.disabled = refresh.disabled = pick.disabled = local.mode.disabled = false;
      }
    } }, "Save assistant and model");
    const refresh = h("button", { id: "refresh-models", onclick: () => loadModels(true) }, "Refresh models");
    async function followSetup(status, request, refreshWhenReady = false) {
      const current = () => request === loading && setupPanel.isConnected && host.value === "codex";
      while (current()) {
        setupStatus.textContent = status.message;
        setupCodex.disabled = status.state === "installing";
        if (status.state !== "installing") {
          if (status.state === "ready" && refreshWhenReady) {
            view.checks = null;
            await loadModels(true);
          }
          return;
        }
        refreshWhenReady = true;
        await new Promise((resolve) => setTimeout(resolve, 1200));
        if (!current()) return;
        status = await api("/api/codex/setup");
      }
    }
    async function loadModels(force = false) {
      const selected = host.value;
      const request = ++loading;
      pick.disabled = saveAssistant.disabled = true;
      local.box.hidden = true;
      refresh.disabled = !selected;
      desktopHint.textContent = data.platform === "win32" && selected === "claude"
        ? "For Single model, install native Claude Code and Git Bash. Run .\\Install-ARF.cmd --register in the extracted folder and reopen ARF."
        : selected === "codex" && ["win32", "darwin"].includes(data.platform)
          ? "Install and sign in to the native Codex CLI on this computer, then reopen ARF." : "";
      desktopHint.hidden = !desktopHint.textContent;
      if (!selected) {
        pick.replaceChildren(h("option", { value: "" }, "Choose an assistant first"));
        catalogStatus.textContent = "No assistant or model is selected. You can change this later.";
        return;
      }
      pick.replaceChildren(h("option", { value: "" }, "Loading models…"));
      said2.textContent = "";
      name.className = "hidden";
      setupPanel.className = "hidden";
      catalogStatus.textContent = "Reading the model list from " + ASSISTANT[selected] + "…";
      try {
        const catalog = await api("/api/models?" + new URLSearchParams({ assistant: selected, refresh: force ? "1" : "0" }));
        if (request !== loading) return;
        local.show(catalog);
        const options = catalog.options.map(([value, label]) => h("option", { value }, label));
        if (!isLocal(selected) && catalog.model && !catalog.options.some(([value]) => value === catalog.model)) {
          options.push(h("option", { value: catalog.model }, "Saved model · " + catalog.model));
        }
        if (selected === "claude") options.push(h("option", { value: custom }, "Enter another Claude Code model"));
        if (firstSetup) options.unshift(h("option", { value: choose, disabled: "" }, "Choose a model"));
        pick.replaceChildren(...options);
        if (firstSetup) pick.value = choose;
        else if (!isLocal(selected) || catalog.model) pick.value = catalog.model;
        catalogStatus.textContent = catalog.issue || "Models supplied by " + ASSISTANT[selected] + ".";
        saveAssistant.disabled = firstSetup || (isLocal(selected) && (!catalog.live || !pick.value));
        pick.dataset.available = String(catalog.available);
        if (catalog.can_setup && !catalog.live) {
          setupPanel.className = "";
          setupCodex.disabled = false;
          const status = await api("/api/codex/setup");
          followSetup(status, request).catch((error) => {
            if (request !== loading) return;
            setupStatus.textContent = error.message;
            setupCodex.disabled = false;
          });
        }
      } catch (error) {
        if (request === loading) catalogStatus.textContent = error.message;
      } finally {
        if (request === loading) pick.disabled = false;
      }
    }
    host.addEventListener("change", () => loadModels());
    pick.addEventListener("change", () => {
      name.className = pick.value === custom ? "" : "hidden";
      saveAssistant.disabled = pick.value === choose || (firstSetup && pick.dataset.available !== "true") || (isLocal(host.value) && !pick.value);
      said2.textContent = "";
    });
    const skillSettings = await api("/api/skills");
    if (view.tab !== "settings" || view.locked) return;
    show(
      h("h2", null, "Settings"),
      h("div", { class: "card" },
        h("label", { for: "studies-dir" }, "The folder where new studies are saved"),
        folder,
        h("div", { class: "row" }, h("button", { class: "go", id: "save-settings", onclick: async () => {
          try {
            const saved = await api("/api/settings", { studies_dir: folder.value });
            folder.value = saved.studies_dir;
            said.className = "done";
            said.textContent = "Saved. New studies go to this folder. Studies you already have stay where they are.";
          } catch (error) {
            said.className = "error";
            said.textContent = error.message;
          }
        } }, "Save")),
        said),
      h("div", { class: "card", id: "model-card" },
        h("h3", null, "Research assistant and model"),
        intro,
        h("p", { class: "small quiet" }, "If Hybrid is enabled for new studies, save Single model under Model assignment before changing the primary."),
        h("div", { class: "sayrow" },
          h("label", { for: "assistant-pick" }, "Research assistant"), host),
        h("div", { class: "sayrow" },
          h("label", { for: "model-pick" }, "Available models"), pick, name),
        local.box, desktopHint, catalogStatus,
        setupPanel,
        h("div", { class: "row" }, saveAssistant, refresh),
        said2, ready),
      h("div", { class: "card", id: "routing-card" },
        h("h3", null, "Model assignment"),
        h("p", null, "Use one model throughout a new study or choose Hybrid to assign specialists and independent reviewers. Save your primary assistant above first."),
        h("button", { id: "global-routing", onclick: () => routingDialog(null) }, "Configure model assignment")),
      h("div", { class: "card" },
        h("h3", null, "The skill library"),
        h("p", null, data.settings.skills_updates === "auto"
          ? "It keeps itself up to date. A skill that changed is marked for the team, and a skill that tells the team to work without you is held back."
          : "Automatic updates are off. The library stays as it is until you update it under Check my setup."),
        h("div", { class: "row" }, h("button", { id: "toggle-updates", onclick: async () => {
          try {
            await api("/api/settings", { skills_updates: data.settings.skills_updates === "auto" ? "manual" : "auto" });
            render();
          } catch (error) {
            said.className = "error";
            said.textContent = error.message;
          }
        } }, data.settings.skills_updates === "auto" ? "Turn automatic updates off" : "Turn automatic updates on"))),
      skillCatalogCard(skillSettings.catalog),
      librariesCard(skillSettings.libraries),
      data.removed.length ? h("div", { class: "card", id: "removed" },
        h("h3", null, "Studies you took off the list"),
        h("p", { class: "quiet" }, "Their folders are still on your computer. Nothing was deleted."),
        data.removed.map((study) => h("div", { class: "item" },
          h("div", null, study.folder),
          h("div", { class: "quiet small" }, study.path),
          h("button", { onclick: async () => {
            try {
              await api("/api/restore-study", { path: study.path });
              render();
            } catch (error) {
              said.className = "error";
              said.textContent = error.message;
            }
          } }, "Put it back on my list")))) : null,
      h("p", { class: "quiet" }, "Research Framework " + data.version + ".")
    );
    if (firstSetup) {
      const card = document.getElementById("model-card");
      card.parentNode.insertBefore(card, card.previousElementSibling);
    }
    loadModels();
  }

  function skillCatalogCard(catalog) {
    const note = h("p", { class: "quiet", role: "status" }, view.skillNote || "");
    view.skillNote = "";
    const change = (url, payload, message) => async (event) => {
      const button = event.currentTarget;
      button.disabled = true;
      note.className = "quiet";
      note.textContent = "Updating…";
      try {
        await api(url, payload);
        view.skillNote = message;
        render();
      } catch (error) {
        button.disabled = false;
        note.className = "error";
        note.textContent = error.message;
      }
    };
    const action = (item, id, label, message) => h("button", {
      onclick: change("/api/skills/choose", { id: item.id, action: id }, message),
    }, label);
    return h("section", { class: "card", id: "research-skills" },
      h("h3", null, "Research skills"),
      h("p", null, "Choose a skill to make its guidance available to your team. You can download a copy first or install just the skill you want."),
      note,
      catalog.skills.map((item) => h("div", { class: "item", "data-skill": item.id },
        h("div", null, h("strong", null, item.title), " · ", item.origin.title),
        h("p", null, item.description),
        h("p", { class: "quiet small" }, item.origin.licence + " · " +
          (!item.on ? "Source switched off" : item.selected ? "Available to the team" : item.cached ? "Downloaded" : "Available to download")),
        item.on ? h("div", { class: "row" },
          !item.cached ? action(item, "download", "Download text", "The reviewed text is ready.") : null,
          item.selected ? action(item, "off", "Turn off skill", "The skill is off.")
            : action(item, "install", "Install skill", "The skill is available to the team.")) : null)),
      h("details", { id: "skill-source-list" },
        h("summary", null, "Skill sources"),
        catalog.sources.map((source) => h("div", { class: "item" },
          h("a", { href: source.url, target: "_blank", rel: "noopener noreferrer" }, source.title),
          source.kind === "github" ? h("div", { class: "row" }, h("button", {
            onclick: change("/api/skills/source", { id: source.id, on: !source.on },
              source.on ? "The source is off." : "The source is on."),
          }, source.on ? "Switch source off" : "Switch source on")) : h("p", { class: "quiet small" }, source.note)))));
  }

  // The further skill libraries: one row each, with its licence in plain words and one button.
  // A library whose licence limits the use is switched on in two steps, so that the limit is read first.
  const count = (n, word) => n + " " + word + (n === 1 ? "" : "s");

  function librariesCard(libs) {
    const said = h("p", { class: "quiet", id: "library-said" }, view.librarySaid || "");
    view.librarySaid = "";
    const flip = async (one, use, button) => {
      button.disabled = true;
      said.className = "quiet";
      said.textContent = use ? "Downloading… this needs the internet." : "";
      try {
        const got = await api("/api/library", { name: one.name, on: use });
        view.libraryAsk = "";
        view.librarySaid = got.done;
        render();
      } catch (error) {
        button.disabled = false;
        said.className = "error";
        said.textContent = error.message;
      }
    };
    return h("div", { class: "card", id: "library-switches" },
      h("h3", null, "Further skill libraries"),
      h("p", { class: "quiet" }, "Each one gives the team more knowledge: research method, statistics, literature, writing, review. The framework takes only the skills it lists from each library, and the team reads them as text. Nothing in a library is run without your yes."),
      libs.map((one) => h("div", { class: "item", "data-library": one.name },
        h("div", null, h("strong", null, one.title), " · ",
          h("span", { class: "state " + (one.on && one.installed ? "ok" : one.on ? "unknown" : "off") },
            one.on && one.installed ? "In use · " + count(one.skills, "skill") : one.on ? "On · not downloaded yet" : "Off")),
        h("div", { class: "quiet small" }, "Licence: " + one.licence + "." + (one.restricted ? " " + one.restricted : " Free for any use.")),
        view.libraryAsk === one.name
          ? h("div", { class: "row" },
              h("span", null, "Switch it on only if your use fits this licence."),
              h("button", { class: "go", onclick: (event) => flip(one, true, event.target) }, "I have read it. Switch it on"),
              h("button", { onclick: () => { view.libraryAsk = ""; render(); } }, "Leave it off"))
          : h("div", { class: "row" }, one.on
              ? [h("button", { onclick: (event) => flip(one, false, event.target) }, "Switch off"),
                 one.installed ? null : h("button", { class: "go", onclick: (event) => flip(one, true, event.target) }, "Download it now")]
              : h("button", { onclick: (event) => {
                  if (one.restricted) { view.libraryAsk = one.name; render(); } else flip(one, true, event.target);
                } }, "Switch on")))),
      said);
  }

  async function render(quietly) {
    drawTabs();
    const tab = view.tab;
    const study = view.study;
    try {
      if (view.locked) locked();
      else if (view.tab === "home") await drawHome();
      else if (view.tab === "study") await drawStudy(quietly === true);
      else if (view.tab === "setup") await drawSetup();
      else if (view.tab === "settings") await drawSettings();
      else if (view.tab === "history") await drawConversationHistory();
      else await drawStudies();
    } catch (error) {
      if (view.locked || (tab === view.tab && study === view.study)) failed(error);
    }
  }

  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k" && !view.locked) {
      event.preventDefault();
      searchStudies();
      return;
    }
    if (dialogEl.className === "hidden") return;
    if (event.key === "Escape") { event.preventDefault(); closeDialog(); return; }
    if (event.key !== "Tab") return;
    const focusable = [...dialogEl.querySelectorAll("button, input, select, textarea, a[href], summary")]
      .filter((element) => !element.disabled && element.getClientRects().length);
    const edge = event.shiftKey ? focusable[0] : focusable.at(-1);
    if (document.activeElement === edge && focusable.length) {
      event.preventDefault();
      (event.shiftKey ? focusable.at(-1) : focusable[0]).focus();
    }
  });
  // While Claude Code works, the study moves. Look again every few seconds, but never redraw while the person is typing or deciding.
  let tick = 0;
  setInterval(() => {
    tick += 1;
    if (view.locked) return;
    const active = document.activeElement ? document.activeElement.tagName : "";
    const typing = dialogEl.className !== "hidden" || active === "INPUT" || active === "TEXTAREA" || String(window.getSelection()).length > 0;
    if (view.tab === "study") refreshTalk();
    if (view.tab === "setup" && view.live && !typing) render();
    else if (!typing && tick % 3 === 0 && (view.tab === "studies" || view.tab === "study")) render(true);
  }, 2000);
  render();
})();
