// Login page: sign in, or create a student or teacher account.

(() => {
  const { $ } = UI;
  const form = $("#auth-form"), f = form.elements;
  let mode = "in", role = "student";
  $("#brand").innerHTML = UI.brand();

  const home = (acct) => (acct.role === "teacher" ? "teacher.html" : "index.html");

  // Already signed in (or logins are off on this server): nothing to do here.
  UI.session.then((acct) => {
    if (acct) location.replace(home(acct));
    else if (UI.store("pp_auth") === "off") location.replace("index.html");
  });

  function render() {
    const up = mode === "up";
    $("#title").textContent = up ? "Create your account." : "Welcome back.";
    $("#subtitle").textContent = up ? "It takes a minute. Your data stays with your account." : "Sign in to pick up where you left off.";
    $("#signup-only").classList.toggle("hidden", !up);
    $("#pw-hint").classList.toggle("hidden", !up);
    $("#code-row").classList.toggle("hidden", !(up && role === "teacher"));
    $("#submit").textContent = up ? "Create Account" : "Sign In";
    f.password.autocomplete = up ? "new-password" : "current-password";
    f.name.required = up;
    f.teacher_code.required = up && role === "teacher";
    $("#error").classList.add("hidden");
  }
  const roleSeg = UI.segmented($("#role"), (v) => { role = v; render(); });
  // The role control is hidden at first, so its sliding thumb is measured again once it shows.
  UI.segmented($("#mode"), (v) => { mode = v; render(); if (v === "up") roleSeg.select(role, false); });
  render();

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const invalid = [...f].find((x) => x.willValidate && !x.closest(".hidden") && !x.checkValidity());
    if (invalid) { invalid.focus(); invalid.reportValidity(); return; }
    const btn = $("#submit");
    UI.busy(btn, true, mode === "up" ? " Creating" : " Signing in");
    try {
      const email = f.email.value.trim(), password = f.password.value;
      const acct = mode === "up"
        ? await PP.signUp({ name: f.name.value.trim(), email, password, role, teacher_code: role === "teacher" ? f.teacher_code.value : null })
        : await PP.signIn(email, password);
      UI.remember(acct);
      location.href = home(acct);
    } catch (err) {
      const box = $("#error");
      box.textContent = /^HTTP |^\[/.test(err.message) ? "That did not work. Check the fields and try again." : err.message;
      box.classList.remove("hidden");
      UI.busy(btn, false);
    }
  });
})();
