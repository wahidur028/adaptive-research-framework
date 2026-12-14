// Drives the Research Framework page in a real, headless Chrome and prints what a person would see.
// Usage: node drive.mjs LOGIN_URL SHOTS_DIR      (needs Node 22 or later and Chrome)
import { spawn } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const [loginUrl, shots] = process.argv.slice(2);
const chrome = spawn(process.env.CHROME || "google-chrome", [
  "--headless=new", "--no-sandbox", "--disable-gpu", "--remote-debugging-port=0", "--window-size=1360,1000",
  `--user-data-dir=${mkdtempSync(join(tmpdir(), "arf-chrome-"))}`, "about:blank",
]);
const wsUrl = await new Promise((resolve, reject) => {
  let seen = "";
  chrome.stderr.on("data", (chunk) => {
    seen += chunk;
    const found = seen.match(/DevTools listening on (ws:\/\/\S+)/);
    if (found) resolve(found[1]);
  });
  setTimeout(() => reject(new Error("Chrome did not start: " + seen.slice(-400))), 20000);
});
const ws = new WebSocket(wsUrl);
await new Promise((resolve) => ws.addEventListener("open", resolve));
let nextId = 0;
const waitingFor = new Map();
ws.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  if (message.id && waitingFor.has(message.id)) {
    const [resolve, reject] = waitingFor.get(message.id);
    waitingFor.delete(message.id);
    message.error ? reject(new Error(JSON.stringify(message.error))) : resolve(message.result);
  }
});
const send = (method, params = {}, sessionId) => new Promise((resolve, reject) => {
  const id = ++nextId;
  waitingFor.set(id, [resolve, reject]);
  ws.send(JSON.stringify({ id, method, params, sessionId }));
});
const { targetId } = await send("Target.createTarget", { url: loginUrl });
const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
const js = async (expression) => {
  const out = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true }, sessionId);
  if (out.exceptionDetails) throw new Error(out.exceptionDetails.text + " in " + expression);
  return out.result.value;
};
const until = async (expression, what) => {
  for (let i = 0; i < 600; i++) {
    if (await js(`Boolean(${expression})`)) return;
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw new Error("never saw: " + what + "\n" + (await js("document.body.innerText")));
};
const click = (selector) => js(`document.querySelector(${JSON.stringify(selector)}).click()`);
const clickText = (text) => js(`[...document.querySelectorAll("button")].find((b) => b.textContent.includes(${JSON.stringify(text)})).click()`);
const folderCard = (folder) => `[...document.querySelectorAll('.card.study')].find((c) => c.textContent.includes(${JSON.stringify("Folder: " + folder + " ·")}))`;
const text = () => js("document.getElementById('main').innerText");
const shot = async (name) => {
  const { data } = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true }, sessionId);
  writeFileSync(join(shots, name), Buffer.from(data, "base64"));
};
const monochrome = () => js(String.raw`(() => {
  for (const el of document.querySelectorAll("body, main, aside, nav, button, a, input, textarea, #dialog, #dialog *")) {
    if (!el.getClientRects().length) continue;
    const style = getComputedStyle(el);
    for (const key of ["color", "backgroundColor", "borderTopColor", "outlineColor", "boxShadow"]) {
      for (const [, r, g, b] of style[key].matchAll(/rgba?\((\d+), (\d+), (\d+)/g)) {
        if (r !== g || g !== b) return false;
      }
    }
  }
  return true;
})()`);
const out = {};
try {
  await until("document.getElementById('home-title') && document.getElementById('new-name')", "Home opens with the new study form");
  out.homeIsDefault = await js("document.getElementById('workspace-home').getAttribute('aria-current') === 'page' && !document.querySelector('#tabs [aria-current]')");
  await shot("0-home.png");
  await click("#search-studies");
  await until("document.querySelector('#dialog .study-shortcut')", "the quick search results");
  await js("document.getElementById('study-search').value='study decisions'; document.getElementById('study-search').dispatchEvent(new Event('input'))");
  out.searchWorks = await js("document.activeElement.id === 'study-search' && document.querySelectorAll('#dialog .study-shortcut').length === 1");
  await click("#dialog [aria-label='Close search']");
  await clickText("My studies");
  await until("document.querySelector('button.open')", "the list of studies");
  out.myStudiesShowsRecords = await js("!document.getElementById('new-name') && !!document.getElementById('go-to-new-study')");
  out.studies = await text();
  await shot("1-studies.png");
  await js(`${folderCard("demo")}.querySelector('button.open').click()`);
  await until("document.getElementById('next')", "the study page with its next step");
  out.nextStep = await js("document.getElementById('next').innerText");
  out.nextIsUnderTalk = await js("document.getElementById('talk').nextElementSibling.id === 'next'");
  out.neutralLight = await monochrome();
  await click("#toggle-details");
  out.focusMode = await js("document.getElementById('study-details').hidden && document.querySelector('.desk').classList.contains('focus-mode')");
  await click("#toggle-details");
  out.focusMode = out.focusMode && await js("!document.getElementById('study-details').hidden");
  await js("document.getElementById('say').value='Unsent test'; document.getElementById('say').dispatchEvent(new Event('input'))");
  await clickText("My studies");
  await until(folderCard("demo"), "saved studies while writing");
  await js(`${folderCard("demo")}.querySelector('button.open').click()`);
  await until("document.getElementById('say')", "the study with the unsent draft");
  out.draftRestored = await js("document.getElementById('say').value === 'Unsent test'");
  await js("document.getElementById('say').value=''; document.getElementById('say').dispatchEvent(new Event('input'))");
  await click("#panel-findings");
  await until("document.querySelector('#panel-findings[aria-expanded=true]')", "the reviewers' findings, opened");
  out.study = await text();
  out.titleAfterHostileText = await js("document.title");
  out.scriptsInMain = await js("document.querySelectorAll('#main script').length");
  await shot("2-study.png");
  out.nextBox = await js("document.getElementById('next').innerText");
  await clickText("Say yes to the plan");
  await until("document.getElementById('preview')", "what the decision does, with the plan to read");
  out.confirmBox = await js("document.getElementById('dialog').innerText");
  out.preview = await js("document.getElementById('preview').innerText");
  await shot("3-preview.png");
  await click("#say-yes");
  await until("document.querySelector('#main p.done')", "the note after the decision");
  out.afterYes = await text();
  await click("#panel-more");
  await until("document.querySelector('#panel-more[aria-expanded=true]')", "the other things, opened");
  await clickText("Tell the team something");
  await until("document.getElementById('f-text')", "the instruction box");
  await click("#continue");
  await until("document.querySelector('#dialog .error').textContent", "the message for an empty answer");
  out.emptyAnswer = await js("document.querySelector('#dialog .error').textContent");
  await js("document.getElementById('f-text').value = 'use 500 trials'");
  await click("#continue");
  await until("document.getElementById('preview')", "the preview of the instruction");
  await click("#say-yes");
  await until("document.querySelector('#main p.done')", "the note after the instruction");
  await js("(() => { const t = document.getElementById('say'); t.value = 'Is sleep good for memory?'; t.dispatchEvent(new Event('input')); })()");
  await click("#send");
  await until("document.querySelector('#talk .msg.lead')", "the answer of the research lead");
  await until("!document.getElementById('working')", "the end of the session");
  out.talk = await js("document.getElementById('talk').innerText");
  // The line "The team is working" leaves the conversation first; the box under it is drawn again a moment later.
  // So wait for the button itself, not for the instant after the line went. (Until 0.7.0 this looked at once and failed now and then.)
  try { await until("document.getElementById('go-on')", "the button to go on, after the session ended"); } catch (error) { /* the test reports what the page showed */ }
  out.goOnBox = await js("JSON.stringify({working: Boolean(document.getElementById('working')), lead: document.querySelectorAll('#talk .msg.lead').length, next: document.getElementById('next') ? document.getElementById('next').innerText : null})");
  out.goOn = await js("Boolean(document.getElementById('go-on')) && document.getElementById('talk').nextElementSibling.id === 'next'");
  out.modelChip = await js("document.getElementById('model').textContent");
  await click("#send");  // an empty box: nothing is sent, and no message stays on the page
  await new Promise((resolve) => setTimeout(resolve, 400));
  out.emptySend = await js("document.querySelector('.composer .error').textContent");
  await shot("5-talk.png");
  await clickText("Tell the team something");  // a decision after the conversation exists: the lead must hear of it
  await until("document.getElementById('f-text')", "the instruction box, a second time");
  await js("document.getElementById('f-text').value = 'seed 7'");
  await click("#continue");
  await until("document.getElementById('preview')", "the preview of the second instruction");
  await click("#say-yes");
  await until("document.getElementById('talk').innerText.includes('(resumed') && document.getElementById('talk').innerText.includes('The team has your instruction.') && !document.getElementById('working')", "the lead's answer to the decision");
  out.talkAfterYes = await js("document.getElementById('talk').innerText");
  await click("#panel-report");
  await until("document.getElementById('report')", "the report");
  out.report = await js("document.getElementById('report').innerText");
  await clickText("Check my setup");
  await until("document.getElementById('run-checks')", "the setup page");
  await click("#run-checks");
  await until("document.querySelector('#checks .state')", "the check results");
  out.checks = await js("[...document.querySelectorAll('#checks .item')].map((e) => e.innerText)");
  await shot("4-setup.png");
  await click("#run-live");
  await until("document.getElementById('live-text')", "the end of the live test");
  out.live = await js("document.getElementById('live-text').innerText");
  await shot("6-live.png");
  await click("#workspace-home");
  await until("document.getElementById('new-name')", "the new study form from RF");
  await js("(() => { const i = document.getElementById('new-name'); i.value = 'Sleep and memory'; i.dispatchEvent(new Event('input')); })()");
  await click("#start-study");
  await until("document.getElementById('say') && document.querySelector('#main h2').textContent === 'Sleep and memory'", "the new study, opened on the page");
  out.newStudy = await text();
  out.newStudyHasBox = await js("Boolean(document.getElementById('say') && document.getElementById('send'))");
  await shot("8-new-study.png");
  await clickText("My studies");
  await until("document.querySelector('#main h2')?.textContent === 'My studies'", "the saved list again");
  out.cards = await text();
  await click("#go-to-new-study");
  await until("document.getElementById('new-name')", "a new study from the saved list");
  await js("(() => { const i = document.getElementById('new-name'); i.value = ' sleep  and memory'; i.dispatchEvent(new Event('input')); })()");
  await click("#start-study");
  await until("document.getElementById('new-problem').textContent", "the message for a name that is taken");
  out.sameName = await js("document.getElementById('new-problem').textContent");
  await clickText("My studies");
  await until("document.querySelector('.card.study button.open')", "back to the saved records");
  const card = (name) => `[...document.querySelectorAll('.card.study')].find((c) => c.querySelector('.name').textContent === ${JSON.stringify(name)})`;
  // Two studies of this test have the same name. As for a person, the folder on the card tells them apart.
  await js(`${card("Sleep and memory")}.querySelector('button.remove').click()`);
  await until("document.getElementById('remove-box')", "what removing will do");
  out.removeAsk = await js("document.getElementById('remove-box').innerText");
  await shot("9-remove.png");
  await click("#remove-no");
  await until("!document.getElementById('remove-box')", "the box closed after No");
  out.keptAfterNo = await js(`Boolean(${card("Sleep and memory")})`);
  await js(`${card("Sleep and memory")}.querySelector('button.remove').click()`);
  await until("document.getElementById('remove-yes')", "the yes button");
  await click("#remove-yes");
  await until(`!${card("Sleep and memory")} && document.querySelector('#main p.done')`, "the list without the removed study");
  out.afterRemove = await text();
  await js(`${folderCard("demo")}.querySelector('button.remove').click()`);
  await until("document.getElementById('remove-yes')", "what removing a study with work will do");
  out.removeAskWork = await js("document.getElementById('remove-box').innerText");
  await click("#remove-yes");
  await until(`!${folderCard("demo")} && document.querySelector('#main p.done')`, "the list without the study that has work");
  out.afterOffList = await text();
  await clickText("Settings");
  await until("document.getElementById('removed')", "the studies taken off the list");
  out.removedList = await js("document.getElementById('removed').innerText");
  await clickText("Put it back on my list");
  await until("!document.getElementById('removed')", "the settings after the study went back");
  await clickText("My studies");
  await until(`${folderCard("demo")}`, "the study back on the list");
  out.afterPutBack = await text();
  await js(`${folderCard("demo")}.querySelector('button.open').click()`);
  await until("document.getElementById('talk')", "the conversation of the study that came back");
  out.talkAfterBack = await js("document.getElementById('talk').innerText");
  await clickText("My studies");
  await until("[...document.querySelectorAll('button.open')].some((b) => b.textContent.includes('Step 5 of 8'))", "the study with a run");
  await js("[...document.querySelectorAll('button.open')].find((b) => b.textContent.includes('Step 5 of 8')).click()");
  await until("document.getElementById('files')", "the files of the study");
  await click("#panel-files");
  await until("[...document.querySelectorAll('#files button')].some((b) => b.textContent === 'Read it')", "the list of files, opened");
  await js("[...document.querySelectorAll('#files button')].find((b) => b.textContent === 'Read it' && b.parentElement.textContent.includes('claims')).click()");
  await until("document.querySelector('#files pre.opened')", "the text of the claims file");
  out.fileText = await js("document.querySelector('#files pre.opened').innerText");
  await new Promise((resolve) => setTimeout(resolve, 7000));  // the page looks again every six seconds
  out.fileStaysOpen = await js("Boolean(document.querySelector('#files pre.opened'))");
  await shot("10-files.png");
  await click("#panel-runs");
  await until("document.querySelector('#runs code.line')", "the runs of the study, opened");
  out.runsBefore = await js("document.getElementById('runs').innerText");
  await clickText("Allow run J1");
  await until("document.getElementById('preview')", "what the run will do");
  out.allowBox = await js("document.getElementById('dialog').innerText");
  out.allowPreview = await js("document.getElementById('preview').innerText");
  await click("#say-yes");
  await until("document.querySelector('#main p.done')", "the note after the yes to the run");
  out.runsAfter = await js("document.getElementById('runs').innerText");
  await shot("7-runs.png");
  await clickText("Check my setup");
  await until("document.getElementById('library')", "the skill library card");
  out.library = await js("document.getElementById('library').innerText");
  out.moreLibraries = await js("document.getElementById('libraries').innerText");
  await clickText("Settings");
  await until("document.getElementById('studies-dir')", "the settings page");
  out.settings = await js("document.getElementById('studies-dir').value");
  out.updatesBefore = await js("document.getElementById('toggle-updates').textContent");
  await click("#toggle-updates");
  await until("document.getElementById('toggle-updates').textContent.includes('on')", "the switch after it was pressed");
  out.updatesAfter = await js("document.getElementById('toggle-updates').textContent");
  await until("document.querySelector('#model-pick option[value=sonnet]')", "the Claude Code model catalog");
  out.modelChoices = await js("[...document.querySelectorAll('#model-pick option')].map((o) => o.textContent)");
  await js("(() => { const s = document.getElementById('model-pick'); s.value = 'sonnet'; s.dispatchEvent(new Event('change')); })()");
  await click("#save-model");
  await until("document.getElementById('model-said').textContent", "the note after the model was saved");
  out.modelSaved = await js("document.getElementById('model-said').textContent");
  const choose = (id, value) => js("(() => { const pick = document.getElementById(" +
    JSON.stringify(id) + "); pick.value = " + JSON.stringify(value) + "; pick.dispatchEvent(new Event('change')); })()");
  await choose("assistant-pick", "codex");
  await until("document.querySelector('#model-pick option[value=codex-test-two]')", "the Codex model catalog");
  out.codexModelChoices = await js("[...document.querySelectorAll('#model-pick option')].map((o) => o.textContent)");
  await choose("model-pick", "codex-test-two");
  await click("#save-model");
  await until("document.getElementById('model-said').textContent.includes('codex-test-two')", "a saved Codex model");
  out.codexModelSaved = await js("document.getElementById('model-said').textContent");
  await choose("assistant-pick", "claude");
  await until("document.getElementById('model-pick').value === 'sonnet'", "the remembered Claude Code model");
  out.rememberedClaudeModel = await js("document.getElementById('model-pick').value");
  await click("#save-model");
  await until("document.getElementById('model-said').textContent.includes('sonnet')", "Claude Code selected again");
  await shot("13-settings.png");
  // Further skill libraries: one with a limited licence shows the limit first, and is switched on in a second step.
  const limited = `document.querySelector('[data-library="limited"]')`;
  out.libraries = await js("document.getElementById('library-switches').innerText");
  await js(`${limited}.querySelector('button').click()`);
  await until(`${limited}.innerText.includes('I have read it')`, "the limit of the licence before the switch");
  out.libraryAsk = await js(`${limited}.innerText`);
  await shot("15-library-limit.png");
  await js(`[...${limited}.querySelectorAll('button')].find((b) => b.textContent.includes('Leave it off')).click()`);
  await until(`!${limited}.innerText.includes('I have read it')`, "the row after I left it off");
  out.libraryLeftOff = await js(`${limited}.innerText`);
  await js(`${limited}.querySelector('button').click()`);
  await until(`${limited}.innerText.includes('I have read it')`, "the limit, a second time");
  await js(`[...${limited}.querySelectorAll('button')].find((b) => b.textContent.includes('I have read it')).click()`);
  await until(`${limited}.innerText.includes('In use')`, "the library after it was switched on");
  out.libraryOn = await js("document.getElementById('library-switches').innerText");
  await shot("16-libraries.png");
  // The interview: a question that is open shows as a card; "Other" takes the person's own words.
  await clickText("My studies");
  await until(`${folderCard("interview")}`, "the study with an open question");
  out.questionOnCard = await js(`${folderCard("interview")}.innerText`);
  await js(`${folderCard("interview")}.querySelector('button.open').click()`);
  await until("document.getElementById('question')", "the question card");
  out.question = await js("document.getElementById('question').innerText");
  out.optionButtons = await js("document.querySelectorAll('#question button.option').length");
  out.recommended = await js("document.querySelector('#question button.option .badge').parentElement.dataset.choice");
  await shot("11-question.png");
  await js("(() => { const i = document.getElementById('own-answer'); i.value = 'Which system needs the fewest searches'; i.dispatchEvent(new Event('input')); })()");
  await click("#send-own");
  await until("!document.getElementById('question')", "the page after my own answer");
  out.afterOwn = await text();
  // A new study, started on the page: the lead asks, one press answers, and the lead goes on.
  await click("#workspace-home");
  await until("document.getElementById('new-name')", "Home, for one more study");
  await js("(() => { const i = document.getElementById('new-name'); i.value = 'Asking'; i.dispatchEvent(new Event('input')); })()");
  await click("#start-study");
  await until("document.getElementById('say') && document.querySelector('#main h2').textContent === 'Asking'", "the study Asking");
  await js("(() => { const t = document.getElementById('say'); t.value = 'ask me about retrieval'; t.dispatchEvent(new Event('input')); })()");
  await click("#send");
  await until("document.getElementById('question') && !document.getElementById('working')", "the lead's first question");
  out.talkBeforeAnswer = await js("document.getElementById('talk').innerText");
  out.leadQuestion = await js("document.getElementById('question').innerText");
  await shot("12-lead-asks.png");
  await click('#question button.option[data-choice="1"]');
  await until("document.getElementById('talk').innerText.includes('(resumed') && !document.getElementById('question') && !document.getElementById('working')", "the lead going on after my answer");
  out.talkAfterAnswer = await js("document.getElementById('talk').innerText");
  // The top of the study is drawn again a moment after the conversation: wait until the page has taken in the end of the session.
  await until("!document.getElementById('stop-talk')", "the page after the session ended");
  out.modelAfter = await js("document.getElementById('model').textContent");
  out.width = await js("[document.querySelector('.desk').getBoundingClientRect().width, document.querySelector('.side').getBoundingClientRect().left > document.getElementById('talk').getBoundingClientRect().right]");
  await shot("14-desk.png");
  // Files for the team: picked in the chat box, shown as chips, and sent with the next message.
  const doc = await send("DOM.getDocument", {}, sessionId);
  const picker = await send("DOM.querySelector", { nodeId: doc.root.nodeId, selector: "#pick-files" }, sessionId);
  await send("DOM.setFileInputFiles", { nodeId: picker.nodeId, files: JSON.parse(process.env.ARF_UPLOAD_FILES || "[]") }, sessionId);
  await until("document.querySelectorAll('#added-files .chip.file').length === 3 && document.getElementById('files-state').textContent.includes('Write your message')", "three files added");
  out.chips = await js("document.getElementById('added-files').innerText");
  out.filesState = await js("document.getElementById('files-state').textContent");
  await shot("17-files.png");
  await js("document.querySelector('#added-files .chip.file .x').click()");
  await until("document.querySelectorAll('#added-files .chip.file').length === 2", "two files after one was removed");
  await js("(() => { const t = document.getElementById('say'); t.value = 'Here are my papers.'; t.dispatchEvent(new Event('input')); })()");
  await click("#send");
  await until("document.getElementById('talk').innerText.includes('Files added:') && !document.getElementById('working')", "the message with the files");
  out.talkWithFiles = await js("document.getElementById('talk').innerText");
  out.chipsAfterSend = await js("document.querySelectorAll('#added-files .chip.file').length");
  // A run in progress and nothing to decide: the page says that the team works, and offers no "go on".
  await clickText("My studies");
  await until(`${folderCard("in progress")}`, "the study with a run in progress");
  out.runningCard = await js(`${folderCard("in progress")}.innerText`);
  await js(`${folderCard("in progress")}.querySelector('button.open').click()`);
  await until("document.getElementById('run-now')", "the box for a run in progress");
  out.runningBox = await js("document.getElementById('next').innerText");
  out.runningPill = await js("document.getElementById('pill').textContent");
  out.runningGoOn = await js("Boolean(document.getElementById('go-on'))");
  await shot("18-run-in-progress.png");
  // A completed study remains interactive and its saved output can be downloaded.
  await clickText("My studies");
  await until(`${folderCard("finished study")}`, "the completed study");
  await js(`${folderCard("finished study")}.querySelector('button.open').click()`);
  await until("document.getElementById('say') && document.getElementById('pill').textContent === 'Finished'", "a completed study with the composer");
  out.finishedNext = await js("document.getElementById('next').innerText");
  await click("#panel-files");
  const reportLink = '#files a[download][href*="name=report"]';
  await until(`document.querySelector(${JSON.stringify(reportLink)})`, "the saved report download link");
  out.finishedReportLinkWorks = await js(`(async () => (await fetch(document.querySelector(${JSON.stringify(reportLink)}).href)).ok)()`);
  await clickText("Check references");
  await until("document.querySelector('#dialog button.go:not(:disabled)')", "reference check options");
  await clickText("Check citation links only");
  await until("document.querySelector('#dialog [role=status]')?.textContent?.includes('Citation-link check finished')", "reference check results");
  out.referenceAuditStatus = await js("document.querySelector('#dialog [role=status]').textContent");
  out.referenceAuditDownload = await js("(async () => (await fetch(document.querySelector('#dialog a[download]').href)).json())()");
  await clickText("Close");
  out.referenceAuditChatOpen = await js("Boolean(document.getElementById('say')) && document.getElementById('dialog').classList.contains('hidden')");
  for (const message of ["Summarize the final report.", "Explain that decision."]) {
    await js(`(() => {const box = document.getElementById('say'); box.value = ${JSON.stringify(message)}; box.dispatchEvent(new Event('input'));})()`);
    await click("#send");
    await until(`document.querySelector('#talk .msg.lead:last-child')?.textContent.includes(${JSON.stringify(message)}) && !document.getElementById('working')`,
      "the research lead's post-study reply");
  }
  out.finishedTalk = await js("document.getElementById('talk').innerText");
  await click("#study-settings");
  await click("#review-conference");
  await js("document.getElementById('f-venue').value = 'Conference test track'");
  await click("#continue");
  await until("document.getElementById('preview')?.textContent.includes('Conference test track')", "the review preview");
  await click("#say-yes");
  await until("document.getElementById('panel-reviews')", "the new manuscript panel");
  await click("#panel-reviews");
  await until("document.getElementById('chat').innerText.includes('area-chair')", "the selected chair");
  out.reviewRoute = await js("document.getElementById('chat').innerText");
  // A busy research lead and a blocked review leave the human's pending decision available.
  await clickText("My studies");
  await until(folderCard("study decisions"), "the study with a design amendment");
  await js(`${folderCard("study decisions")}.querySelector('button.open').click()`);
  await until("document.getElementById('study-decisions') && document.getElementById('stop-talk')", "the busy study with Decisions");
  out.teamWork = await js("document.getElementById('team-work')?.innerText");
  out.decisionsAboveChat = await js("document.getElementById('study-decisions').getBoundingClientRect().bottom <= document.getElementById('chat').getBoundingClientRect().top");
  await send("Emulation.setDeviceMetricsOverride", { width: 320, height: 760, deviceScaleFactor: 1, mobile: true }, sessionId);
  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: "dark" }] }, sessionId);
  await click("#study-decisions");
  await until("document.querySelector('#dialog .pending-decision button')", "the change decision at the top of the study");
  out.decisionButton = await js("document.querySelector('#dialog .pending-decision button').textContent");
  out.decisionsFitMobile = await js("window.innerWidth === 320 && document.documentElement.scrollWidth === 320 && document.querySelector('#dialog .pending-decision button').getBoundingClientRect().height >= 44");
  out.neutralDark = await monochrome();
  out.compactNav = await js("document.getElementById('sidebar-history').hidden && document.getElementById('study-details').hidden");
  await shot("19-decisions-mobile.png");
  await click("#dialog .pending-decision button");
  await click("#dialog input[value=accept]");
  await click("#continue");
  await until("document.getElementById('preview')", "the impact note before confirmation");
  out.decisionImpact = await js("document.getElementById('preview').textContent");
  await click("#say-no");
  await until("document.querySelector('#dialog .pending-decision button')", "returning to the decision list");
  await click("#dialog .pending-decision button");
  await click("#dialog input[value=accept]");
  await click("#continue");
  await until("document.getElementById('say-yes')", "the confirm button for the amendment");
  await click("#say-yes");
  await until("document.querySelector('#main p.done')?.textContent.includes('You accepted change C1')", "the recorded change decision");
  await click("#workspace-home");
  await until("document.getElementById('home-title')", "Home from a study on mobile");
  out.homeFitsMobile = await js("window.innerWidth === document.documentElement.scrollWidth && document.querySelector('#workspace-home .workspace-mark').getClientRects().length === 1");
  // The static page can help an unauthenticated browser reopen the app, without exposing a study.
  await send("Network.clearBrowserCookies", {}, sessionId);
  await send("Page.reload", {}, sessionId);
  await until("document.querySelector('a.reconnect-action')", "the reconnect screen after losing the session");
  out.reconnectLink = await js("document.querySelector('a.reconnect-action').getAttribute('href')");
  out.lockedResearchDataHidden = await js("!document.body.innerText.includes('Add the approved sensitivity check') && !document.body.innerText.includes('Check the design evidence')");
  await shot("20-reconnect-mobile.png");
  out.ok = true;
} catch (error) {
  out.ok = false;
  out.error = String(error.stack || error);
}
console.log(JSON.stringify(out));
ws.close();
chrome.kill();
process.exit(0);
