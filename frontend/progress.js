// Progress dashboard: headline numbers, ATS and interview trends, weak topics.

(() => {
  const { $, el } = UI;
  const student = UI.viewedStudent();  // a teacher looking at one student
  const uid = student || UI.requireUser();
  if (!uid) return;
  UI.nav();
  if (student) {
    const name = new URLSearchParams(location.search).get("name") || student;
    $(".page-head .eyebrow").textContent = "Student progress";
    $(".page-head h1").textContent = name;
    $(".page-head .lede").replaceChildren(el("a", { href: "teacher.html", class: "back-link" }, el("span", { class: "arrow arrow-left", "aria-hidden": "true" }), "All students"));
  }

  function stat(value, label, sub) {
    return el("div", { class: "card stat" }, el("strong", { text: value }), el("span", { text: label }),
      sub ? el("span", { class: "caption", text: sub }) : null);
  }

  function table(node, head, rows) {
    node.innerHTML = "";
    if (!rows.length) return;
    node.append(el("div", { class: "table-wrap" }, el("table", {},
      el("thead", {}, el("tr", {}, head.map((h) => el("th", { text: h })))),
      el("tbody", {}, rows.map((r) => el("tr", {}, r.map((c) => el("td", { text: c }))))))));
  }

  PP.getProgress(uid).then((p) => {
    const ats = p.ats_history.filter((a) => a.score != null);
    const ints = p.interview_trend.filter((i) => i.avg != null);
    const last = (arr, k) => (arr.length ? arr[arr.length - 1][k] : null);
    const delta = ats.length > 1 ? ats.at(-1).score - ats[0].score : null;

    $("#stats").append(
      stat(last(ats, "score") ?? "–", "latest ATS score", delta != null ? `${delta >= 0 ? "+" : ""}${delta} since your first` : null),
      stat(p.plan_completion != null ? Math.round(p.plan_completion * 100) + "%" : "–", "of your plan done"),
      stat(last(ints, "avg") != null ? `${last(ints, "avg")}/5` : "–", "last interview", `${ints.length} graded session${ints.length === 1 ? "" : "s"}`));

    // Guardrail triggers, shown only when there were any (blocked messages, capped answers, flagged resumes).
    const guards = Object.entries(p.guard_events || {});
    if (guards.length) {
      const names = { jailbreak: "blocked jailbreak", off_topic: "off-topic", grader_injection: "capped answer",
        resume_injection: "flagged resume", rate_limit: "rate limited" };
      $("#stats").after(el("p", { class: "caption", style: "margin:-.25rem 0 1rem",
        text: "Safety checks triggered: " + guards.map(([k, n]) => `${n} ${names[k] || k}`).join(", ") + "." }));
    }

    UI.lineChart($("#ats-chart"), ats.map((a) => ({ x: UI.fmtDate(a.date), y: a.score })), { min: 0, max: 100, label: "ATS score over time" });
    table($("#ats-table"), ["Date", "Score"], ats.map((a) => [UI.fmtDateTime(a.date), String(a.score)]));
    UI.lineChart($("#int-chart"), ints.map((i) => ({ x: UI.fmtDate(i.date), y: i.avg, note: i.company })), { min: 0, max: 5, ticks: [0, 1, 2, 3, 4, 5], label: "Interview average over time" });
    table($("#int-table"), ["Date", "Company", "Average"], ints.map((i) => [UI.fmtDateTime(i.date), i.company, `${i.avg}/5`]));

    const weak = p.weak_topics || [];
    const top = Math.max(...weak.map((w) => w.weakness), 0.01);
    UI.barList($("#weak"), weak.map((w) => ({
      label: w.topic, value: w.weakness / top, text: `${Math.round(w.company_freq * 100)}%`, tone: "bad",
      title: `${w.reason} (asked in ${Math.round(w.company_freq * 100)}% of questions, you solved ${w.solved})`,
    })));
    if (weak.length) {
      $("#weak").append(el("p", { class: "caption", style: "margin:.75rem 0 0", text: "Bar length is the weakness score; the number is how often the company asks the topic. Hover a bar for details." }));
      $("#weak").append(el("div", { class: "stack", style: "margin-top:1rem" }, weak.map((w) =>
        el("div", { class: "small" }, el("strong", { text: w.topic + ": " }), el("span", { class: "muted", text: `${w.reason} You have solved ${w.solved}.` })))));
    }
  }).catch((e) => { $("#stats").append(el("div", { class: "banner banner-bad", text: `Could not load progress (${e.message}). Check that the API is running, then reload.` })); });
})();
