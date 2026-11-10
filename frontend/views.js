// Reusable pieces shown on more than one page: the plan by day, the plan approval sheet,
// answer grades and the interview report. Load after app.js.

const Views = (() => {
  const { el, esc, md, fmtDay, TYPE_LABELS } = UI;
  const REPORT_NAMES = { ats: "ATS", github: "GitHub", coding: "coding" };
  const joinNames = (a) => (a.length > 1 ? `${a.slice(0, -1).join(", ")} and ${a.at(-1)}` : a[0] || "");
  const TYPE_TONE = { dsa: "chip-accent", mock_interview: "chip-warn", revision: "chip-good" };

  /** Tasks grouped by day. options: {checkable, onToggle(index, done, row), limitDays} */
  function planDays(plan, { checkable = false, onToggle, limitDays } = {}) {
    const wrap = el("div");
    const byDay = new Map();
    plan.forEach((t, index) => {
      if (!byDay.has(t.date)) byDay.set(t.date, []);
      byDay.get(t.date).push({ ...t, index });
    });
    let days = [...byDay.entries()];
    const hidden = limitDays && days.length > limitDays ? days.length - limitDays : 0;
    if (hidden) days = days.slice(0, limitDays);
    for (const [date, tasks] of days) {
      const minutes = tasks.reduce((s, t) => s + t.duration_min, 0);
      const day = el("section", { class: "day" },
        el("div", { class: "day-head" }, el("h3", { text: fmtDay(date) }),
          el("span", { class: "caption", text: `${Math.floor(minutes / 60)}h ${minutes % 60 ? (minutes % 60) + "m" : ""}`.trim() })));
      for (const t of tasks) {
        const check = checkable ? el("input", { type: "checkbox", class: "check", "aria-label": `Done: ${t.title}` }) : el("span");
        if (checkable) check.checked = !!t.done;
        // With a checkbox the whole row is its label, so the tap target is the full row.
        const row = el(checkable ? "label" : "div", { class: "task" + (t.done ? " done" : "") }, check,
          el("span", { class: "task-time" }, String(t.start_time).slice(0, 5), el("span", { class: "caption", text: `${t.duration_min} min` })),
          el("div", {}, el("div", { class: "task-title", text: t.title }),
            t.details ? el("div", { class: "task-details", text: t.details }) : null,
            t.resource ? el("div", { class: "task-details" }, resourceLink(t.resource)) : null),
          el("span", { class: "chip " + (TYPE_TONE[t.type] || ""), text: TYPE_LABELS[t.type] || t.type }));
        if (checkable) check.addEventListener("change", () => onToggle && onToggle(t.index, check.checked, row));
        day.append(row);
      }
      wrap.append(day);
    }
    if (hidden) wrap.append(el("p", { class: "caption", text: `…and ${hidden} more day(s). The full plan opens on the Plan page after you approve it.` }));
    return wrap;
  }

  function resourceLink(resource) {
    return /^https?:\/\//.test(resource)
      ? el("a", { href: resource, target: "_blank", rel: "noopener", text: resource.replace(/^https?:\/\//, "").slice(0, 60) })
      : document.createTextNode(resource);
  }

  /** The summary numbers the planner computed in Python. */
  function planSummary(summary = {}, plan = []) {
    const days = new Set(plan.map((t) => t.date)).size;
    const hours = Math.round(plan.reduce((s, t) => s + t.duration_min, 0) / 6) / 10;
    const byType = {};
    plan.forEach((t) => { byType[t.type] = (byType[t.type] || 0) + t.duration_min; });
    return el("div", { class: "stats-row", style: "margin-bottom:1.25rem" },
      el("div", { class: "stat" }, el("strong", { text: days }), el("span", { text: "days" })),
      el("div", { class: "stat" }, el("strong", { text: hours }), el("span", { text: "hours in total" })),
      el("div", { class: "stat" }, el("strong", { text: plan.length }), el("span", { text: "sessions" })),
      el("div", { class: "chips", style: "grid-column:1/-1" },
        Object.entries(byType).sort((a, b) => b[1] - a[1])
          .map(([t, m]) => el("span", { class: "chip " + (TYPE_TONE[t] || ""), text: `${TYPE_LABELS[t] || t} · ${Math.round(m / 6) / 10}h` }))));
  }

  /**
   * Opens the plan for review with Approve / Edit / Reject.
   * decide(value) receives {action: "approve"} | {action: "edit", instructions} | {action: "reject"}.
   */
  function planApprovalSheet(payload, origin, decide) {
    const plan = payload.plan || [];
    const body = el("div", {}, planSummary(payload.summary, plan));
    if ((payload.missing_reports || []).length) {
      body.append(el("div", { class: "banner banner-warn", style: "margin-bottom:1rem" },
        el("span", { "aria-hidden": "true", text: "ⓘ" }),
        el("span", { text: `Made without your ${joinNames(payload.missing_reports.map((r) => REPORT_NAMES[r] || r))} report${payload.missing_reports.length > 1 ? "s" : ""}. Run ${payload.missing_reports.length > 1 ? "those" : "it"} first for a sharper plan.` })));
    }
    body.append(planDays(plan, { limitDays: 14 }));
    const editBox = el("textarea", { class: "field", name: "changes", autocomplete: "off", placeholder: "e.g. More DP, no sessions on Sunday, start at 7\u00a0pm…", rows: 3 });
    const editArea = el("div", { class: "hidden", style: "margin-top:1rem" },
      el("label", { class: "lbl" }, "What should change?", editBox));
    body.append(editArea);

    const approve = el("button", { class: "btn btn-primary", text: "Approve Plan" });
    const edit = el("button", { class: "btn", text: "Ask for Changes" });
    const reject = el("button", { class: "btn btn-danger", text: "Discard" });
    const close = UI.openSheet({ title: "Review Your Study Plan", body, actions: [reject, UI.el("span", { class: "spacer" }), edit, approve], origin });
    approve.addEventListener("click", () => { close(); decide({ action: "approve" }); });
    UI.confirmTap(reject, "Tap Again to Discard", () => { close(); decide({ action: "reject" }); });
    edit.addEventListener("click", () => {
      if (editArea.classList.contains("hidden")) { editArea.classList.remove("hidden"); editBox.focus(); edit.textContent = "Send Changes"; return; }
      if (!editBox.value.trim()) { editBox.focus(); return; }
      close(); decide({ action: "edit", instructions: editBox.value.trim() });
    });
  }

  /** Four score tiles plus strengths / improvements / model answer for one graded answer. */
  function gradeCard(grade) {
    if (!grade || grade.overall == null) return el("p", { class: "muted", text: "This answer could not be graded." });
    const tone = grade.overall >= 4 ? "chip-good" : grade.overall >= 3 ? "chip-warn" : "chip-bad";
    const box = el("div", {},
      el("div", { class: "row" }, el("span", { class: "chip " + tone, text: `${grade.overall}/5 overall` }),
        grade.topic ? el("span", { class: "chip", text: grade.topic }) : null),
      el("div", { class: "grade-grid" },
        ["correctness", "depth", "clarity", "structure"].map((k) =>
          el("div", {}, el("strong", { text: grade[k] ?? "–" }), el("span", { text: k })))));
    const list = (title, items) => items && items.length
      ? el("div", { style: "margin-top:.5rem" }, el("h3", { class: "small", text: title }),
        el("ul", { class: "small", style: "margin:.25rem 0 0;padding-left:1.1rem" }, items.map((i) => el("li", { text: i }))))
      : null;
    box.append(...[list("What Went Well", grade.strengths), list("What to Improve", grade.improvements)].filter(Boolean));
    if (grade.model_answer) {
      box.append(el("details", { class: "sources" }, el("summary", { text: "Model Answer" }),
        el("div", { class: "md small", style: "margin-top:.5rem", html: md(grade.model_answer) })));
    }
    if (grade.reasoning) {
      box.append(el("details", { class: "sources" }, el("summary", { text: "How It Was Graded" }),
        el("p", { class: "small muted", style: "margin:.5rem 0 0", text: grade.reasoning })));
    }
    return box;
  }

  /** End-of-interview report from the deterministic summary. */
  function interviewReport(summary) {
    const box = el("div");
    if (summary.average == null) { box.append(el("p", { class: "muted", text: "No answers were graded in this session." })); return box; }
    const head = el("div", { class: "stats-row", style: "margin-bottom:1rem" },
      el("div", { class: "stat" }, el("strong", { text: `${summary.average}/5` }), el("span", { text: "average score" })),
      el("div", { class: "stat" }, el("strong", { text: `${summary.answered}/${summary.asked}` }), el("span", { text: "answers graded" })),
      summary.change != null
        ? el("div", { class: "stat" }, el("strong", { text: `${summary.change > 0 ? "+" : ""}${summary.change}` }),
          el("span", { text: `vs last session (${summary.previous_average}/5)` }))
        : el("div", { class: "stat" }, el("strong", { text: "First" }), el("span", { text: "session on record" })));
    const bars = el("div");
    UI.barList(bars, Object.entries(summary.topic_averages || {}).map(([t, v]) => ({
      label: t, value: v / 5, text: `${v}/5`, tone: v >= 4 ? "good" : v >= 3 ? "warn" : "bad" })));
    box.append(head, el("h3", { class: "small", text: "By Topic", style: "margin-bottom:.25rem" }), bars);
    const chips = (title, items, tone) => items && items.length
      ? el("div", { style: "margin-top:.75rem" }, el("h3", { class: "small", text: title, style: "margin-bottom:.375rem" }),
        el("div", { class: "chips" }, items.map((i) => el("span", { class: "chip " + tone, text: i })))) : null;
    box.append(...[chips("Strong", summary.strengths, "chip-good"), chips("Revise", summary.revise, "chip-bad")].filter(Boolean));
    if ((summary.improvements || []).length) {
      box.append(el("h3", { class: "small", text: "Top Fixes", style: "margin-top:.75rem" }),
        el("ul", { class: "small", style: "margin:.25rem 0 0;padding-left:1.1rem" }, summary.improvements.map((i) => el("li", { text: i }))));
    }
    return box;
  }

  return { planDays, planSummary, planApprovalSheet, gradeCard, interviewReport, esc };
})();
