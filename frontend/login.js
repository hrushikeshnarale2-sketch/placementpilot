// Login page: sign in, or create a student or teacher account.

(() => {
  const { $ } = UI;
  const form = $("#auth-form"), f = form.elements;
  let mode = "in", role = "student";
  const hero = $("#brand");
  buildLogo(hero);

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
      await launch(hero);
      location.href = home(acct);
    } catch (err) {
      const box = $("#error");
      box.textContent = /^HTTP |^\[/.test(err.message) ? "That did not work. Check the fields and try again." : err.message;
      box.classList.remove("hidden");
      UI.busy(btn, false);
    }
  });

  // ---- animated logo ----

  /** Build the login logo from the site's own mark and wordmark: filled shapes, outline copies
   *  that draw in first, a sheen clipped to the mark, and the light layers behind it. */
  function buildLogo(box) {
    const tmp = document.createElement("div");
    tmp.innerHTML = UI.brand();
    const [mark, word] = tmp.querySelectorAll("svg");
    const polys = [...mark.querySelectorAll("polygon")].map((p, i) => ({
      points: p.getAttribute("points"), cls: p.parentNode.getAttribute("fill") === "currentColor" ? "body" : "wing", i,
    }));
    const shapes = (extra = "") => polys.map((p) =>
      `<polygon class="${p.cls}" points="${p.points}" style="--i:${p.i}" ${extra}/>`).join("");
    box.innerHTML = `
      <div class="lh-stage">
        <div class="lh-rays"></div><div class="lh-halo"></div>
        <svg class="lh-mark" viewBox="0 0 200 200" aria-hidden="true">
          <defs>
            <clipPath id="lh-clip">${shapes('transform="translate(0 5)"')}</clipPath>
            <linearGradient id="lh-shine" x1="0" x2="1">
              <stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".75"/>
              <stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
          </defs>
          <g transform="translate(0 5)">
            <g class="lh-fill">${shapes()}</g>
            <g class="lh-line">${shapes('pathLength="1"')}</g>
          </g>
          <g clip-path="url(#lh-clip)"><rect class="lh-sheen" x="0" y="-20" width="70" height="240" fill="url(#lh-shine)" transform-origin="35 100" style="rotate:18deg"/></g>
        </svg>
        <div class="lh-streak"></div>
      </div>`;
    word.classList.replace("brand-word", "lh-word");
    word.setAttribute("aria-hidden", "true");
    word.removeAttribute("role");
    box.append(word);

    // The light leans toward the pointer (eased, so it drifts rather than snaps).
    if (matchMedia("(pointer: fine) and (prefers-reduced-motion: no-preference)").matches) {
      let tx = 0, ty = 0, x = 0, y = 0, raf = 0;
      const tick = () => {
        x += (tx - x) * 0.08; y += (ty - y) * 0.08;
        box.style.setProperty("--lx", x.toFixed(3)); box.style.setProperty("--ly", y.toFixed(3));
        raf = Math.abs(tx - x) + Math.abs(ty - y) > 0.002 ? requestAnimationFrame(tick) : 0;
      };
      addEventListener("pointermove", (e) => {
        const r = box.getBoundingClientRect();
        tx = Math.max(-1, Math.min(1, (e.clientX - (r.left + r.width / 2)) / (innerWidth / 2)));
        ty = Math.max(-1, Math.min(1, (e.clientY - (r.top + r.height / 3)) / (innerHeight / 2)));
        if (!raf) raf = requestAnimationFrame(tick);
      }, { passive: true });
    }
    // While someone is typing, the glow leans in.
    form.addEventListener("focusin", () => box.classList.add("is-active"));
    form.addEventListener("focusout", () => setTimeout(() => box.classList.toggle("is-active", form.contains(document.activeElement)), 0));
  }

  /** Signed in: let the mark take off before the page changes (skipped for reduced motion). */
  function launch(box) {
    const onScreen = box.getBoundingClientRect().bottom > 0;   // the long sign-up form may have scrolled it away
    if (!onScreen || matchMedia("(prefers-reduced-motion: reduce)").matches) return Promise.resolve();
    box.classList.add("is-launch");
    return new Promise((r) => setTimeout(r, 650));
  }
})();
