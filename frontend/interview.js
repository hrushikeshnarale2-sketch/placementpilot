// Interview page: start a session on its own thread, answer each paused question, show grades and the report.

(() => {
  const { $, el, toast, md } = UI;
  const uid = UI.requireUser();
  if (!uid) return;
  UI.nav();

  const round = UI.segmented($("#round"));
  const count = UI.segmented($("#count"));
  let thread = null, profile = {}, sessionRound = "", lastRun = null;
  const status = (t) => { $("#status").textContent = t; };

  function feedCard(title, body) {
    const card = el("div", { class: "card", style: "animation:rise 360ms var(--ease) both" },
      title ? el("div", { class: "card-head" }, el("h3", { text: title })) : null, body);
    $("#feed").append(card);
    return card;
  }

  function showQuestion(p) {
    if (p.intro) feedCard(null, el("div", { class: "md", html: md(p.intro) }));
    if (p.last_grade) feedCard(`Feedback on Question ${p.index - 1}`, Views.gradeCard(p.last_grade));
    else if (p.feedback) feedCard(`Feedback on Question ${p.index - 1}`, el("div", { class: "md", html: md(p.feedback) }));
    $("#ask").classList.remove("hidden");
    $("#q-meta").textContent = `Question ${p.index} of ${p.total} · ${p.topic}${p.generated ? " · practice question" : ""}`;
    $("#q-text").textContent = p.question;
    $("#dots").innerHTML = "";
    $("#dots").append(...Array.from({ length: p.total }, (_, i) => el("i", { class: i < p.index ? "on" : "" })));
    $("#answer").value = ""; $("#answer").disabled = false;
    const coding = sessionRound === "coding";
    $("#session").classList.toggle("coding", coding);
    $("#runner").classList.toggle("hidden", !coding);
    $("#run-out").classList.add("hidden"); lastRun = null;
    // SQL questions start in SQL; other questions go back to the language the student last picked.
    if (coding) setLang(/\b(sql|dbms|database|query|queries)\b/i.test(`${p.topic} ${p.question}`) ? "sql" : savedLang());
    $("#answer").placeholder = coding ? "Write your solution here, run it below, then submit. Ctrl + Enter submits…"
      : "Answer as you would out loud. Ctrl + Enter submits…";
    $("#submit").disabled = $("#stop").disabled = false;
    $("#ask").scrollIntoView({ behavior: "smooth", block: "nearest" });
    if (UI.canAutofocus()) setTimeout(() => $("#answer").focus(), 150);
  }

  function finish(msg) {
    $("#ask").classList.add("hidden");
    if (msg.last_grade) feedCard("Feedback on the Last Question", Views.gradeCard(msg.last_grade));
    feedCard("Interview Report", msg.interview_summary ? Views.interviewReport(msg.interview_summary) : el("div", { class: "md", html: md(msg.content) }));
    const again = el("button", { class: "btn btn-primary", type: "button", text: "Start Another", onclick: () => {
      $("#session").classList.add("hidden"); $("#setup").classList.remove("hidden"); $("#feed").innerHTML = "";
    } });
    $("#feed").append(el("div", { class: "row row-end" }, again));
    loadHistory();
  }

  /** Run a call and react to the result: next question, report, or error. */
  async function step(call) {
    const out = { interrupts: [], messages: [], error: null };
    await call({
      agent: () => status("Thinking…"),
      message: (d) => out.messages.push(d),
      interrupt: (p) => out.interrupts.push(p),
      error: (d) => { out.error = d.message; },
    });
    status("");
    const q = out.interrupts.find((p) => p.type === "interview_question");
    const report = out.messages.find((m) => m.interview_summary);
    if (q) showQuestion(q);
    else if (report) finish(report);
    else throw new Error(out.error || out.messages.at(-1)?.content || "No question came back.");
  }

  $("#start").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    const company = $("#company").value.trim() || profile.target_companies?.[0] || "";
    const role = $("#role").value.trim() || profile.target_roles?.[0] || "";
    const r = round.value;
    const roundWord = { technical: "technical", hr: "HR", coding: "coding", managerial: "managerial" }[r];
    thread = `${uid}-interview-${Date.now().toString(36)}`;  // a fresh thread per session
    sessionRound = r;
    UI.busy(btn, true, " Preparing questions");
    try {
      await step((h) => PP.chat(uid, `Start a ${count.value} question ${roundWord} round mock interview ${role ? `for the ${role} role at` : "for"} ${company}.`, h, thread, { kind: "interview" }));
      $("#setup").classList.add("hidden"); $("#session").classList.remove("hidden");
    } catch (err) { toast(`Could not start (${err.message}). Check that the API is running and try again.`, "bad"); }
    finally { UI.busy(btn, false); }
  });

  async function answer(value) {
    $("#answer").disabled = $("#submit").disabled = $("#stop").disabled = true;
    if (value !== "stop") feedCard("Your Answer", el("p", { style: "margin:0;white-space:pre-wrap", text: value }))
      .prepend(el("p", { class: "caption", style: "margin:0 0 .25rem", text: $("#q-text").textContent }));
    status(value === "stop" ? "Writing your report…" : "Grading your answer…");
    try { await step((h) => PP.resume(uid, value, h, thread)); }
    catch (err) {
      toast(`${err.message} Your answer is still in the box; submit it again.`, "bad");
      $("#answer").disabled = $("#submit").disabled = $("#stop").disabled = false;
    }
  }
  $("#submit").addEventListener("click", () => {
    let v = $("#answer").value.trim();
    if (!v) { $("#answer").focus(); return; }
    // The grader can't run code, so tell it what this exact code printed when the student ran it.
    if (lastRun && lastRun.code === $("#answer").value) {
      v += `\n\n[Ran it in ${$("#lang").selectedOptions[0].text}: ${lastRun.ok ? "ran OK" : "failed"}. Output:\n${(lastRun.output || lastRun.error || "(none)").slice(0, 600)}]`;
    }
    answer(v);
  });

  // ---------- Run Code (coding rounds, Wandbox) ----------
  function savedLang() {
    try { return UI.store("pp_lang") || "cpp"; } catch { return "cpp"; }  // storage blocked
  }
  // SQL runs on our server in a throwaway SQLite database; Input holds the CREATE TABLE / INSERT setup.
  function setLang(value) {
    if ([...$("#lang").options].some((o) => o.value === value)) $("#lang").value = value;
    const sql = $("#lang").value === "sql";
    $("#run-where").textContent = sql ? "runs in a fresh, empty SQLite database" : "runs on wandbox.org, a free public sandbox";
    $("#stdin").placeholder = sql ? "CREATE TABLE and INSERT statements for sample data (run before your query)…" : "Input your program reads…";
    $("#run").textContent = sql ? "Run Query" : "Run Code";
    $("#stdin-label").textContent = sql ? "Sample Data (setup SQL)" : "Input (stdin)";
  }
  setLang(savedLang());
  $("#lang").addEventListener("change", () => {
    setLang($("#lang").value);
    if ($("#lang").value !== "sql") try { UI.store("pp_lang", $("#lang").value); } catch { /* ignore */ }
  });
  $("#run").addEventListener("click", async (e) => {
    const btn = e.currentTarget, code = $("#answer").value, out = $("#run-out");
    if (!code.trim()) { $("#answer").focus(); return; }
    btn.disabled = true; status("Running your code…");
    try {
      const r = await PP.runCode($("#lang").value, code, $("#stdin").value);
      lastRun = { ...r, code };
      out.classList.toggle("bad", !r.ok);
      out.textContent = (r.ok ? "" : `Exit status ${r.status || r.signal}\n`) + [r.output, r.error].filter(Boolean).join("\n") || "(no output)";
    } catch (err) { lastRun = null; out.classList.add("bad"); out.textContent = err.message; }
    finally { out.classList.remove("hidden"); btn.disabled = false; status(""); }
  });
  UI.confirmTap($("#stop"), "Tap Again to End", () => answer("stop"));
  UI.guardUnsaved(() => !$("#session").classList.contains("hidden") && !$("#ask").classList.contains("hidden"));
  $("#answer").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) $("#submit").click(); });

  async function loadHistory() {
    const box = $("#history");
    try {
      const p = await PP.getProgress(uid);
      const sessions = (p.interviews || []).filter((s) => s.answers.length).reverse();
      box.innerHTML = "";
      if (!sessions.length) { box.append(el("div", { class: "empty small", text: "Your finished sessions will appear here." })); return; }
      for (const s of sessions) {
        const avg = s.summary?.average;
        const details = el("details", { class: "sources" },
          el("summary", {}, el("span", { style: "font-weight:600;color:var(--text)", text: `${s.company} · ${s.round}` }),
            el("span", { class: "caption", text: UI.fmtDate(s.started_at) }), el("span", { class: "spacer" }),
            avg != null ? el("span", { class: "chip " + (avg >= 4 ? "chip-good" : avg >= 3 ? "chip-warn" : "chip-bad"), text: `${avg}/5` }) : el("span", { class: "chip", text: "unfinished" })),
          el("div", { class: "stack", style: "margin-top:.75rem" }, s.answers.map((a) =>
            el("div", { class: "inline-card", style: "margin:0" },
              el("p", { style: "margin:0 0 .25rem;font-weight:600", text: a.question }),
              el("p", { class: "small muted", style: "margin:0 0 .5rem;white-space:pre-wrap", text: a.answer }),
              Views.gradeCard(a.grade)))));
        box.append(details);
      }
    } catch (e) { box.textContent = `Could not load history (${e.message}). Reload the page to try again.`; }
  }

  const companyPick = UI.pickOne($("#company"));
  PP.companies().then((n) => companyPick.setOptions(n)).catch(() => {});
  PP.getProfile(uid).then((p) => { profile = p; $("#company").placeholder = p.target_companies?.[0] || "TCS";
    $("#role").placeholder = p.target_roles?.[0] || "Software Engineer"; }).catch(() => {});
  loadHistory();
})();
