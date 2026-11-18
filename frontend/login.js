// Login page: sign in, or create a student or teacher account.

(() => {
  const { $ } = UI;
  const form = $("#auth-form"), f = form.elements;
  let mode = "in", role = "student";
  const hero = $("#brand");
  buildLogo(hero);
  document.body.append(UI.themeToggle(true));

  const home = (acct) => (acct.role === "teacher" ? "teacher.html" : "index.html");

  // Already signed in (or logins are off on this server): nothing to do here.
  UI.session.then((acct) => {
    // Already signed in but not verified (e.g. an older account): no code may exist yet, so ask for one.
    // A 429 only means a code went out in the last minute, which is fine.
    if (acct && acct.verified === false) { showVerify(acct); PP.resendCode().catch(() => {}); }
    else if (acct) location.replace(home(acct));
    else if (UI.store("pp_auth") === "off") location.replace("index.html");
  });

  // ---- email code step ----
  const vform = $("#verify-form"), vbox = $("#verify-error"), vnote = $("#verify-note");
  let verifying = null;
  const say = (box, text) => { box.textContent = text; box.classList.toggle("hidden", !text); };
  function showVerify(acct, sent = true) {
    verifying = acct;
    form.classList.add("hidden");
    vform.classList.remove("hidden");
    $("#verify-email").textContent = acct.email;
    say(vbox, sent ? "" : acct.mail_error || "The email could not be sent. Press Send a New Code.");
    vform.elements.code.focus();
  }
  vform.addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = vform.elements.code;
    input.value = input.value.replace(/\D/g, "");
    if (!input.checkValidity()) { say(vbox, "Enter the 6 digits from the email."); input.focus(); return; }
    const btn = $("#verify-submit");
    UI.busy(btn, true, " Checking");
    try {
      const acct = await PP.verifyEmail(input.value);
      UI.remember(acct);
      await launch(hero);
      location.href = home(acct);
    } catch (err) {
      say(vbox, err.message);
      UI.busy(btn, false);
    }
  });
  $("#resend").addEventListener("click", async () => {
    const btn = $("#resend");
    UI.busy(btn, true, " Sending");
    try {
      const r = await PP.resendCode();
      say(vbox, r.code_sent ? "" : r.mail_error || "");
      say(vnote, r.code_sent ? `A new code is on its way to ${verifying.email}.` : "");
    } catch (err) { say(vbox, err.message); say(vnote, ""); }
    UI.busy(btn, false);
  });
  $("#verify-out").addEventListener("click", () => UI.signOut());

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
      if (acct.verified === false) { UI.busy(btn, false); showVerify(acct, acct.code_sent !== false); return; }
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

  const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  // The layout scales with the screen (root font size), so measure in rem at run time.
  const rem = () => parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
  const STAGE = 6.5 * rem();  // .lh-stage is 6.5rem square

  /** First visit this browser session: the intro plays large in the middle of the screen, then the
   *  logo glides up into its place and the form arrives (CSS delays for those live in .is-splash). */
  function splash(box) {
    try {
      if (calm() || sessionStorage.getItem("pp_splash")) return;
      sessionStorage.setItem("pp_splash", "1");
    } catch { return; }
    const auth = box.closest(".auth"), stage = box.querySelector(".lh-stage");
    const r = stage.getBoundingClientRect(), vw = innerWidth, vh = innerHeight;
    const s = Math.min(2.4, (vw * 0.5) / STAGE, (vh * 0.42) / STAGE);
    const big = `translate(${vw / 2 - (r.left + r.width / 2)}px, ${vh / 2 - (r.top + r.height / 2)}px) scale(${s})`;
    auth.classList.add("is-splash");
    document.documentElement.classList.add("lh-busy");
    stage.animate([
      { transform: big }, { transform: big, offset: 0.62, easing: "cubic-bezier(.65,0,.35,1)" }, { transform: "none" },
    ], { duration: 2900 }).finished.finally(() => document.documentElement.classList.remove("lh-busy"));
  }

  // The same six shapes as a plane seen from above, nose up: knot -> tail, tie -> fuselage,
  // big wings -> main wings, small wings -> tailplane. Point counts match the logo shapes.
  const PLANE = [
    "95,176 105,176 106,152 94,152",
    "92,150 108,150 110,50 100,14 90,50",
    "90,76 90,102 16,120 12,106",
    "110,76 110,102 184,120 188,106",
    "92,136 92,152 64,162 66,150",
    "108,136 108,152 136,162 134,150",
  ];
  const nums = (pts) => pts.trim().split(/[\s,]+/).map(Number);
  const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);

  /** Signed in: the logo grows in the middle, turns into a plane, flies to where the home page
   *  shows the logo (top left of the nav bar) and lands back as the logo. */
  function launch(box) {
    if (calm()) return Promise.resolve();
    scrollTo({ top: 0, behavior: "instant" });
    document.documentElement.classList.add("lh-busy");
    box.classList.add("is-launch");
    const stage = box.querySelector(".lh-stage");
    const polys = [...box.querySelectorAll(".lh-fill polygon")];
    const logo = polys.map((p) => nums(p.getAttribute("points"))), plane = PLANE.map(nums);
    const r = stage.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    const vw = document.documentElement.clientWidth, vh = innerHeight;
    // Home page nav: 72rem column, 1rem padding, 1.75rem mark, 3.25rem bar.
    const u = rem(), tx = Math.max(0, (vw - 72 * u) / 2) + u + 0.875 * u, ty = 1.625 * u;
    const mx = vw / 2, my = vh * 0.42, S = Math.min(2.2, (vw * 0.45) / STAGE), k = (1.75 * u) / STAGE;
    const heading = (Math.atan2(ty - my, tx - mx) * 180) / Math.PI + 90;   // nose points up at 0deg
    const at = (x, y, a, sc) => ({ transform: `translate(${x - cx}px, ${y - cy}px) rotate(${a}deg) scale(${sc})` });
    const D = 1900;
    const flight = stage.animate([
      { ...at(cx, cy, 0, 1), easing: "cubic-bezier(.3,.7,.3,1)" },
      { ...at(mx, my, 0, S), offset: 0.26 },
      { ...at(mx, my, 0, S), offset: 0.46, easing: "cubic-bezier(.5,0,.3,1)" },
      { ...at(mx + 12, my + 10, heading, S * 0.92), offset: 0.58, easing: "cubic-bezier(.55,0,.75,.4)" },
      { ...at(tx, ty, heading, k * 1.15), offset: 0.9, easing: "ease-out" },
      { ...at(tx, ty, 0, k) },
    ], { duration: D, fill: "forwards" });

    // Morph the shapes: logo -> plane while it hangs in the middle, plane -> logo as it lands.
    const t0 = performance.now();
    const shape = (from, to, t) => polys.forEach((p, i) =>
      p.setAttribute("points", from[i].map((v, j) => (v + (to[i][j] - v) * t).toFixed(1)).join(" ")));
    const frame = (now) => {
      const u = (now - t0) / D;
      if (u < 0.86) shape(logo, plane, ease(Math.min(1, Math.max(0, (u - 0.2) / 0.26))));
      else shape(plane, logo, ease(Math.min(1, (u - 0.86) / 0.14)));
      if (u < 1) requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
    return flight.finished.then(() => shape(plane, logo, 1));
  }

  splash(hero);   // last, once the constants above exist; still runs before the first paint
})();
