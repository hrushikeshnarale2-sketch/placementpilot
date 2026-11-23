// Resume page: upload, choose a JD, run the resume agent, then draw the ATS report it saved.

(() => {
  const { $, el, toast, md } = UI;
  const uid = UI.requireUser();
  if (!uid) return;
  UI.nav();

  const BREAKDOWN = [["keyword", "Keywords", 40], ["semantic", "Meaning match", 25], ["section", "Sections", 15],
    ["impact", "Numbers in bullets", 10], ["format", "Format", 10]];
  let profile = {}, uploadedNow = false;
  const status = (t) => { $("#status").textContent = t; };
  const showMode = (v) => {
    $("#jd-kb").classList.toggle("hidden", v !== "kb");
    $("#jd-paste").classList.toggle("hidden", v !== "paste");
  };
  // The JD source tab lives in the URL (?jd=paste) so a reload or shared link keeps it.
  if (UI.param("jd") === "paste") { $("#jd-mode").dataset.value = "paste"; showMode("paste"); }
  const mode = UI.segmented($("#jd-mode"), (v) => { showMode(v); UI.param("jd", v === "paste" ? "paste" : null); });

  // ---------- upload ----------
  const drop = $("#drop"), file = $("#file");
  async function upload(f) {
    if (!/\.(pdf|docx)$/i.test(f.name)) return toast("That file type isn’t supported. Choose a PDF or DOCX file.", "bad");
    $("#file-label").textContent = "Uploading " + f.name + "…";
    try {
      const r = await PP.uploadResume(uid, f);
      uploadedNow = true;
      $("#file-label").textContent = "✓ " + f.name;
      if (r.warning) toast(r.warning, "bad"); else toast("Resume uploaded");
    } catch (e) { $("#file-label").textContent = "Choose a PDF or DOCX"; toast(`Upload failed: ${e.message}`, "bad"); }
  }
  file.addEventListener("change", () => file.files[0] && upload(file.files[0]));
  ["dragenter", "dragover"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", (e) => e.dataTransfer.files[0] && upload(e.dataTransfer.files[0]));

  // ---------- report ----------
  function renderAts(r, notes) {
    if (!r) return;
    $("#report").classList.remove("hidden");
    UI.ring($("#gauge"), r.score / 100, String(r.score), "out of 100", UI.scoreTone(r.score));
    $("#jd-source").textContent = r.jd_source ? "JD: " + r.jd_source.replace(/^https?:\/\//, "").slice(0, 40) : "";
    UI.barList($("#breakdown"), BREAKDOWN.map(([k, label, w]) => {
      const v = r.breakdown?.[k] ?? 0;
      return { label: `${label} (${w}%)`, value: v / 100, text: String(Math.round(v)), tone: UI.scoreTone(v) };
    }));
    const chips = (node, items, cls) => { node.innerHTML = ""; node.append(...(items.length ? items.map((k) => el("span", { class: "chip " + cls, text: k })) : [el("span", { class: "small muted", text: "None" })])); };
    chips($("#missing"), r.missing_keywords || [], "chip-bad");
    chips($("#matched"), r.matched_keywords || [], "chip-good");

    const bullets = r.rewritten_bullets || [];
    $("#bullets-card").classList.toggle("hidden", !bullets.length);
    $("#bullets").innerHTML = "";
    for (const b of bullets) {
      $("#bullets").append(el("div", { class: "inline-card", style: "margin:0 0 .75rem" },
        el("div", { class: "caption", text: "Before" }), el("p", { class: "muted", style: "margin:.125rem 0 .5rem;text-decoration:line-through;text-decoration-color:var(--text-3)", text: b.original }),
        el("div", { class: "caption", text: "After" }), el("p", { style: "margin:.125rem 0 .375rem;font-weight:500", text: b.improved }),
        b.reason ? el("p", { class: "caption", style: "margin:0", text: b.reason }) : null,
        el("div", { class: "row row-end" }, el("button", { class: "btn btn-sm", type: "button", text: "Copy", "aria-label": "Copy improved bullet",
          onclick: () => navigator.clipboard.writeText(b.improved).then(() => toast("Copied"), () => toast("Copy failed. Select the text and copy it by hand.", "bad")) }))));
    }
    const sugg = r.suggestions || [];
    $("#suggestions-card").classList.toggle("hidden", !sugg.length);
    $("#suggestions").innerHTML = ""; $("#suggestions").append(...sugg.map((s) => el("li", { text: s })));
    if (notes) { $("#notes-card").classList.remove("hidden"); $("#notes").innerHTML = md(notes); }
  }

  function renderGithub(g) {
    if (!g || g.error) return;
    $("#gh-empty").classList.add("hidden"); $("#gh-report").classList.remove("hidden");
    $("#gh-user").textContent = `@${g.username} · ${g.public_repos} public repos`;
    UI.barList($("#gh-langs"), Object.entries(g.top_languages || {}).slice(0, 6).map(([l, v]) => ({
      label: l, value: v > 1 ? v / 100 : v, text: `${Math.round(v > 1 ? v : v * 100)}%` })));
    $("#gh-repos").innerHTML = "";
    $("#gh-repos").append(...(g.recommended_repos || []).map((r) => el("div", { class: "inline-card" },
      el("div", { class: "row" }, el("a", { href: r.url, target: "_blank", rel: "noopener", text: r.name, style: "font-weight:600" }),
        el("span", { class: "spacer" }), el("span", { class: "caption", text: `★ ${r.stars ?? 0}` })),
      el("p", { class: "small muted", style: "margin:.25rem 0 0", text: r.why }))));
    const fillList = (box, ul, items) => { $(box).classList.toggle("hidden", !items?.length); $(ul).innerHTML = ""; $(ul).append(...(items || []).map((i) => el("li", { text: i }))); };
    fillList("#gh-warnings-box", "#gh-warnings", g.warnings);
    fillList("#gh-ideas-box", "#gh-ideas", g.project_ideas);
  }

  async function refresh(notes) {
    try {
      const p = await PP.getProgress(uid);
      renderAts(p.latest_ats, notes);
      renderGithub(p.latest_github);
      return p;
    } catch (e) { toast(`Could not load reports (${e.message}). Check that the API is running, then reload.`, "bad"); }
  }

  // ---------- actions ----------
  $("#score").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    let message, action;
    if (mode.value === "paste") {
      const jd = $("#jd-text").value.trim();
      if (jd.length < 80) { $("#jd-text").focus(); return toast("Paste the full job description first (at least a few lines)"); }
      message = `Score my resume against this job description:\n\n${jd}`;
      action = { kind: "ats", jd_text: jd };
    } else {
      const company = $("#company").value.trim() || profile.target_companies?.[0] || "";
      const role = $("#role").value.trim() || profile.target_roles?.[0] || "Software Engineer";
      message = `Score my resume against the ${company} ${role} job description and rewrite my weakest bullets.`;
      action = { kind: "ats", company: company || null, role };
    }
    if (uploadedNow) message += " I just uploaded a new resume, so parse it again first.";
    UI.busy(btn, true, " Scoring");
    status("Starting…");
    const before = (await PP.getProgress(uid).catch(() => ({}))).ats_history?.length || 0;
    try {
      const { messages } = await UI.runTurn(message, status, action);
      const notes = messages.filter((m) => m.agent === "resume").map((m) => m.content).join("\n\n");
      const p = await refresh(notes);
      uploadedNow = false;
      if ((p?.ats_history?.length || 0) > before) { status(""); $("#report").scrollIntoView({ behavior: "smooth", block: "start" }); }
      else {
        status("");
        $("#report").classList.remove("hidden");
        $("#notes-card").classList.remove("hidden"); $("#notes-card").open = true;
        $("#notes").innerHTML = md(notes || messages.map((m) => m.content).join("\n\n") || "No reply.");
        toast("No new score this time. Open “Coach’s Notes” to see why.");
      }
    } catch (err) { status(""); toast(`Scoring failed (${err.message}). Upload your resume and try again.`, "bad"); }
    finally { UI.busy(btn, false); }
  });

  // ---------- live openings (Adzuna) ----------
  const money = (n) => "₹" + Math.round(n / 100000 * 10) / 10 + " L";
  function renderJobs(r) {
    $("#jobs-empty").classList.add("hidden");
    $("#jobs-note").classList.toggle("hidden", !r.note);
    $("#jobs-note").textContent = r.note || "";
    $("#jobs-caption").textContent = `${r.count ?? r.jobs.length} found · Adzuna, India · snippets only, open a posting for the full JD`;
    $("#jobs-list").innerHTML = "";
    if (!r.jobs.length) { $("#jobs-list").append(el("p", { class: "small muted", text: "No open postings found for that search." })); return; }
    $("#jobs-list").append(...r.jobs.map((j) => {
      const pay = j.salary_min && !j.salary_predicted ? ` · ${money(j.salary_min)}${j.salary_max && j.salary_max !== j.salary_min ? "–" + money(j.salary_max) : ""}` : "";
      return el("div", { class: "inline-card" },
        el("div", { class: "row" }, el("a", { href: j.url, target: "_blank", rel: "noopener noreferrer", text: j.title, style: "font-weight:600" }),
          el("span", { class: "spacer" }), el("span", { class: "caption", text: j.posted })),
        el("p", { class: "small", style: "margin:.125rem 0 0", text: [j.company, j.location].filter(Boolean).join(" · ") + pay }),
        j.snippet ? el("p", { class: "small muted", style: "margin:.25rem 0 0", text: j.snippet }) : "");
    }));
  }
  $("#jobs").addEventListener("click", async (e) => {
    const role = $("#role").value.trim() || profile.target_roles?.[0] || "";
    const company = $("#company").value.trim() || profile.target_companies?.[0] || "";
    if (!role) { toast("Enter a role above first, e.g. Software Engineer"); $("#role").focus(); return; }
    const btn = e.currentTarget; btn.disabled = true; status("Looking for live openings…");
    try { renderJobs(await PP.liveJobs(role, company)); status(""); }
    catch (err) { status(""); toast(err.message, "bad"); }
    finally { btn.disabled = false; }
  });

  $("#github").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    if (!profile.github_username) { toast("Add your GitHub username on the Home page (Edit Profile) first"); return; }
    UI.busy(btn, true, " Analyzing");
    const before = JSON.stringify((await PP.getProgress(uid).catch(() => ({}))).latest_github || null);
    try {
      const { messages } = await UI.runTurn(`Analyze my GitHub profile (${profile.github_username}) and tell me which projects to highlight for ${profile.target_roles?.[0] || "my target role"}.`, status);
      status("");
      const p = await refresh();
      // A failed lookup (wrong username, rate limit, no network) saves no report, so say why instead of doing nothing.
      if (JSON.stringify(p?.latest_github || null) === before) {
        const why = messages.filter((m) => m.agent === "resume").map((m) => m.content).join(" ").slice(0, 220);
        toast(why || "GitHub analysis returned nothing. Check the username on your profile and try again.", "bad");
      }
    } catch (err) { status(""); toast(`GitHub analysis failed (${err.message}). Check the username on your profile and try again.`, "bad"); }
    finally { UI.busy(btn, false); }
  });

  const companyPick = UI.pickOne($("#company"));
  PP.companies().then((n) => companyPick.setOptions(n)).catch(() => {});
  PP.getProfile(uid).then((p) => {
    profile = p;
    $("#company").placeholder = p.target_companies?.[0] || "TCS";
    $("#role").placeholder = p.target_roles?.[0] || "Software Engineer";
    if (p.github_username) $("#gh-user").textContent = "@" + p.github_username;
  }).catch(() => {});
  refresh();
})();
