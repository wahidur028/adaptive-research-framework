/* ARF execution settings. The host supplies the approved inventory, active primary and save callback.
   The host must validate the complete selection and bind writes to the revision shown here. */
(() => {
  "use strict";

  const HOSTS = new Map([["claude", "Claude Code"], ["codex", "Codex"], ["ollama", "Ollama"], ["vllm", "vLLM"]]);
  const TEAMS = {
    "coding-team": "Coding",
    "writing-team": "Writing",
    "research-team": "Research and extraction",
    "architecture-team": "Architecture",
    "experiment-team": "Experiments"
  };
  const FALLBACK = {primary: "Primary fallback", specialist: "Specialist fallback", verification: "Verification fallback"};
  const LIMITS = {study_attempts: "Study attempts", role_attempts: "Attempts per role",
    tool_calls: "Tool calls", wall_seconds: "Time limit (seconds)"};
  const WORKLOADS = {primary: "Primary reasoning", ...TEAMS, verification: "Independent verification"};
  const mounted = new WeakMap();
  let sequence = 0;

  function el(tag, cls, ...contents) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    node.append(...contents);
    return node;
  }

  function button(text, style, click) {
    const node = el("button", style, text);
    node.type = "button";
    node.addEventListener("click", click);
    return node;
  }

  function option(value, title) {
    const node = el("option", "", title);
    node.value = value;
    return node;
  }

  const pair = ({host, model}) => ({host, model});
  const key = item => JSON.stringify([item.host, item.model]);
  const label = item => (HOSTS.get(item.host) || item.host) + " · " + (item.model || "Host default");
  const identity = item => String(item.model || "").trim().toLowerCase().replace(/:latest$/, "");

  function eligible(item) {
    return item && HOSTS.has(item.host) && typeof item.model === "string"
      && item.model.length <= 240 && !/^[-]|[\s\p{C}]/u.test(item.model)
      && !["", "auto", "default", "inherit", "latest"].includes(identity(item))
      && !item.disabled && !item.embedding && item.tools !== false && (!item.kind || item.kind === "chat")
      && !/(?:^|[\W_])embed(?:ding|dings)?(?:$|[\W_])/i.test(item.model)
      && (item.mode === "tools" || (!item.mode && ["claude", "codex"].includes(item.host)));
  }

  function mount(container, options) {
    const {scope, primary, choices = [], value = {mode: "single"}, groups = {}, onSave} = options;
    if (!["study", "global"].includes(scope) || !["single", "hybrid"].includes(value.mode)
        || typeof onSave !== "function") {
      throw new TypeError("Provide the settings scope, execution mode and save handler.");
    }
    const teams = Object.entries(TEAMS).map(([id, title]) => [id, groups[id] || title]);
    if (Object.keys(value.overrides || {}).some(id => !Object.hasOwn(TEAMS, id))) {
      throw new TypeError("Unknown specialist assignment. Refresh the settings before changing modes.");
    }
    if ((value.mode === "single" && Object.keys(value).length !== 1)
        || Object.keys(value).some(key => !["mode", "overrides", "specialist", "verification", "second_verifier", "automation"].includes(key))) {
      throw new TypeError("Unsupported assignment fields. Refresh before editing.");
    }
    const savedAuto = value.automation || {};
    const savedTargets = [value.specialist, value.verification, value.second_verifier, savedAuto.adjudicator,
      ...Object.values(value.overrides || {}), ...Object.values(savedAuto.fallback || {})];
    if ([value.automation, value.overrides, savedAuto.limits, savedAuto.fallback].some(item =>
          item !== undefined && (!item || typeof item !== "object" || Array.isArray(item)))
        || savedTargets.some(item => item !== undefined && (!item || !item.host || !item.model
          || Object.keys(item).some(key => !["host", "model"].includes(key))))
        || [savedAuto.automatic, savedAuto.panel].some(flag => flag !== undefined && typeof flag !== "boolean")
        || Object.keys(savedAuto).some(key => !["automatic", "fallback", "panel", "adjudicator", "limits"].includes(key))
        || Object.keys(savedAuto.fallback || {}).some(key => !Object.hasOwn(FALLBACK, key))
        || Object.keys(savedAuto.limits || {}).some(key => !Object.hasOwn(LIMITS, key))
        || (savedAuto.adjudicator && !savedAuto.panel)) {
      throw new TypeError("Unsupported Hybrid settings. Refresh before editing.");
    }
    const inventory = new Map(choices.filter(eligible).map(c => [key(c), pair(c)]));
    const active = primary && {...primary};
    const primaryText = active?.host ? label(active) : "No selection";
    const prefix = "arf-routing-" + (++sequence) + "-";
    const home = scope === "global" ? "New studies" : "This study";
    const scopeText = scope === "global"
      ? "These defaults apply to new studies. Existing studies keep their settings."
      : "Changes apply to this study only. Your default for new studies stays the same.";
    let mode = value.mode;
    let savedMode = value.mode;
    let saving = false;
    let testing = false;
    let alive = true;
    let pending = null;

    const root = el("section", "arf-routing");
    const heading = el("h2", "", "Model assignment");
    heading.id = prefix + "heading";
    root.setAttribute("aria-labelledby", heading.id);
    const scopeLine = el("p", "ar-hint", scopeText);
    const status = el("p", "ar-status");
    status.setAttribute("role", "status");
    const error = el("p", "ar-error");
    error.setAttribute("role", "alert");
    error.id = prefix + "error";
    root.append(el("div", "ar-head", heading, el("span", "ar-scope", home)), scopeLine);

    const edit = el("div", "ar-edit");
    const radios = el("fieldset", "ar-mode", el("legend", "ar-sr", "Execution mode"));
    const modeInputs = new Map();
    for (const [id, title] of [["single", "Single model"], ["hybrid", "Hybrid"]]) {
      const input = el("input");
      input.type = "radio";
      input.name = prefix + "mode";
      input.value = id;
      input.checked = id === mode;
      input.addEventListener("change", () => {
        if (!input.checked) return;
        mode = id;
        changed();
        showMode();
      });
      modeInputs.set(id, input);
      radios.append(el("label", "", input, el("span", "", title)));
    }
    const primaryHint = el("p", "ar-hint");
    const primaryBlock = el("div", "ar-primary",
      el("div", "ar-line", el("strong", "", "Primary model"), el("span", "ar-current", primaryText)),
      primaryHint);
    const hybrid = el("div", "ar-hybrid");
    const fields = new Map();
    const customCount = el("span", "ar-count");
    const custom = el("details", "ar-more ar-overrides", el("summary", "", "Team overrides ", customCount));
    let issuesVisible = false;

    function field(id, title, placeholder, current) {
      const select = el("select");
      select.id = prefix + id;
      select.append(option("", placeholder));
      for (const [k, item] of inventory) select.append(option(k, label(item)));
      if (current) {
        const saved = key(current);
        if (!inventory.has(saved)) {
          const missing = option(saved, "Unavailable · " + label(current));
          missing.disabled = true;
          select.append(missing);
          select.dataset.missing = saved;
        }
        select.value = saved;
      }
      const name = el("label", "", title);
      name.htmlFor = select.id;
      const hint = el("p", "ar-field-hint");
      hint.id = select.id + "-note";
      select.setAttribute("aria-describedby", hint.id);
      const line = el("div", "ar-field", name, select, hint);
      fields.set(id, {select, hint, title});
      select.addEventListener("change", changed);
      return line;
    }
    const specialists = field("specialist", "Specialist model", "Choose a model", value.specialist);
    for (const [id, title] of teams) custom.append(field(id, title, "Use specialist model", value.overrides?.[id]));
    custom.open = !!Object.keys(value.overrides || {}).length;
    const verifier = field("verification", "Independent verification", "Choose a different model", value.verification);
    const second = field("second_verifier", "Second verifier (optional)", "Hold for review", value.second_verifier);
    function toggle(title, initial) {
      const control = el("input");
      control.type = "checkbox";
      control.checked = initial === true;
      control.addEventListener("change", changed);
      return {control, row: el("label", "ar-consent ar-toggle", control, title)};
    }

    function drawer(title, contents, enabled) {
      const node = el("details", "ar-more ar-drawer",
        el("summary", "", title, el("span", "ar-count")), ...contents);
      node.open = enabled;
      return node;
    }

    const dual = toggle("Require two independent reviews", savedAuto.panel);
    const arbitration = field("adjudicator", "Adjudicator (optional)", "Hold on disagreement", savedAuto.adjudicator);
    const panel = drawer("Review disagreements", [
      dual.row,
      el("p", "ar-hint", "The first two reviewers check the same evidence separately. If they disagree, a third model can decide. Without one, the decision stays on hold."),
      arbitration
    ], Boolean(savedAuto.panel));

    const fallbacks = drawer("Fallback models", [
      el("p", "ar-hint", "Leave a role blank to pause when its model is unavailable. Selecting a backup authorizes that provider to resume from the task handoff."),
      ...Object.entries(FALLBACK).map(([id, title]) =>
        field("backup-" + id, title, "Pause and ask", savedAuto.fallback?.[id]))
    ], Boolean(Object.keys(savedAuto.fallback || {}).length));

    const limitFields = new Map();
    function limit(id, title) {
      const input = el("input");
      input.type = "text";
      input.inputMode = "numeric";
      input.id = prefix + "limit-" + id;
      input.placeholder = "No extra limit";
      input.value = String(savedAuto.limits?.[id] ?? "");
      const hint = el("p", "ar-field-hint");
      hint.id = input.id + "-hint";
      input.setAttribute("aria-describedby", hint.id);
      const name = el("label", "", title);
      name.htmlFor = input.id;
      input.addEventListener("input", changed);
      limitFields.set(id, {input, hint});
      return el("div", "ar-field", name, input, hint);
    }
    const limits = drawer("Resource limits", [
      el("p", "ar-hint", "Attempts and tool calls accumulate across this study. The time limit applies to each attempt. Enter whole numbers or leave blank to keep existing study controls."),
      ...Object.entries(LIMITS).map(([id, title]) => limit(id, title))
    ], Boolean(Object.keys(savedAuto.limits || {}).length));

    const automatic = toggle("Select specialists by benchmark results", savedAuto.automatic);
    const candidates = el("p", "ar-hint");
    const picking = drawer("Specialist selection and benchmarks", [
      automatic.row,
      el("p", "ar-hint", "Select the highest-scoring approved specialist with a passing test for this task and available budget. If none qualify, work pauses. Scores measure a short synthetic test."),
      candidates
    ], Boolean(savedAuto.automatic));
    const scores = el("div", "ar-scores");
    const entries = new Map();
    function record(item) {
      if (!item || !inventory.has(key(item)) || !Object.hasOwn(WORKLOADS, item.workload)
          || !Number.isInteger(item.score) || item.score < 0 || item.score > 100
          || typeof item.passed !== "boolean") return false;
      entries.set(JSON.stringify([item.host, item.model, item.workload]), {...item});
      return true;
    }
    for (const item of options.benchmarks || []) record(item);

    function renderScores() {
      scores.replaceChildren();
      if (!entries.size) {
        scores.append(el("p", "ar-hint", "No measured results available."));
        return;
      }
      const list = el("ul");
      for (const item of entries.values()) {
        const expired = item.expires_at != null && item.expires_at * 1000 <= Date.now();
        const verdict = expired ? "Expired" : item.passed ? "Passed" : "Failed";
        const identity = el("div", "", label(item), el("p", "ar-hint", WORKLOADS[item.workload]));
        const result = el("div", "ar-metric", item.score + "/100", el("p", "ar-hint", verdict));
        list.append(el("li", "", identity, result));
      }
      scores.append(list);
    }
    renderScores();
    picking.append(scores);
    let resetProbe = () => {};
    if (typeof options.onBenchmark === "function") {
      const model = el("select", "", option("", "Choose a model"));
      for (const [k, item] of inventory) model.append(option(k, label(item)));
      const workload = el("select", "", option("", "Choose a task"));
      for (const [id, title] of Object.entries(WORKLOADS)) workload.append(option(id, title));
      function selectLine(title, id, input) {
        input.id = prefix + "probe-" + id;
        const name = el("label", "", title);
        name.htmlFor = input.id;
        return el("div", "ar-field", name, input);
      }
      const permission = el("input");
      permission.type = "checkbox";
      const authorize = el("label", "ar-consent", permission, "I authorize one synthetic test for this model and task. The provider may count it toward my usage.");
      const feedback = el("p", "ar-hint");
      feedback.setAttribute("aria-live", "polite");
      const run = button("Run benchmark", "", probe);
      picking.append(el("div", "ar-probe",
        selectLine("Model to test", "target", model), selectLine("Test workload", "workload", workload),
        authorize, el("div", "ar-actions", run), feedback));
      function lock() {
        permission.disabled = Boolean(options.busy) || testing || !model.value || !workload.value;
        run.disabled = permission.disabled || !permission.checked;
      }
      resetProbe = () => {
        permission.checked = false;
        feedback.textContent = "";
        lock();
      };
      model.addEventListener("change", resetProbe);
      workload.addEventListener("change", resetProbe);
      permission.addEventListener("change", lock);
      lock();

      async function probe() {
        if (!alive || testing || saving || mode !== "hybrid" || run.disabled || pending) return;
        const chosen = inventory.get(model.value);
        const job = workload.value;
        if (!chosen || !job || !permission.checked) return;
        testing = true;
        radios.disabled = model.disabled = workload.disabled = true;
        resetProbe();
        showMode();
        // A failed retry can supersede a prior measurement on the server.
        entries.delete(JSON.stringify([chosen.host, chosen.model, job]));
        renderScores();
        feedback.textContent = "Running one benchmark…";
        try {
          const result = await options.onBenchmark({target: pair(chosen), workload: job});
          if (!alive) return;
          if (!result || key(chosen) !== key(result) || job !== result.workload || !record(result)) {
            throw new Error("The result did not match the requested test. Refresh and check the model.");
          }
          renderScores();
          feedback.textContent = "Benchmark recorded. " + label(chosen) + " · " + result.score + "/100.";
        } catch (err) {
          if (alive) feedback.textContent = err?.message || "Benchmark failed. Check the provider.";
        } finally {
          testing = false;
          if (alive) {
            radios.disabled = model.disabled = workload.disabled = false;
            lock();
            showMode();
          }
        }
      }
    } else {
      picking.append(el("p", "ar-hint", "Running benchmarks requires a connected provider."));
    }

    hybrid.append(
      el("div", "ar-block", specialists, el("p", "ar-hint", "Handles coding, writing, extraction and routine team tasks."), custom),
      el("div", "ar-block", verifier,
        el("p", "ar-hint", "Checks evidence, challenges claims and adjudicates disputes. Choose a model different from the primary and all specialists."),
        second, el("p", "ar-hint", "Checks work by a reviewer. If no independent model is eligible, the check stays on hold.")),
      el("div", "ar-advanced", panel, fallbacks, limits, picking),
      el("p", "ar-hint", "Only approved models with research tools are eligible. Changes take effect after confirmation.")
    );

    function selected(id) {
      const val = fields.get(id).select.value;
      return val ? inventory.get(val) || null : null;
    }

    function getValue() {
      if (mode === "single") return {mode};
      const overrides = {};
      for (const [id] of teams) if (selected(id)) overrides[id] = pair(selected(id));
      const next = {mode, specialist: selected("specialist") && pair(selected("specialist")),
        verification: selected("verification") && pair(selected("verification"))};
      if (Object.keys(overrides).length) next.overrides = overrides;
      if (selected("second_verifier")) next.second_verifier = pair(selected("second_verifier"));
      const automation = {};
      const fallback = {};
      for (const id of Object.keys(FALLBACK)) {
        const target = selected("backup-" + id);
        if (target) fallback[id] = pair(target);
      }
      if (Object.keys(fallback).length) automation.fallback = fallback;
      if (automatic.control.checked) automation.automatic = true;
      if (dual.control.checked) {
        automation.panel = true;
        if (selected("adjudicator")) automation.adjudicator = pair(selected("adjudicator"));
      }
      const budgets = {};
      for (const [id, {input}] of limitFields) {
        if (input.value.trim()) budgets[id] = Number(input.value.trim());
      }
      if (Object.keys(budgets).length) automation.limits = budgets;
      if (Object.keys(automation).length) next.automation = automation;
      return next;
    }

    function showMode() {
      hybrid.hidden = mode === "single";
      if (!active?.host) {
        primaryHint.textContent = "Choose an assistant and model first.";
      } else if (mode === "single") {
        primaryHint.textContent = active.mode === "chat"
          ? "Chat only can discuss work. Choose research tools to run team tasks."
          : "The Research Lead, all teams and reviewers use this selection. Each role keeps its own permissions.";
      } else {
        primaryHint.textContent = eligible(active)
          ? "The Research Lead uses this model for planning, reasoning and complex research."
          : active.mode === "chat" || !active.model
            ? "Choose a named primary model with research tools before using Hybrid."
            : "Approve the primary model for research tools before using Hybrid.";
      }
      if (options.busy) primaryHint.textContent = "A turn is active. Wait for it to finish, then refresh before changing models.";
      review.disabled = testing || Boolean(options.busy) || !active?.host || (mode === "hybrid" && !eligible(active));
    }

    function validate(focus = false) {
      if (mode !== "hybrid") return true;
      const pool = [selected("specialist"), ...teams.map(([id]) => selected(id)), selected("backup-specialist")].filter(Boolean);
      const production = [active, ...pool, selected("backup-primary")].filter(Boolean);
      const reviews = [selected("verification"), selected("second_verifier"), selected("backup-verification")].filter(Boolean);
      const fullPanel = dual.control.checked;
      arbitration.hidden = !fullPanel;
      const secondLabel = second.querySelector("label");
      secondLabel.textContent = fullPanel ? "Second verifier (required)" : "Second verifier (optional)";
      candidates.textContent = automatic.control.checked && pool.length
        ? "Candidate models · " + [...new Set(pool.map(label))].join(", ") : "";
      const joined = ids => ids.filter(id => fields.get(id).select.value).length;
      const summaries = [
        [panel, fullPanel ? "Two reviewers" : "One reviewer"],
        [fallbacks, joined(Object.keys(FALLBACK).map(id => "backup-" + id)) + " configured"],
        [limits, [...limitFields.values()].filter(({input}) => input.value.trim()).length + " set"],
        [picking, automatic.control.checked ? "Automatic" : "Assigned"]
      ];
      for (const [drawer, note] of summaries) drawer.querySelector(".ar-count").textContent = note;
      const verifier = selected("verification");
      let invalid = null;
      let overrides = 0;
      for (const [id, {select, hint}] of fields) {
        const item = selected(id);
        if (Object.hasOwn(TEAMS, id) && select.value) overrides++;
        let message = "";
        const backup = id.startsWith("backup-") ? id.slice(7) : "";
        const original = backup === "primary" ? active : backup ? selected(backup) : null;
        if (id === "adjudicator" && !fullPanel) {
          hint.textContent = "";
          select.removeAttribute("aria-invalid");
          continue;
        }
        if (select.value && !item) {
          message = "This selection is unavailable. Choose again to continue.";
        } else if (!item && issuesVisible && ["specialist", "verification"].includes(id)) {
          message = "Choose an approved model.";
        } else if (!item && id === "second_verifier" && fullPanel && issuesVisible) {
          message = "Choose a second independent reviewer or turn off dual review.";
        } else if (item && original && key(item) === key(original)) {
          message = "Choose another model for fallback or leave this field blank.";
        } else if (item && (id === "verification" || id === "backup-verification" ||
                   (fullPanel && id === "second_verifier")) && production.some(p => identity(p) === identity(item))) {
          message = "Verification needs a different model, even on another provider.";
        } else if (item && id === "backup-verification" && (verifier && identity(verifier) === identity(item)
              || fullPanel && selected("second_verifier") && identity(selected("second_verifier")) === identity(item))) {
          message = "Choose a different verification fallback.";
        } else if (item && id === "adjudicator" && [...production, ...reviews].some(p => identity(p) === identity(item))) {
          message = "The adjudicator must differ from the producers and both reviewers.";
        } else if (item && id === "second_verifier" && verifier && identity(verifier) === identity(item)) {
          message = "The second verifier must differ from the first.";
        }
        hint.textContent = message;
        if (message) {
          select.setAttribute("aria-invalid", "true");
          const section = select.closest("details");
          if (section) section.open = true;
          invalid ||= select;
        } else {
          select.removeAttribute("aria-invalid");
        }
      }
      for (const {input, hint} of limitFields.values()) {
        const digits = input.value.trim();
        const bad = digits && (!/^[1-9]\d*$/.test(digits) || Number(digits) > 1000000);
        hint.textContent = bad ? "Use a whole number from 1 to 1,000,000 or leave this field blank." : "";
        if (bad) {
          input.setAttribute("aria-invalid", "true");
          limits.open = true;
          invalid ||= input;
        } else input.removeAttribute("aria-invalid");
      }
      customCount.textContent = overrides ? "(" + overrides + ")" : "";
      if (invalid && focus) invalid.focus();
      return !invalid;
    }

    function changed() {
      status.textContent = "";
      error.textContent = "";
      confirm.checked = false;
      pending = null;
      resetProbe();
      validate();
    }

    const review = button("Review changes", "ar-go", preview);
    edit.append(radios, primaryBlock, hybrid, el("div", "ar-actions", review));
    const summary = el("div", "ar-summary");
    const title = el("h3", "", "Review model assignment");
    title.tabIndex = -1;
    const assignments = el("dl");
    const notice = el("p", "ar-hint");
    const confirm = el("input");
    confirm.type = "checkbox";
    const consent = el("label", "ar-consent", confirm, "I authorize the listed providers to process the study material required for their assignments.");
    const save = button("Confirm and save", "ar-go", commit);
    const back = button("Back to settings", "ar-back", () => {
      summary.hidden = true;
      edit.hidden = false;
      changed();
      review.focus();
    });
    confirm.addEventListener("change", () => { save.disabled = !confirm.checked; });
    summary.hidden = true;
    summary.append(title, assignments, notice, consent, el("div", "ar-actions", back, save));
    root.append(edit, summary, error, status);

    function preview() {
      issuesVisible = true;
      if (review.disabled || !validate(true)) return;
      resetProbe();
      pending = getValue();
      assignments.replaceChildren();
      function row(name, selection) {
        assignments.append(el("dt", "", name), el("dd", "", selection));
      }
      row("Execution mode", mode === "hybrid" ? "Hybrid" : "Single model");
      row("Primary model", primaryText);
      if (mode === "hybrid") {
        row("Specialist model", label(pending.specialist));
        for (const [id, choice] of Object.entries(pending.overrides || {})) row(fields.get(id).title, label(choice));
        row("Independent verification", label(pending.verification));
        row("Second verifier", pending.second_verifier ? label(pending.second_verifier) : "Hold for review");
        const advanced = pending.automation || {};
        if (advanced.panel) {
          row("Review rule", "Two independent opinions");
          row("Disagreement", advanced.adjudicator ? label(advanced.adjudicator) : "Pause and ask");
        }
        for (const [id, item] of Object.entries(advanced.fallback || {})) row(FALLBACK[id], label(item));
        if (advanced.automatic) {
          row("Specialist selection", "Automatic among the listed specialist models with passing benchmarks, subject to budget.");
        }
        for (const [id, n] of Object.entries(advanced.limits || {})) row(LIMITS[id], String(n));
        notice.textContent = "Each role keeps its permissions. Selected providers may receive prompts, files and evidence for their assigned tasks.";
        if (advanced.automatic && advanced.fallback?.specialist) {
          notice.textContent += " Automatic selection also includes the specialist fallback.";
        }
      } else {
        notice.textContent = savedMode === "hybrid"
          ? "Saving Single model removes the separate specialist and reviewer assignments for this scope."
          : "All supported roles use the primary selection.";
      }
      if (scope === "study") notice.textContent += " A change starts a fresh session from the handoff.";
      consent.hidden = mode !== "hybrid";
      confirm.checked = false;
      save.disabled = mode === "hybrid";
      edit.hidden = true;
      summary.hidden = false;
      title.focus();
    }

    async function commit() {
      if (!alive || saving || !pending || save.disabled || (pending.mode === "hybrid" && !confirm.checked)) return;
      const candidate = pending;
      saving = true;
      save.disabled = back.disabled = confirm.disabled = true;
      root.setAttribute("aria-busy", "true");
      error.textContent = "";
      status.textContent = "Saving model assignment…";
      try {
        await onSave(candidate, candidate.mode === "hybrid" && confirm.checked);
        if (!alive) return;
        savedMode = candidate.mode;
        if (savedMode === "single") {
          for (const {select} of fields.values()) select.value = "";
          for (const {input} of limitFields.values()) input.value = "";
          resetProbe();
          dual.control.checked = automatic.control.checked = false;
          for (const section of [custom, panel, fallbacks, limits, picking]) section.open = false;
        }
        if (!candidate.automation?.panel) fields.get("adjudicator").select.value = "";
        issuesVisible = false;
        pending = null;
        edit.hidden = false;
        summary.hidden = true;
        status.textContent = "Model assignment saved.";
        modeInputs.get(mode).focus();
      } catch (err) {
        if (!alive) return;
        status.textContent = "";
        error.textContent = err?.message || "Could not save. Check the settings and try again.";
        confirm.checked = false;
      } finally {
        saving = false;
        if (alive) {
          root.removeAttribute("aria-busy");
          back.disabled = confirm.disabled = false;
          save.disabled = mode === "hybrid" && !confirm.checked;
        }
      }
    }

    function destroy() {
      alive = false;
      if (mounted.get(container) === destroy) mounted.delete(container);
      root.remove();
    }
    mounted.get(container)?.();
    mounted.set(container, destroy);
    container.replaceChildren(root);
    showMode();
    validate();
    return {destroy, getValue};
  }

  window.ARFRouting = Object.freeze({mount});
})();
