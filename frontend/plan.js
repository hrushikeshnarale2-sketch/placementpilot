// Plan page: show the approved plan, tick tasks off, download .ics, or make a new plan with approval.

(() => {
  const { $, toast } = UI;
  const uid = UI.requireUser();
  if (!uid) return;
  UI.nav();

  let plan = null;
  const status = (t) => { $("#status").textContent = t; };
  const today = new Date().toISOString().slice(0, 10);
  // The Upcoming/All/Done tab is kept in the URL (?view=all) so reloads and links keep it.
  if (["all", "done"].includes(UI.param("view"))) $("#filter").dataset.value = UI.param("view");
  const filter = UI.segmented($("#filter"), (v) => { UI.param("view", v === "upcoming" ? null : v); drawDays(); });

  function drawDays() {
    const tasks = plan.plan.map((t, i) => ({ ...t, i }));
    const shown = tasks.filter((t) => filter.value === "all" || (filter.value === "done" ? t.done : !t.done && t.date >= today));
    const days = $("#days");
    days.innerHTML = "";
    if (!shown.length) { days.append(UI.el("div", { class: "empty small", text: filter.value === "done" ? "Nothing ticked off yet." : "No upcoming sessions left. Well done!" })); return; }
    // planDays numbers tasks by position, so map back to the real index in the full plan.
    const view = Views.planDays(shown, { checkable: true, onToggle: async (pos, done, row) => {
      const index = shown[pos].i;
      row.classList.toggle("done", done);
      try {
        const r = await PP.markTask(uid, index, done);
        plan.plan[index].done = done;
        drawCompletion(r.completion);
        if (done) toast("Nice, one more done");
      } catch (e) { row.classList.toggle("done", !done); row.querySelector(".check").checked = !done; toast(`Could not save (${e.message}). Tick it again in a moment.`, "bad"); }
    } });
    days.append(view);
  }

  function drawCompletion(fraction) {
    const done = plan.plan.filter((t) => t.done).length;
    UI.ring($("#completion"), fraction, `${Math.round(fraction * 100)}%`, `${done} of ${plan.plan.length} done`, fraction >= 0.75 ? "good" : "");
  }

  async function load() {
    try {
      plan = await PP.getPlan(uid);
    } catch {
      plan = null;
    }
    $("#empty").classList.toggle("hidden", !!plan);
    $("#plan").classList.toggle("hidden", !plan);
    $("#ics").classList.toggle("hidden", !plan);
    if (!plan) return;
    $("#ics").href = PP.planIcsUrl(uid);
    const done = plan.plan.filter((t) => t.done).length;
    drawCompletion(plan.plan.length ? done / plan.plan.length : 0);
    const summary = $("#summary");
    summary.innerHTML = "";
    summary.append(UI.el("div", { class: "card-head" }, UI.el("h2", { class: "h3", text: "This Plan" }),
      UI.el("span", { class: "caption", text: "approved " + UI.fmtDate(plan.created_at) })), Views.planSummary({}, plan.plan));
    drawDays();
  }

  // ---------- making a plan: chat turn -> approval sheet -> resume ----------
  async function handlePauses(interrupts, origin) {
    const pause = interrupts.find((p) => p.type === "plan_approval");
    if (!pause) return false;
    Views.planApprovalSheet(pause, origin, async (value) => {
      status(value.action === "edit" ? "Rebuilding the plan…" : "Saving…");
      const next = [];
      let error = null;
      try {
        await PP.resume(uid, value, {
          agent: (d) => status(`${UI.agentLabel(d.agent)} is working…`),
          interrupt: (p) => next.push(p), error: (d) => { error = d.message; },
        }, UI.store("pp_thread_" + uid) || uid);
      } catch (e) { error = e.message; }
      status("");
      if (error) return toast(error, "bad");
      if (next.length) return handlePauses(next, origin);
      if (value.action === "approve") { toast("Plan approved"); await load(); }
      else toast("Plan discarded");
    });
    return true;
  }

  function showNote(text) {
    const note = $("#plan-note");
    note.querySelector(".note-body").innerHTML = UI.md(text);
    note.classList.remove("hidden");
    note.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  $("#plan-note .note-close").addEventListener("click", () => $("#plan-note").classList.add("hidden"));

  $("#make").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    $("#plan-note").classList.add("hidden");
    UI.busy(btn, true, " Planning");
    try {
      const { messages, interrupts } = await UI.runTurn("Make me a study plan until my placement date.", status, { kind: "plan" });
      status("");
      if (!(await handlePauses(interrupts, btn))) {
        // No plan to approve: show the planner's whole explanation where it can be read, not in a passing pop-up.
        showNote(messages.at(-1)?.content || "The planner did not return a plan. Check the placement date in your profile and try again.");
      }
    } catch (err) { status(""); toast(`Planning failed (${err.message}). Try again; if it repeats, check the API terminal.`, "bad"); }
    finally { UI.busy(btn, false); }
  });

  load();
})();
