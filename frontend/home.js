// Home page: onboarding form for new students, quick links and a countdown for returning ones.

(() => {
  const { $, el, toast } = UI;
  const form = $("#profile-form");
  const params = new URLSearchParams(location.search);
  let profile = null;

  const list = (s) => String(s || "").split(",").map((x) => x.trim()).filter(Boolean);

  // Several target companies: chips plus a searchable list from the knowledge base.
  const companies = UI.multiPick(form.elements.target_companies, { placeholder: "Search or type, e.g. TCS, Zoho…", label: "Target companies" });

  function fillForm(p) {
    for (const [k, v] of Object.entries(p)) {
      const f = form.elements[k];
      if (f) f.value = Array.isArray(v) ? v.join(", ") : v ?? "";
    }
    companies.sync();
  }

  function readForm() {
    const f = form.elements, opt = (name) => f[name].value.trim() || null;
    return {
      user_id: f.user_id.value.trim(), name: f.name.value.trim(), branch: f.branch.value.trim(),
      grad_year: Number(f.grad_year.value), target_companies: list(f.target_companies.value),
      target_roles: list(f.target_roles.value), placement_date: f.placement_date.value,
      hours_per_day: Number(f.hours_per_day.value),
      github_username: opt("github_username"), leetcode_username: opt("leetcode_username"), codeforces_handle: opt("codeforces_handle"),
    };
  }

  function showHome(p) {
    profile = p;
    $("#onboarding").classList.add("hidden");
    $("#home").classList.remove("hidden");
    $("#greeting").textContent = `Hi ${p.name.split(" ")[0]}.`;
    $("#targets").textContent = `Preparing for ${p.target_companies.join(", ")} · ${p.target_roles.join(", ")}`;
    const days = Math.ceil((new Date(p.placement_date + "T00:00:00") - new Date()) / 86400000);
    $("#countdown").textContent = days > 0 ? `${days} day${days === 1 ? "" : "s"} to placements` : "Placement day is here. Good luck!";
  }

  function showForm(editing) {
    $("#home").classList.add("hidden");
    $("#onboarding").classList.remove("hidden");
    $("#form-title").textContent = editing ? "Edit your profile." : "Prepare for placements with a plan that knows your company.";
    $("#cancel-edit").classList.toggle("hidden", !editing);
    $("#load-existing")?.classList.toggle("hidden", !!editing);
    form.elements.user_id.readOnly = !!editing;
    $("#save").textContent = editing ? "Save Changes" : "Create Profile";
    if (!editing && !form.elements.grad_year.value) {
      form.elements.grad_year.value = new Date().getFullYear() + 1;
      const d = new Date(); d.setDate(d.getDate() + 45);
      form.elements.placement_date.value = d.toISOString().slice(0, 10);
    }
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const invalid = [...form.elements].find((f) => f.willValidate && !f.checkValidity());
    if (invalid) { invalid.focus(); invalid.reportValidity(); return; }
    const btn = $("#save");
    UI.busy(btn, true, " Saving");
    try {
      const saved = await PP.saveProfile(readForm());
      UI.setUserId(saved.user_id);
      const next = params.get("next");
      if (next && /^[a-z]+\.html$/.test(next)) { location.href = next; return; }
      document.querySelector(".nav")?.remove(); UI.nav();
      showHome(saved);
      toast("Profile saved");
    } catch (err) {
      toast(`Could not save (${err.message}). Check the highlighted fields and try again.`, "bad");
    } finally { UI.busy(btn, false); }
  });

  $("#edit-profile").addEventListener("click", () => { fillForm(profile); showForm(true); });
  $("#cancel-edit").addEventListener("click", () => showHome(profile));
  $("#switch-user").addEventListener("click", () => {
    UI.setUserId(null); form.reset(); document.querySelector(".nav")?.remove(); UI.nav(); showForm(false);
  });
  $("#load-existing").addEventListener("click", async (e) => {
    const id = form.elements.user_id.value.trim();
    if (!id) { form.elements.user_id.focus(); toast("Type your username first, then load it"); return; }
    UI.busy(e.currentTarget, true);
    try {
      const p = await PP.getProfile(id);
      UI.setUserId(p.user_id); document.querySelector(".nav")?.remove(); UI.nav(); showHome(p);
    } catch { toast(`No profile called “${id}” yet. Fill in the form to create it.`, "bad"); }
    finally { UI.busy(e.currentTarget, false); }
  });

  // Company list from the knowledge base.
  PP.companies().then((names) => companies.setOptions(names)).catch(() => {});

  let dirty = false;
  form.addEventListener("input", () => { dirty = true; });
  form.addEventListener("submit", () => { dirty = false; });
  UI.guardUnsaved(() => dirty && !$("#onboarding").classList.contains("hidden"));

  // Wait for the server to say who is signed in, so a signed-out visitor never sees the form flash by.
  UI.session.then((acct) => {
    if (UI.store("pp_auth") === "on" && !acct) return;            // being sent to the login page
    if (acct?.role === "teacher") { location.replace("teacher.html"); return; }
    UI.nav();
    if (acct) {  // signed in: the account decides the username, and "switch profile" becomes "sign out"
      form.elements.user_id.value = acct.user_id;
      form.elements.user_id.closest("label").classList.add("hidden");
      form.elements.name.value = acct.name;
      $("#load-existing").remove();
      // Edit Profile and Sign Out live in the account menu (the name, top right) once logins are on.
      $("#home-actions").remove();
      document.addEventListener("click", (e) => {   // already on this page: open the form without a reload
        const a = e.target.closest('.acct-menu a[href="index.html?edit=1"]');
        if (!a || !profile) return;
        e.preventDefault();
        document.querySelector(".acct.open .acct-btn")?.click();
        fillForm(profile); showForm(true); scrollTo({ top: 0 });
      });
    }
    const id = UI.userId();
    if (!id) { showForm(false); return; }
    PP.getProfile(id).then((p) => {
      showHome(p);
      if (params.get("edit")) { fillForm(p); showForm(true); }   // "Edit Profile" in the account menu
    }).catch(() => { if (!acct) UI.setUserId(null); showForm(false); });
  });
})();
