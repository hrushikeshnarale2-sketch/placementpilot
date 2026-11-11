// Teacher view: one row per student with the headline numbers, and a link to each student's progress page.

(() => {
  const { $, el } = UI;
  const acct = UI.account();
  if (!acct) { UI.session.then((a) => { if (a) location.reload(); }); return; }  // signed out -> session redirects
  if (acct.role !== "teacher") { location.replace("index.html"); return; }
  UI.nav();

  const dash = (v, fmt = String) => (v === null || v === undefined ? "–" : fmt(v));
  let students = [];

  function draw() {
    const q = $("#search").value.trim().toLowerCase();
    const rows = students.filter((s) => !q || [s.name, s.email, s.branch, ...(s.target_companies || [])].join(" ").toLowerCase().includes(q));
    const list = $("#list");
    list.innerHTML = "";
    if (!students.length) {
      list.append(el("div", { class: "empty" }, el("h3", { text: "No Students Yet" }),
        el("p", { text: "Students appear here as soon as they create an account on this site." })));
      return;
    }
    if (!rows.length) { list.append(el("p", { class: "muted", text: "No student matches that search." })); return; }
    list.append(el("div", { class: "table-wrap" }, el("table", {},
      el("thead", {}, el("tr", {}, ["Student", "Branch", "Targets", "ATS", "Plan done", "Interviews", "Weak topics", ""].map((h) => el("th", { text: h })))),
      el("tbody", {}, rows.map((s) => el("tr", {},
        el("td", {}, el("strong", { text: s.name }), el("div", { class: "caption", text: s.email })),
        el("td", { text: dash(s.branch) }),
        el("td", { text: (s.target_companies || []).join(", ") || "–" }),
        el("td", { class: "num-cell", text: dash(s.ats_score) }),
        el("td", { class: "num-cell", text: dash(s.plan_completion, (v) => Math.round(v * 100) + "%") }),
        el("td", { class: "num-cell", text: s.interviews ? `${s.interviews}${s.interview_avg != null ? ` · ${s.interview_avg}/5` : ""}` : "–" }),
        el("td", { text: (s.weak_topics || []).join(", ") || "–" }),
        el("td", {}, el("a", { href: `progress.html?student=${encodeURIComponent(s.user_id)}&name=${encodeURIComponent(s.name)}`, text: "Open" }))))))));
  }

  $("#search").addEventListener("input", draw);
  PP.students().then((rows) => {
    students = rows;
    const scored = rows.filter((s) => s.ats_score != null);
    if (rows.length) {
      $("#summary").textContent = `${rows.length} student${rows.length === 1 ? "" : "s"}`
        + (scored.length ? ` · average ATS score ${Math.round(scored.reduce((a, s) => a + s.ats_score, 0) / scored.length)}` : "") + ".";
    }
    draw();
  }).catch((e) => { $("#list").append(el("div", { class: "banner banner-bad", text: `Could not load students (${e.message}). Reload to try again.` })); });
})();
