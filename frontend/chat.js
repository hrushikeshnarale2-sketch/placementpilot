// Chat page: send a message, show which agent is working, stream the answer, render sources,
// and turn pauses into UI (plan approval sheet, interview question card).

(() => {
  const { el, $, md, toast, agentLabel } = UI;
  const uid = UI.requireUser();
  if (!uid) return;
  UI.nav();

  const THREAD_KEY = "pp_thread_" + uid;
  const LOG_KEY = () => "pp_log_" + threadId();
  const threadId = () => UI.store(THREAD_KEY) || uid;
  const list = $("#messages"), input = $("#input"), sendBtn = $("#send"), form = $("#composer");
  let busy = false;
  let transcript = [];

  // ---------- transcript kept in this browser so a reload shows the conversation ----------
  function save() { UI.store(LOG_KEY(), JSON.stringify(transcript.slice(-60))); }
  function load() {
    try { transcript = JSON.parse(UI.store(LOG_KEY()) || "[]"); } catch { transcript = []; }
    list.innerHTML = "";
    if (!transcript.length) return welcome();
    for (const m of transcript) m.role === "user" ? userBubble(m.content, false) : botMessage(m, false);
    scroll(true);
  }

  async function welcome() {
    let company = "TCS";
    try { company = (await PP.getProfile(uid)).target_companies?.[0] || company; } catch { /* profile optional here */ }
    const ideas = [
      `What is ${company}’s interview process?`,
      `Score my resume against the ${company} job description`,
      "Find my weak DSA topics from my LeetCode profile",
      "Make me a study plan until my placement date",
      `Start a 3 question technical mock interview for ${company}`,
      "Which DBMS questions are asked most often?",
    ];
    list.append(el("div", { class: "welcome" },
      el("h1", { class: "display", text: "What do you want to prepare today?" }),
      el("p", { class: "lede", text: "Ask about a company, your resume, your coding profile, a study plan or a mock interview." }),
      el("div", { class: "suggestions" }, ideas.map((t) =>
        el("button", { class: "suggestion", type: "button", text: t, onclick: () => send(t) })))));
  }

  // ---------- rendering ----------
  function scroll(force) {
    const nearBottom = innerHeight + scrollY > document.body.scrollHeight - 240;
    if (force || nearBottom) scrollTo({ top: document.body.scrollHeight, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  }

  function userBubble(text, record = true) {
    $(".welcome")?.remove();
    list.append(el("div", { class: "msg msg-user" }, el("div", { class: "bubble", text })));
    if (record) { transcript.push({ role: "user", content: text }); save(); }
    scroll(true);
  }

  /** A bot message row: badge + tool chips above, bubble with markdown and sources below. */
  function botRow(agent = "supervisor", working = false) {
    const badge = el("span", { class: "agent-badge" + (working ? " working" : ""), text: working ? "Thinking…" : agentLabel(agent) });
    const meta = el("div", { class: "msg-meta" }, badge);
    const bubble = el("div", { class: "bubble" });
    const row = el("div", { class: "msg msg-bot" }, meta, bubble);
    list.append(row);
    return { row, meta, badge, bubble };
  }

  function fill(bubble, content, citations) {
    bubble.innerHTML = `<div class="md">${md(content)}</div>`;
    if (citations && citations.length) {
      const items = citations.map((c) => el("li", { "data-n": c.n },
        c.source_url && /^https?:/.test(c.source_url)
          ? el("a", { href: c.source_url, target: "_blank", rel: "noopener", text: c.title || c.source_url })
          : el("span", { text: c.title || c.source_url || "Knowledge base" })));
      const details = el("details", { class: "sources" }, el("summary", { text: `${citations.length} source${citations.length > 1 ? "s" : ""}` }), el("ol", {}, items));
      bubble.append(details);
      // Tapping [n] opens the sources and highlights that one.
      bubble.querySelectorAll(".cite").forEach((b) => b.addEventListener("click", () => {
        details.open = true;
        const li = details.querySelector(`li[data-n="${b.dataset.n}"]`);
        if (li) { li.classList.remove("flash"); void li.offsetWidth; li.classList.add("flash"); }
      }));
    }
  }

  function toolChips(meta, tools) {
    for (const t of tools || []) meta.append(el("span", { class: "chip", translate: "no" }, el("span", { "aria-hidden": "true", text: "⚙" }), t));
  }

  /** Render a stored or finished message. */
  function botMessage(m, record = true, target) {
    const r = target || botRow(m.agent);
    r.badge.className = "agent-badge"; r.badge.textContent = agentLabel(m.agent);
    if (m.tools) toolChips(r.meta, m.tools);
    fill(r.bubble, m.content, m.citations);
    if (m.low_confidence) r.bubble.append(el("p", { class: "caption", text: "Not enough company data was found, so parts of this are general guidance." }));
    if (m.ics_path) r.bubble.append(el("div", { class: "row", style: "margin-top:.75rem" },
      el("a", { class: "btn btn-sm", href: PP.planIcsUrl(uid), text: "Download Calendar (.ics)" }),
      el("a", { class: "btn btn-sm btn-plain", href: "plan.html", text: "Open Plan" })));
    if (m.interview_summary) {
      if (m.last_grade) r.bubble.prepend(el("div", { class: "inline-card", style: "margin:0 0 .75rem" }, Views.gradeCard(m.last_grade)));
      r.bubble.append(el("div", { class: "inline-card" }, Views.interviewReport(m.interview_summary)));
    }
    if (record) { transcript.push({ role: "bot", ...m }); save(); }
    return r;
  }

  // ---------- pauses ----------
  function planPause(payload) {
    const r = botRow("planner");
    const review = el("button", { class: "btn btn-primary btn-sm", text: "Review Plan" });
    r.bubble.append(el("p", { style: "margin:0 0 .75rem", text: `Your plan is ready: ${payload.plan.length} sessions. Approve it to save it and get the calendar file.` }), review);
    const open = () => Views.planApprovalSheet(payload, review, (value) => {
      review.disabled = true; review.textContent = value.action === "approve" ? "Approved" : value.action === "edit" ? "Changes requested" : "Discarded";
      const label = value.action === "edit" ? `Change the plan: ${value.instructions}` : value.action === "approve" ? "Approve the plan" : "Discard the plan";
      resume(value, label);
    });
    review.addEventListener("click", open);
    setTimeout(open, 250);
  }

  function interviewPause(p) {
    if (p.intro) botMessage({ agent: "interview", content: p.intro }, true);
    if (p.last_grade || p.feedback) {
      const fr = botRow("interview");
      p.last_grade ? fr.bubble.append(Views.gradeCard(p.last_grade)) : fill(fr.bubble, p.feedback);
      transcript.push({ role: "bot", agent: "interview", content: p.feedback || "" }); save();
    }
    const r = botRow("interview");
    const qid = "q" + Date.now().toString(36);
    const answer = el("textarea", { class: "field", rows: 4, name: "answer", autocomplete: "off", "aria-labelledby": qid,
      placeholder: "Type your answer as you would say it in the interview…" });
    const submit = el("button", { class: "btn btn-primary", text: "Submit Answer" });
    const stop = el("button", { class: "btn btn-plain", text: "End Interview" });
    r.bubble.append(
      el("div", { class: "row" }, el("span", { class: "caption", text: `Question ${p.index} of ${p.total} · ${p.topic}${p.company ? " · " + p.company : ""}` }),
        el("span", { class: "spacer" }), el("div", { class: "progress-dots" }, Array.from({ length: p.total }, (_, i) => el("i", { class: i < p.index ? "on" : "" })))),
      el("p", { class: "question-text", id: qid, text: p.question }), answer,
      el("div", { class: "row row-end", style: "margin-top:.75rem" }, stop, submit));
    transcript.push({ role: "bot", agent: "interview", content: `**Question ${p.index}/${p.total}:** ${p.question}` }); save();
    const done = (value) => { answer.disabled = submit.disabled = stop.disabled = true; resume(value, value === "stop" ? "End the interview" : value); };
    submit.addEventListener("click", () => { if (answer.value.trim()) done(answer.value.trim()); else answer.focus(); });
    UI.confirmTap(stop, "Tap Again to End", () => done("stop"));
    answer.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) submit.click(); });
    if (UI.canAutofocus()) setTimeout(() => answer.focus(), 100);
  }

  // ---------- running a turn ----------
  function handlers() {
    let current = botRow("supervisor", true);
    current.bubble.innerHTML = '<span class="typing"><i></i><i></i><i></i></span>';
    let streamed = "", used = false, frame = 0;
    const next = () => { if (used) { current = botRow("supervisor"); streamed = ""; } used = true; return current; };
    return {
      agent: (d) => { current.badge.textContent = agentLabel(d.agent) + " is working…"; current.badge.title = d.reason || ""; },
      token: (d) => {
        streamed += d.text;
        cancelAnimationFrame(frame);
        frame = requestAnimationFrame(() => { current.bubble.innerHTML = `<div class="md">${md(streamed)}</div>`; scroll(); });
      },
      tool: (d) => { current.pendingTools = d.tools; },
      message: (d) => {
        cancelAnimationFrame(frame);
        const tools = current.pendingTools;
        const target = next();
        botMessage({ ...d, tools }, true, target);
        scroll();
      },
      interrupt: (p) => {
        if (!used) { current.row.remove(); used = true; }
        if (p.type === "plan_approval") planPause(p);
        else if (p.type === "interview_question") interviewPause(p);
        scroll(true);
      },
      error: (d) => {
        const target = used ? botRow("assistant") : current;
        used = true;
        target.badge.className = "agent-badge"; target.badge.textContent = "Something went wrong";
        target.bubble.innerHTML = "";
        target.bubble.append(el("div", { class: "banner banner-bad" }, el("span", { "aria-hidden": "true", text: "!" }),
          el("span", { text: /\bwait\b/i.test(d.message) ? d.message : `${d.message} Try sending it again; if it keeps failing, check the API terminal for details.` })));
      },
      final: () => { if (!used) current.row.remove(); },
    };
  }

  async function run(call) {
    busy = true; sendBtn.disabled = true;
    const h = handlers();
    try { await call(h); } catch (e) {
      // fetch() throws TypeError when the server is down; anything else is the server's own message (e.g. rate limit).
      h.error({ message: e instanceof TypeError ? "Could not reach the server. Start it with “make api”." : e.message });
    }
    busy = false; sendBtn.disabled = false;
    if (UI.canAutofocus()) input.focus();
  }

  function send(text) {
    if (busy) return;
    if (!text.trim()) { input.focus(); return; }
    userBubble(text.trim());
    input.value = ""; autosize();
    run((h) => PP.chat(uid, text.trim(), h, threadId()));
  }

  function resume(value, label) {
    userBubble(label);
    run((h) => PP.resume(uid, value, h, threadId()));
  }

  // ---------- composer ----------
  function autosize() { input.style.height = "auto"; input.style.height = Math.min(input.scrollHeight, 160) + "px"; }
  input.addEventListener("input", autosize);
  input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(input.value); } });
  form.addEventListener("submit", (e) => { e.preventDefault(); send(input.value); });
  $("#new-chat").addEventListener("click", () => {
    if (busy) return;
    UI.store(THREAD_KEY, `${uid}-${Date.now().toString(36)}`);
    load(); toast("Started a new conversation");
  });

  // Links from other pages can pre-fill a question: chat.html?q=...
  const q = new URLSearchParams(location.search).get("q");
  load();
  if (q) { history.replaceState(null, "", "chat.html"); send(q); }
  autosize();
  UI.guardUnsaved(() => !!input.value.trim() || !!document.querySelector(".msg-bot textarea:not(:disabled)")?.value.trim());
})();
