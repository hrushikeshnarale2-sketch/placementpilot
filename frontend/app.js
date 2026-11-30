// Shared UI helpers for every page: navigation, the current user, toasts, sheets, markdown and small charts.
// Load after api.js:  <script src="api.js"></script><script src="app.js"></script>

const UI = (() => {
  const USER_KEY = "pp_user_id";
  const PAGES = [
    ["index.html", "Home"], ["chat.html", "Chat"], ["resume.html", "Resume"],
    ["plan.html", "Plan"], ["interview.html", "Interview"], ["progress.html", "Progress"], ["forum.html", "Forum"],
  ];
  const AGENT_LABELS = {
    supervisor: "Supervisor", resume: "Resume agent", coding: "Coding agent", planner: "Planner",
    interview: "Interview coach", company_qa: "Company Q&A", assistant: "PlacementPilot",
  };

  // ---------- storage (wrapped: private windows can block it) ----------
  function store(key, value) {
    try {
      if (value === undefined) return localStorage.getItem(key);
      if (value === null) localStorage.removeItem(key); else localStorage.setItem(key, value);
    } catch { /* storage unavailable: the page still works for this visit */ }
    return value;
  }
  const userId = () => store(USER_KEY);
  const setUserId = (id) => store(USER_KEY, id);

  // ---------- account ----------
  // The server decides who may see what (session cookie). This cached copy only lets pages draw the right
  // name and links straight away; `session` then confirms it with the server on every page load.
  const account = () => { try { return JSON.parse(store("pp_account") || "null"); } catch { return null; } };
  /** Page files map to clean addresses: index.html is "/", chat.html is "/chat". */
  const pageUrl = (file) => (file === "index.html" ? "/" : "/" + file.replace(/\.html$/, ""));
  /** The current page as its file name ("chat.html"), whichever address it was opened by. */
  const currentPage = () => (location.pathname.split("/").pop() || "index").replace(/\.html$/, "") + ".html";
  const onLogin = /\/login(\.html)?$/.test(location.pathname);
  function remember(me) { store("pp_auth", "on"); store("pp_account", JSON.stringify(me)); setUserId(me.user_id); }
  function forget() { store("pp_account", null); setUserId(null); }
  const session = PP.me().then((me) => {
    if (!me.auth) { store("pp_auth", "off"); store("pp_account", null); return null; }  // logins switched off
    if (me.signedOut) { store("pp_auth", "on"); forget(); if (!onLogin) location.replace("/login"); return null; }
    remember(me);
    if (me.verified === false && !onLogin) location.replace("/login");  // the code screen is there
    return me;
  }).catch(() => account());  // server unreachable: keep what we had, the page will show its own error
  async function signOut() {
    try { await PP.signOut(); } catch { /* already signed out */ }
    forget();
    location.href = "/login";
  }
  /** A teacher opening /progress?student=<id> sees that student's numbers (read-only). */
  function viewedStudent() {
    const id = new URLSearchParams(location.search).get("student");
    return id && account()?.role === "teacher" ? id : null;
  }

  /** Pages other than Home need a profile; send the student to onboarding if there is none. */
  function requireUser() {
    const id = userId();
    if (store("pp_auth") === "on" && !account()) { location.replace("/login"); return null; }
    if (!id) { location.href = "/?next=" + encodeURIComponent(currentPage()); }
    return id;
  }

  // ---------- tiny DOM helper ----------
  function el(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v === undefined || v === null || v === false) continue;
      if (k === "class") node.className = v;
      else if (k === "text") node.textContent = v;
      else if (k === "html") node.innerHTML = v;
      else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
      else node.setAttribute(k, v === true ? "" : v);
    }
    for (const c of children.flat()) if (c !== null && c !== undefined && c !== false) node.append(c);
    return node;
  }
  const $ = (sel, root = document) => root.querySelector(sel);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // Brand logo (final logo and theme). The mark's body and the word "Pilot" follow the text colour.
  const MARK = '<svg class="brand-mark" viewBox="0 0 200 200" aria-hidden="true"><g transform="translate(0 5)"><g fill="currentColor"><polygon points="87,30 113,30 108,54 92,54"/><polygon points="91,61 109,61 119,146 100,174 81,146"/></g><g fill="#D97757"><polygon points="79,54 79,84 20,54.5 4,16.5"/><polygon points="121,54 121,84 180,54.5 196,16.5"/><polygon points="78,94 76,124 38,105 24,67"/><polygon points="122,94 124,124 162,105 176,67"/></g></g></svg>';
  const WORD = '<svg class="brand-word" viewBox="226 66 512 66" role="img" aria-label="PlacementPilot"><path fill="#D97757" d="M271.48 89.28C271.48 78.33 265.25 72.33 253.85 72.33H229.7V127H240.95V107.5H254.97C265.02 107.5 271.48 100.38 271.48 89.28ZM260.23 89.95C260.23 95.5 257.45 98.12 251.45 98.12H240.95V81.7H251.45C257.45 81.7 260.23 84.33 260.23 89.95Z M287.55 127V72.33H277.05V127Z M330.18 127V125.72C328.3 124 327.77 122.88 327.77 120.78V98.28C327.77 90.03 322.15 85.83 311.2 85.83C300.25 85.83 294.55 90.47 293.88 99.85H304C304.52 95.65 306.25 94.3 311.43 94.3C315.48 94.3 317.5 95.65 317.5 98.35C317.5 102.62 314.35 102.17 309.1 103.08L304.9 103.83C296.88 105.25 292.98 108.7 292.98 116.05C292.98 123.92 298.52 127.67 305.27 127.67C309.77 127.67 313.9 125.72 317.57 121.9C317.57 124 317.8 125.8 318.77 127ZM317.5 109.67C317.5 115.75 314.5 119.2 309.18 119.2C305.65 119.2 303.48 117.85 303.48 114.85C303.48 111.78 305.12 110.65 309.48 109.83L313.07 109.15C315.85 108.62 316.3 108.47 317.5 107.88Z M369.72 112.97H359.68C358.32 117.17 356.22 119.2 352.18 119.2C346.85 119.2 343.62 114.92 343.62 107.05C343.62 99.62 345.57 94.3 352.18 94.3C356.45 94.3 358.47 96.33 359.68 101.65H369.72C368.97 91.75 362.38 85.83 352.25 85.83C340.18 85.83 333.12 93.25 333.12 107.05C333.12 120.4 340.1 127.67 352.1 127.67C361.93 127.67 368.75 121.6 369.72 112.97Z M409.65 108.25C409.65 94.3 402.6 85.83 390.67 85.83C379.05 85.83 371.92 93.7 371.92 107.28C371.92 120.25 378.97 127.67 390.45 127.67C399.52 127.67 406.88 123.55 409.2 115.6H398.85C397.95 118.53 394.65 119.65 390.82 119.65C385.88 119.65 382.72 117.4 382.42 109.53H409.57ZM398.7 102.55H382.57C383.25 96.92 385.88 93.85 390.52 93.85C395.02 93.85 398.17 96.78 398.7 102.55Z M471.77 127V98.35C471.77 90.47 466.97 85.83 458.87 85.83C453.77 85.83 450.17 87.62 447.02 91.83C445.07 88 441.02 85.83 436 85.83C431.35 85.83 428.35 87.4 424.9 91.53V86.5H414.47V127H424.97V102.7C424.97 97.75 427.67 94.75 432.17 94.75C435.7 94.75 437.87 96.78 437.87 100V127H448.37V102.7C448.37 97.75 451.07 94.75 455.57 94.75C459.1 94.75 461.27 96.78 461.27 100V127Z M514.02 108.25C514.02 94.3 506.97 85.83 495.05 85.83C483.42 85.83 476.3 93.7 476.3 107.28C476.3 120.25 483.35 127.67 494.82 127.67C503.9 127.67 511.25 123.55 513.57 115.6H503.22C502.32 118.53 499.02 119.65 495.2 119.65C490.25 119.65 487.1 117.4 486.8 109.53H513.95ZM503.07 102.55H486.95C487.62 96.92 490.25 93.85 494.9 93.85C499.4 93.85 502.55 96.78 503.07 102.55Z M555.3 127V99.85C555.3 90.93 550.35 85.83 541.73 85.83C536.25 85.83 532.58 87.85 529.58 92.35V86.5H519.08V127H529.58V102.7C529.58 97.9 532.95 94.75 538.05 94.75C542.55 94.75 544.8 97.22 544.8 102.03V127Z M580.75 127V119.65C579.7 119.8 579.1 119.88 578.35 119.88C575.58 119.88 574.9 119.05 574.9 115.45V94.3H580.75V87.33H574.9V76.45H564.4V87.33H559.23V94.3H564.4V118.3C564.4 124.67 567.78 127.3 574.68 127.3C577 127.3 578.88 127.08 580.75 127Z"/><path class="pilot" d="M628.63 89.28C628.63 78.33 622.4 72.33 611 72.33H586.85V127H598.1V107.5H612.13C622.18 107.5 628.63 100.38 628.63 89.28ZM617.38 89.95C617.38 95.5 614.6 98.12 608.6 98.12H598.1V81.7H608.6C614.6 81.7 617.38 84.33 617.38 89.95Z M644.7 127V86.5H634.2V127ZM644.85 81.62V71.12H634.35V81.62Z M663.55 127V72.33H653.05V127Z M709.55 107.05C709.55 93.33 702.13 85.83 689.45 85.83C677.08 85.83 669.5 93.47 669.5 106.75C669.5 120.1 677.08 127.67 689.53 127.67C701.83 127.67 709.55 120.03 709.55 107.05ZM699.05 106.9C699.05 114.47 695.15 119.2 689.53 119.2C683.83 119.2 680 114.47 680 106.75C680 99.03 683.83 94.3 689.53 94.3C695.3 94.3 699.05 98.95 699.05 106.9Z M733.28 127V119.65C732.23 119.8 731.63 119.88 730.88 119.88C728.1 119.88 727.43 119.05 727.43 115.45V94.3H733.28V87.33H727.43V76.45H716.93V87.33H711.75V94.3H716.93V118.3C716.93 124.67 720.3 127.3 727.2 127.3C729.53 127.3 731.4 127.08 733.28 127Z"/></svg>';

  // ---------- navigation bar ----------
  // Line icons for the side menu (24x24, drawn with the current text colour).
  const PAGE_ICON = {
    "index.html": '<path d="M3 11.5 12 4l9 7.5"/><path d="M5.5 10v9.5h13V10"/><path d="M10 19.5v-5h4v5"/>',
    "chat.html": '<path d="M4 5.5h16v10H9l-5 4z"/><path d="M8 9.5h8M8 12.5h5"/>',
    "resume.html": '<path d="M6 3h8.5L19 7.5V21H6z"/><path d="M14 3v5h5M9 12h7M9 15.5h7"/>',
    "plan.html": '<rect x="4" y="5.5" width="16" height="15" rx="2"/><path d="M4 10h16M8.5 3.5v4M15.5 3.5v4"/>',
    "interview.html": '<path d="M4 5.5h16v10H9l-5 4z"/><path d="m9 10.5 2 2 4-4"/>',
    "progress.html": '<path d="M4 20V4M4 20h16"/><path d="m7.5 15 3.5-4 3 2.5 5-6"/>',
    "forum.html": '<path d="M3.5 5h11v8h-6l-3.5 3z"/><path d="M14.5 9h6v8.5l-3-2.5h-6.5v-2"/>',
    "teacher.html": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M18.5 20a6.5 6.5 0 0 0-2.5-5.1"/>',
  };
  const svg24 = (paths) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;

  function nav() {
    const here = currentPage();
    const acct = account();
    const pages = acct?.role === "teacher" ? [["teacher.html", "Students"], ["forum.html", "Forum"]] : PAGES;
    const id = userId();
    const menuBtn = el("button", { class: "nav-menu-btn", type: "button", "aria-label": "Open menu", "aria-expanded": "false",
      "aria-controls": "drawer", title: "Menu", html: svg24('<path d="M4.5 8.5h15M4.5 15.5h9"/>') });
    // Three columns: menu on the left, the logo in the exact centre (it opens Home), account and theme on the right.
    const bar = el("nav", { class: "nav", "aria-label": "Main" },
      el("div", { class: "nav-inner" },
        el("div", { class: "nav-side" }, menuBtn),
        el("a", { class: "brand", href: acct?.role === "teacher" ? "/teacher" : "/", translate: "no",
          "aria-label": "PlacementPilot home", html: MARK + WORD }),
        el("div", { class: "nav-side nav-end" },
          acct ? accountMenu(acct)
            : id ? el("span", { class: "chip user-pill", title: "Signed in as", translate: "no", text: id }) : null,
          themeToggle())));
    document.body.prepend(bar);
    drawer(menuBtn, pages, here);
    const skip = el("a", { class: "skip", href: "#main", text: "Skip to Content" });
    skip.addEventListener("click", (e) => { e.preventDefault(); const m = $("#main"); if (m) { m.focus(); m.scrollIntoView(); } });
    document.body.prepend(skip);
  }

  // ---------- side menu (drawer) ----------
  /** The page links live in a panel that slides in from the left, over a dimmed page.
   *  Close it with the X, the scrim, Escape, or by dragging it back to the left. */
  function drawer(button, pages, here) {
    const links = pages.map(([href, label]) => el("a", { class: "drawer-link", href: pageUrl(href), "aria-current": href === here ? "page" : null,
      html: `${svg24(PAGE_ICON[href] || "")}<span>${esc(label)}</span>` }));
    const closeBtn = el("button", { class: "nav-menu-btn", type: "button", "aria-label": "Close menu",
      html: svg24('<path d="M6 6l12 12M18 6 6 18"/>') });
    const panel = el("aside", { class: "drawer", id: "drawer", role: "dialog", "aria-modal": "true", "aria-label": "Pages", inert: "" },
      el("div", { class: "drawer-head" }, el("span", { class: "brand", translate: "no", html: MARK + WORD }), closeBtn),
      el("nav", { class: "drawer-links", "aria-label": "Pages" }, links));
    const scrim = el("div", { class: "scrim drawer-scrim", "aria-hidden": "true" });
    document.body.append(scrim, panel);

    const isOpen = () => panel.classList.contains("open");
    function setOpen(yes, { focus = true } = {}) {
      panel.style.transform = ""; panel.style.transition = "";
      panel.classList.toggle("open", yes);
      scrim.classList.toggle("show", yes);
      document.documentElement.classList.toggle("drawer-open", yes);
      button.setAttribute("aria-expanded", String(yes));
      panel.toggleAttribute("inert", !yes);
      if (focus) (yes ? (panel.querySelector('[aria-current="page"]') || links[0]) : button)?.focus({ preventScroll: true });
    }
    button.addEventListener("click", () => setOpen(!isOpen()));
    closeBtn.addEventListener("click", () => setOpen(false));
    scrim.addEventListener("click", () => setOpen(false));
    document.addEventListener("keydown", (e) => {
      if (!isOpen()) return;
      if (e.key === "Escape") { e.preventDefault(); setOpen(false); }
      if (e.key === "Tab") {  // keep the keyboard inside the open panel
        const f = [closeBtn, ...links], i = f.indexOf(document.activeElement);
        if (e.shiftKey && i <= 0) { e.preventDefault(); f[f.length - 1].focus(); }
        else if (!e.shiftKey && i === f.length - 1) { e.preventDefault(); f[0].focus(); }
      }
    });

    // Drag to close: the panel follows the finger 1:1, then finishes the way it was thrown.
    let start = null;
    panel.addEventListener("pointerdown", (e) => {
      if (!isOpen() || e.pointerType === "mouse") return;
      start = { x: e.clientX, y: e.clientY, t: performance.now(), dx: 0, id: e.pointerId, moved: false };
    });
    panel.addEventListener("pointermove", (e) => {
      if (!start || e.pointerId !== start.id) return;
      const dx = Math.min(0, e.clientX - start.x), dy = e.clientY - start.y;
      if (!start.moved && Math.abs(dx) < 10) return;          // ignore taps and small wobbles
      if (!start.moved && Math.abs(dy) > Math.abs(dx)) { start = null; return; }  // a vertical scroll, not a swipe
      if (!start.moved) { start.moved = true; panel.setPointerCapture(e.pointerId); panel.style.transition = "none"; }
      start.v = (dx - start.dx) / Math.max(1, performance.now() - (start.last || start.t));
      start.dx = dx; start.last = performance.now();
      panel.style.transform = `translateX(${dx}px)`;
      scrim.style.opacity = String(1 + dx / panel.offsetWidth);
    });
    const release = () => {
      if (!start) return;
      const { dx, moved, v = 0 } = start;
      start = null; scrim.style.opacity = "";
      if (!moved) return;
      setOpen(!(dx < -panel.offsetWidth * 0.35 || v < -0.5), { focus: false });
    };
    panel.addEventListener("pointerup", release);
    panel.addEventListener("pointercancel", release);
  }

  // ---------- account menu ----------
  const ICON = {
    user: '<path d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm-7 8a7 7 0 0 1 14 0"/>',
    chart: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    key: '<circle cx="8" cy="15" r="4"/><path d="m11 12 9-9M17 6l3 3M14 9l2 2"/>',
    out: '<path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 17l5-5-5-5M15 12H3"/>',
    devices: '<rect x="2" y="4" width="14" height="10" rx="1.5"/><path d="M6 18h6M18 8h3a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1h-3a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1Z"/>',
  };
  const icon = (k) => `<span class="tile tile-xs" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">${ICON[k]}</svg></span>`;
  const initials = (name) => name.trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toUpperCase() || "?";

  /** The name in the nav opens a menu: who is signed in, profile, password, and signing out. */
  function accountMenu(acct) {
    const student = acct.role !== "teacher";
    const btn = el("button", { class: "acct-btn", type: "button", "aria-haspopup": "menu", "aria-expanded": "false",
      "aria-controls": "acct-menu", title: `Signed in as ${acct.email}` },
      el("span", { class: "avatar", "aria-hidden": "true", text: initials(acct.name) }),
      el("span", { class: "acct-name", translate: "no", text: acct.name.split(" ")[0] }),
      el("span", { class: "acct-chev", "aria-hidden": "true", html: '<svg viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="m3 4.5 3 3 3-3"/></svg>' }));
    const item = (k, text, attrs) => el(attrs.href ? "a" : "button", { class: "acct-item", role: "menuitem", tabindex: "-1",
      ...(attrs.href ? {} : { type: "button" }), ...attrs, html: `${icon(k)}<span>${esc(text)}</span>` });
    const menu = el("div", { class: "acct-menu", id: "acct-menu", role: "menu", "aria-label": "Account" },
      el("div", { class: "acct-head" },
        el("span", { class: "avatar avatar-lg", "aria-hidden": "true", text: initials(acct.name) }),
        el("div", { class: "acct-who" }, el("strong", { translate: "no", text: acct.name }), el("span", { translate: "no", text: acct.email })),
        el("span", { class: "chip chip-accent", text: student ? "Student" : "Teacher" })),
      student ? item("user", "Edit Profile", { href: "/?edit=1" }) : null,
      student ? item("chart", "My Progress", { href: "/progress" }) : null,
      item("key", "Change Password", { onclick: () => { close(); changePassword(btn); } }),
      el("div", { class: "acct-sep", role: "separator" }),
      item("out", "Sign Out", { onclick: signOut }),
      item("devices", "Sign Out on All Devices", { onclick: async () => {
        if (!confirm("Sign out on every device, including this one?")) return;
        try { await PP.signOutEverywhere(); } catch { /* signed out already */ }
        forget(); location.href = "/login";
      } }));
    const wrap = el("div", { class: "acct" }, btn, menu);
    const items = () => [...menu.querySelectorAll(".acct-item")];
    const isOpen = () => wrap.classList.contains("open");
    function open() { wrap.classList.add("open"); btn.setAttribute("aria-expanded", "true"); setTimeout(() => items()[0]?.focus(), 0); }
    function close(refocus = false) { wrap.classList.remove("open"); btn.setAttribute("aria-expanded", "false"); if (refocus) btn.focus(); }
    btn.addEventListener("click", () => (isOpen() ? close() : open()));
    document.addEventListener("pointerdown", (e) => { if (isOpen() && !wrap.contains(e.target)) close(); });
    wrap.addEventListener("keydown", (e) => {
      const list = items(), i = list.indexOf(document.activeElement);
      if (e.key === "Escape" && isOpen()) { e.preventDefault(); close(true); }
      else if ((e.key === "ArrowDown" || e.key === "ArrowUp") && isOpen()) {
        e.preventDefault(); list[(i + (e.key === "ArrowDown" ? 1 : -1) + list.length) % list.length].focus();
      } else if (e.key === "ArrowDown" && e.target === btn) { e.preventDefault(); open(); }
      else if (e.key === "Tab" && isOpen()) close();
    });
    return wrap;
  }

  /** A small sheet to change the password (current one, new one twice). */
  function changePassword(origin) {
    const field = (name, label, ac) => el("label", { class: "lbl" }, label,
      el("input", { class: "field", type: "password", name, required: true, minlength: name === "current" ? null : 8, maxlength: 200, autocomplete: ac }));
    const err = el("div", { class: "banner banner-bad hidden", role: "alert" });
    const form = el("form", { class: "form", novalidate: true },
      field("current", "Current password", "current-password"), field("next", "New password", "new-password"),
      field("again", "New password again", "new-password"),
      el("span", { class: "hint", text: "At least 8 characters. Other devices will be signed out." }), err);
    const save = el("button", { class: "btn btn-primary", type: "button", text: "Change Password" });
    const cancel = el("button", { class: "btn", type: "button", text: "Cancel" });
    const close = openSheet({ title: "Change Password", body: form, actions: [cancel, save], origin });
    cancel.addEventListener("click", () => close());
    form.addEventListener("submit", (e) => { e.preventDefault(); save.click(); });
    save.addEventListener("click", async () => {
      const f = form.elements, bad = [...f].find((x) => x.willValidate && !x.checkValidity());
      const fail = (m) => { err.textContent = m; err.classList.remove("hidden"); };
      if (bad) { bad.focus(); bad.reportValidity(); return; }
      if (f.next.value !== f.again.value) { f.again.focus(); fail("The two new passwords do not match."); return; }
      busy(save, true, " Saving");
      try {
        await PP.changePassword(f.current.value, f.next.value);
        close(); toast("Password changed");
      } catch (e) { fail(/^HTTP |^\[/.test(e.message) ? "That did not work. Try again." : e.message); busy(save, false); }
    });
    setTimeout(() => form.elements.current.focus(), 60);
  }

  // ---------- light / dark toggle ----------
  const SUN = '<svg class="sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 19.3v2.2M4.6 4.6l1.6 1.6M17.8 17.8l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.6 19.4l1.6-1.6M17.8 6.2l1.6-1.6"/></svg>';
  const MOON = '<svg class="moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="M20 14.6A8.2 8.2 0 0 1 9.4 4a8.2 8.2 0 1 0 10.6 10.6Z"/></svg>';
  const isDark = () => (document.documentElement.dataset.theme || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light")) === "dark";

  /** A round sun/moon button. In the nav it sits at the far right; elsewhere it floats top right. */
  function themeToggle(floating = false) {
    const btn = el("button", { class: `theme-toggle${floating ? " is-floating" : ""}`, type: "button", html: SUN + MOON });
    const paint = () => {
      const dark = isDark();
      btn.classList.toggle("is-dark", dark);
      btn.setAttribute("aria-label", dark ? "Switch to light mode" : "Switch to dark mode");
      btn.title = btn.getAttribute("aria-label");
      document.querySelectorAll('meta[name="theme-color"]').forEach((m) => { m.removeAttribute("media"); m.content = dark ? "#141413" : "#f3eee4"; });
    };
    btn.addEventListener("click", () => {
      const next = isDark() ? "light" : "dark";
      const root = document.documentElement;
      root.classList.add("theme-fade");
      root.dataset.theme = next;
      try { localStorage.setItem("pp_theme", next); } catch { /* not saved, still switches */ }
      paint();
      setTimeout(() => root.classList.remove("theme-fade"), 350);
    });
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", paint);
    paint();
    return btn;
  }

  // ---------- toast: bottom right, stays long enough to read, closable ----------
  let toastTimer;
  function toast(message, kind = "") {
    let t = $(".toast");
    if (!t) {
      t = el("div", { class: "toast", role: "status", "aria-live": "polite" },
        el("span", { class: "toast-text" }),
        el("button", { class: "toast-close", type: "button", "aria-label": "Close", text: "×" }));
      t.querySelector(".toast-close").addEventListener("click", () => { clearTimeout(toastTimer); t.classList.remove("show"); });
      // Hovering or focusing keeps it open; leaving gives a fresh 2.5 s.
      const hold = () => clearTimeout(toastTimer);
      const release = () => { clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove("show"), 2500); };
      t.addEventListener("pointerenter", hold); t.addEventListener("pointerleave", release);
      t.addEventListener("focusin", hold); t.addEventListener("focusout", release);
      document.body.append(t);
    }
    t.querySelector(".toast-text").textContent = message;
    t.className = "toast " + kind;
    t.setAttribute("role", kind === "bad" ? "alert" : "status");
    requestAnimationFrame(() => t.classList.add("show"));
    clearTimeout(toastTimer);
    // About 4 words a second plus a head start, so longer messages stay longer; errors linger more.
    const ms = Math.min(15000, Math.max(kind === "bad" ? 7000 : 4000, 2000 + message.length * 60));
    toastTimer = setTimeout(() => t.classList.remove("show"), ms);
  }

  // ---------- sheet (modal) that grows out of its trigger ----------
  /**
   * openSheet({title, body, actions, origin, onClose}) -> close()
   * body: a node; actions: nodes for the footer; origin: the element that opened it (the sheet scales from it).
   */
  function openSheet({ title, body, actions = [], origin, onClose, dismissable = true }) {
    const scrim = el("div", { class: "scrim" });
    const closeBtn = dismissable ? el("button", { class: "btn btn-plain btn-icon", "aria-label": "Close", text: "✕" }) : null;
    const sheet = el("div", { class: "sheet", role: "dialog", "aria-modal": "true", "aria-label": title },
      el("div", { class: "sheet-head" }, el("h2", { text: title }), closeBtn),
      el("div", { class: "sheet-body" }, body),
      actions.length ? el("div", { class: "sheet-foot" }, actions) : null);
    document.body.append(scrim, sheet);
    const previousFocus = document.activeElement;

    // Anchor the scale to the trigger so the sheet visibly comes from (and returns to) the button.
    if (origin && window.innerWidth > 600) {
      const o = origin.getBoundingClientRect(), s = sheet.getBoundingClientRect();
      sheet.style.transformOrigin = `${o.left + o.width / 2 - s.left}px ${o.top + o.height / 2 - s.top}px`;
    }
    requestAnimationFrame(() => { scrim.classList.add("show"); sheet.classList.add("show"); });
    document.documentElement.style.overflow = "hidden";

    let closed = false;
    function close() {
      if (closed) return;
      closed = true;
      scrim.classList.remove("show"); sheet.classList.remove("show");
      document.documentElement.style.overflow = "";
      document.removeEventListener("keydown", onKey);
      setTimeout(() => { scrim.remove(); sheet.remove(); }, 400);
      if (previousFocus && previousFocus.focus) previousFocus.focus();
      if (onClose) onClose();
    }
    function onKey(e) { if (e.key === "Escape" && dismissable) close(); }
    document.addEventListener("keydown", onKey);
    if (dismissable) { scrim.addEventListener("click", close); closeBtn.addEventListener("click", close); }
    // Move focus into the sheet; only jump to a text box on desktop so phones don't pop the keyboard.
    setTimeout(() => (sheet.querySelector(canAutofocus() ? "textarea:not(.hidden *), .btn-primary" : ".btn-primary") || sheet).focus?.(), 50);
    return close;
  }

  // ---------- single-choice type-ahead ----------
  /** Our own list for a text field (the company field) instead of the browser's datalist, whose arrow and
   *  pop-up are drawn by the operating system. The input keeps its value, so pages read it as before;
   *  any typed name is allowed. */
  function pickOne(input, { empty = "No match. What you typed will be used." } = {}) {
    let options = [], shown = [], active = -1, filtering = false;
    const id = `po-${input.id || input.name}`;
    const list = el("div", { class: "mp-list hidden", id: `${id}-list`, role: "listbox" });
    const wrap = el("div", { class: "mp-wrap" });
    input.replaceWith(wrap);
    wrap.append(input, list);
    input.removeAttribute("list");
    input.classList.add("field-pick");
    Object.entries({ role: "combobox", "aria-expanded": "false", "aria-controls": list.id, "aria-autocomplete": "list" })
      .forEach(([k, v]) => input.setAttribute(k, v));

    const norm = (x) => x.trim().toLowerCase();
    function render() {
      const q = filtering ? norm(input.value) : "";
      const rank = (o) => { const l = o.toLowerCase(); return l.startsWith(q) ? 0 : l.includes(` ${q}`) ? 1 : 2; };
      shown = options.filter((o) => !q || o.toLowerCase().includes(q)).sort((a, b) => (q ? rank(a) - rank(b) : 0));
      if (active < 0 && !filtering) active = shown.findIndex((o) => norm(o) === norm(input.value));
      active = Math.min(active, shown.length - 1);
      list.replaceChildren(...(shown.length ? shown.map((n, i) => el("div", {
        class: `mp-opt${i === active ? " is-active" : ""}`, role: "option", id: `${id}-o${i}`,
        "aria-selected": String(norm(n) === norm(input.value)),
        onmousedown: (e) => { e.preventDefault(); pick(n); } }, n))
        : [el("div", { class: "mp-empty", text: empty })]));
      input.setAttribute("aria-activedescendant", active >= 0 ? `${id}-o${active}` : "");
      list.querySelector(".is-active")?.scrollIntoView({ block: "nearest" });
    }
    const open = (yes) => {
      if (yes && !options.length) return;
      list.classList.toggle("hidden", !yes); input.setAttribute("aria-expanded", String(yes));
      if (yes) render(); else { active = -1; filtering = false; }
    };
    function pick(n) {
      input.value = n;
      input.dispatchEvent(new Event("change", { bubbles: true }));
      open(false);
    }
    // The field sits inside a <label>: without this, a click on an option would "click" the input again.
    list.addEventListener("click", (e) => e.preventDefault());
    input.addEventListener("focus", () => open(true));
    input.addEventListener("click", () => { if (list.classList.contains("hidden")) open(true); });
    input.addEventListener("blur", () => open(false));
    input.addEventListener("input", () => { filtering = true; active = input.value ? 0 : -1; open(true); });
    input.addEventListener("keydown", (e) => {
      const isOpen = !list.classList.contains("hidden");
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        if (!isOpen) return open(true);
        active = (active + (e.key === "ArrowDown" ? 1 : -1) + shown.length) % Math.max(shown.length, 1); render();
      } else if (e.key === "Enter" && isOpen && active >= 0 && shown[active]) {
        e.preventDefault(); pick(shown[active]);
      } else if (e.key === "Escape" && isOpen) { e.preventDefault(); open(false); }
    });
    return { setOptions(names) { options = [...names]; if (document.activeElement === input) open(true); }, input };
  }

  // ---------- multi-select picker ----------
  /** Turns a hidden input holding "A, B, C" into chips plus a searchable, multi-select list.
   *  The hidden input stays the source of truth, so forms read and fill it as before.
   *  Typing a name that is not in the list and pressing Enter (or a comma) adds it too. */
  function multiPick(hidden, { placeholder = "", label = "" } = {}) {
    let options = [], picked = [], active = -1, shown = [];
    const id = `mp-${hidden.name}`;
    const input = el("input", { class: "mp-input", type: "text", autocomplete: "off", spellcheck: "false",
      role: "combobox", "aria-expanded": "false", "aria-controls": `${id}-list`, "aria-autocomplete": "list", "aria-label": label });
    const chips = el("div", { class: "mp-chips" });
    const box = el("div", { class: "field mp" }, chips, input);
    const list = el("div", { class: "mp-list hidden", id: `${id}-list`, role: "listbox", "aria-multiselectable": "true" });
    const wrap = el("div", { class: "mp-wrap" }, box, list);
    hidden.after(wrap);

    const norm = (s) => s.trim().toLowerCase();
    const has = (n) => picked.some((p) => norm(p) === norm(n));
    const write = () => {
      hidden.value = picked.join(", ");
      input.required = !picked.length && hidden.dataset.required === "true";
      input.placeholder = picked.length ? "Add another…" : placeholder;
      chips.replaceChildren(...picked.map((n) => el("span", { class: "chip chip-accent mp-chip" }, n,
        el("button", { type: "button", class: "mp-x", "aria-label": `Remove ${n}`, text: "×",
          onclick: (e) => { e.stopPropagation(); toggle(n); input.focus(); } }))));
      hidden.dispatchEvent(new Event("input", { bubbles: true }));
    };
    const toggle = (n) => {
      const name = options.find((o) => norm(o) === norm(n)) || n.trim();
      if (!name) return;
      picked = has(name) ? picked.filter((p) => norm(p) !== norm(name)) : [...picked, name];
      write(); render();
    };
    function render() {
      const q = norm(input.value);
      // Best matches first: name starts with the text, then a word starts with it, then it appears anywhere.
      const rank = (o) => { const l = o.toLowerCase(); return l.startsWith(q) ? 0 : l.includes(` ${q}`) ? 1 : 2; };
      shown = options.filter((o) => !q || o.toLowerCase().includes(q)).sort((a, b) => (q ? rank(a) - rank(b) : 0));
      if (q && !options.some((o) => norm(o) === q)) shown.push(input.value.trim());  // "add X" row for other companies
      active = Math.min(active, shown.length - 1);
      list.replaceChildren(...(shown.length ? shown.map((n, i) => {
        const custom = !options.some((o) => norm(o) === norm(n));
        return el("div", { class: `mp-opt${i === active ? " is-active" : ""}`, role: "option", id: `${id}-o${i}`,
          "aria-selected": String(has(n)), onmousedown: (e) => { e.preventDefault(); toggle(n); if (custom) input.value = ""; render(); } },
          el("span", { class: "mp-check", "aria-hidden": "true" }), custom ? `Add “${n}”` : n);
      }) : [el("div", { class: "mp-empty", text: "No match. Press Enter to add it." })]));
      input.setAttribute("aria-activedescendant", active >= 0 ? `${id}-o${active}` : "");
      list.querySelector(".is-active")?.scrollIntoView({ block: "nearest" });
    }
    const open = (yes) => { list.classList.toggle("hidden", !yes); input.setAttribute("aria-expanded", String(yes)); if (yes) render(); };

    box.addEventListener("mousedown", (e) => { if (e.target === box || e.target === chips) { e.preventDefault(); input.focus(); } });
    input.addEventListener("focus", () => open(true));
    input.addEventListener("blur", () => { if (input.value.trim() && !options.length) toggle(input.value); input.value = ""; open(false); });
    input.addEventListener("input", () => { active = input.value ? 0 : -1; open(true); });
    input.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault(); open(true);
        active = (active + (e.key === "ArrowDown" ? 1 : -1) + shown.length) % Math.max(shown.length, 1); render();
      } else if (e.key === "Enter" || e.key === ",") {
        if (e.key === "Enter" && list.classList.contains("hidden") && !input.value.trim()) return;  // let the form submit
        e.preventDefault();
        const n = active >= 0 ? shown[active] : input.value;
        if (n && n.trim()) { toggle(n); input.value = ""; active = -1; render(); }
      } else if (e.key === "Backspace" && !input.value && picked.length) {
        toggle(picked[picked.length - 1]);
      } else if (e.key === "Escape") { open(false); }
    });

    hidden.dataset.required = String(hidden.required);
    hidden.required = false;
    const api = {
      /** Replace the choices offered in the list. */
      setOptions(names) { options = [...names]; if (!list.classList.contains("hidden")) render(); },
      /** Re-read the hidden input (after a form fill). */
      sync() { picked = String(hidden.value || "").split(",").map((x) => x.trim()).filter(Boolean); write(); },
      input,
    };
    api.sync();
    return api;
  }

  // ---------- segmented control ----------
  /** Turns <div class="seg" data-value="a"><button data-value="a">..</button>..</div> into a control with a sliding thumb. */
  function segmented(root, onChange) {
    const buttons = [...root.querySelectorAll("button")];
    const thumb = el("span", { class: "thumb", "aria-hidden": "true" });
    root.prepend(thumb);
    root.setAttribute("role", "radiogroup");
    function select(value, fire = true) {
      buttons.forEach((b) => b.setAttribute("aria-checked", String(b.dataset.value === value)));
      const b = buttons.find((x) => x.dataset.value === value) || buttons[0];
      thumb.style.width = b.offsetWidth + "px";
      thumb.style.transform = `translateX(${b.offsetLeft - 2}px)`;
      root.dataset.value = b.dataset.value;
      if (fire && onChange) onChange(b.dataset.value);
    }
    buttons.forEach((b) => {
      b.type = "button"; b.setAttribute("role", "radio");
      b.addEventListener("pointerdown", () => select(b.dataset.value)); // respond on press, not release
      b.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") select(b.dataset.value);
        if (e.key === "ArrowRight" || e.key === "ArrowLeft") {  // radio-group keyboard pattern
          const i = buttons.indexOf(b) + (e.key === "ArrowRight" ? 1 : -1);
          const next = buttons[(i + buttons.length) % buttons.length];
          next.focus(); select(next.dataset.value); e.preventDefault();
        }
      });
    });
    requestAnimationFrame(() => select(root.dataset.value || buttons[0].dataset.value, false));
    addEventListener("resize", () => select(root.dataset.value, false));
    return { get value() { return root.dataset.value; }, select };
  }

  // ---------- markdown (small, safe subset; everything is escaped first) ----------
  function inline(text) {
    let s = esc(text);
    s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
    s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/(^|[^*])\*([^*\s][^*]*)\*/g, "$1<em>$2</em>");
    s = s.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
    s = s.replace(/\[(\d{1,2})\](?!\()/g, '<button class="cite" data-n="$1" type="button">$1</button>');
    s = s.replace(/&lt;br\s*\/?&gt;/g, "<br>");
    return s;
  }
  function md(text) {
    const lines = String(text ?? "").replace(/\r/g, "").split("\n");
    const out = [];
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      if (/^```/.test(line)) {
        const code = [];
        for (i++; i < lines.length && !/^```/.test(lines[i]); i++) code.push(lines[i]);
        out.push(`<pre><code>${esc(code.join("\n"))}</code></pre>`); i++; continue;
      }
      if (/^\s*\|.*\|\s*$/.test(line)) {
        const rows = [];
        for (; i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i]); i++) rows.push(lines[i]);
        const cells = (r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
        const body = rows.filter((r) => !/^\s*\|?\s*:?-{2,}/.test(r));
        const [head, ...rest] = body;
        out.push(`<div class="table-wrap"><table><thead><tr>${cells(head).map((c) => `<th>${inline(c)}</th>`).join("")}</tr></thead>` +
          `<tbody>${rest.map((r) => `<tr>${cells(r).map((c) => `<td>${inline(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`);
        continue;
      }
      let m;
      if ((m = line.match(/^(#{1,4})\s+(.*)/))) { out.push(`<h${m[1].length + 1}>${inline(m[2])}</h${m[1].length + 1}>`); i++; continue; }
      if (/^\s*([-*•]|\d+[.)])\s+/.test(line)) {
        const ordered = /^\s*\d/.test(line);
        const items = [];
        for (; i < lines.length && /^\s*([-*•]|\d+[.)])\s+/.test(lines[i]); i++) items.push(lines[i].replace(/^\s*([-*•]|\d+[.)])\s+/, ""));
        const tag = ordered ? "ol" : "ul";
        out.push(`<${tag}>${items.map((t) => `<li>${inline(t)}</li>`).join("")}</${tag}>`);
        continue;
      }
      if (/^>\s?/.test(line)) { out.push(`<blockquote>${inline(line.replace(/^>\s?/, ""))}</blockquote>`); i++; continue; }
      if (!line.trim()) { i++; continue; }
      const para = [];
      for (; i < lines.length && lines[i].trim() && !/^(```|#{1,4}\s|\s*\||\s*([-*•]|\d+[.)])\s|>)/.test(lines[i]); i++) para.push(lines[i]);
      if (!para.length) { para.push(lines[i]); i++; }
      out.push(`<p>${para.map(inline).join("<br>")}</p>`);
    }
    return out.join("");
  }

  // ---------- formatting ----------
  // Intl formatters follow the browser's language (navigator.languages), so dates read naturally everywhere.
  const DATE = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short" });
  const DAY = new Intl.DateTimeFormat(undefined, { weekday: "short", day: "numeric", month: "short" });
  const DATETIME = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
  const fmtDate = (d) => DATE.format(new Date(d));
  const fmtDay = (d) => DAY.format(new Date(d + "T00:00:00"));
  const fmtDateTime = (d) => DATETIME.format(new Date(d));
  const agentLabel = (a) => AGENT_LABELS[a] || a;
  const TYPE_LABELS = { dsa: "DSA", cs_fundamentals: "CS fundamentals", resume: "Resume", project: "Project",
    mock_interview: "Mock interview", revision: "Revision", aptitude: "Aptitude" };

  // ---------- charts: one series each, thin marks, hover tooltip ----------
  /**
   * lineChart(container, points, {min, max, format, label})
   * points: [{x: label, y: number}] in time order. 2px line, 8px markers, recessive grid, crosshair tooltip.
   */
  function lineChart(container, points, { min = 0, max = 100, format = (v) => v, label = "", ticks: tickValues } = {}) {
    container.innerHTML = "";
    if (!points.length) { container.append(el("div", { class: "empty small", text: "No data yet." })); return; }
    const W = 560, H = 200, P = { l: 34, r: 14, t: 14, b: 26 };
    const x = (i) => P.l + (points.length === 1 ? (W - P.l - P.r) / 2 : (i * (W - P.l - P.r)) / (points.length - 1));
    const y = (v) => P.t + (1 - (v - min) / (max - min)) * (H - P.t - P.b);
    const ticks = tickValues || [0, 0.25, 0.5, 0.75, 1].map((f) => min + f * (max - min));
    const path = points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.y).toFixed(1)}`).join(" ");
    const area = `${path} L${x(points.length - 1)},${y(min)} L${x(0)},${y(min)} Z`;
    const svg = `<svg viewBox="0 0 ${W} ${H}" class="chart" role="img" aria-label="${esc(label)}">
      ${ticks.map((t) => `<line x1="${P.l}" x2="${W - P.r}" y1="${y(t)}" y2="${y(t)}" class="grid"/>
        <text x="${P.l - 8}" y="${y(t) + 4}" class="tick" text-anchor="end">${esc(format(Math.round(t * 10) / 10))}</text>`).join("")}
      <path d="${area}" class="area"/><path d="${path}" class="line"/>
      ${points.map((p, i) => `<circle cx="${x(i)}" cy="${y(p.y)}" r="4" class="dot"/>`).join("")}
      ${points.map((p, i) => (points.length <= 8 || i === 0 || i === points.length - 1)
        ? `<text x="${x(i)}" y="${H - 6}" class="tick" text-anchor="middle">${esc(p.x)}</text>` : "").join("")}
      <line class="cross" y1="${P.t}" y2="${H - P.b}" x1="0" x2="0" style="opacity:0"/>
    </svg>`;
    container.innerHTML = svg;
    const tip = el("div", { class: "tip" });
    container.append(tip);
    const node = container.querySelector("svg"), cross = node.querySelector(".cross");
    node.addEventListener("pointermove", (e) => {
      const r = node.getBoundingClientRect();
      const sx = ((e.clientX - r.left) / r.width) * W;
      let best = 0;
      points.forEach((_, i) => { if (Math.abs(x(i) - sx) < Math.abs(x(best) - sx)) best = i; });
      cross.setAttribute("x1", x(best)); cross.setAttribute("x2", x(best)); cross.style.opacity = 1;
      tip.innerHTML = `<strong>${esc(format(points[best].y))}</strong><span>${esc(points[best].x)}${points[best].note ? " · " + esc(points[best].note) : ""}</span>`;
      tip.style.left = `${(x(best) / W) * 100}%`; tip.style.top = `${(y(points[best].y) / H) * 100}%`;
      tip.classList.add("show");
    });
    node.addEventListener("pointerleave", () => { tip.classList.remove("show"); cross.style.opacity = 0; });
  }

  /** barList(container, items) - horizontal bars, items: [{label, value (0..1), text, tone}] */
  function barList(container, items) {
    container.innerHTML = "";
    if (!items.length) { container.append(el("div", { class: "empty small", text: "No data yet." })); return; }
    for (const it of items) {
      const fill = el("span", { class: "bar-fill" + (it.tone ? " " + it.tone : "") });
      container.append(el("div", { class: "bar-row", title: it.title || "" },
        el("span", { class: "bar-label", text: it.label }),
        el("span", { class: "bar-track" }, fill),
        el("span", { class: "bar-value", text: it.text })));
      requestAnimationFrame(() => requestAnimationFrame(() => { fill.style.transform = `scaleX(${Math.max(0, Math.min(1, it.value))})`; }));
    }
  }

  /** ring(container, fraction, centreText, caption) - a single-value gauge. */
  function ring(container, fraction, centre, caption = "", tone = "") {
    const R = 52, C = 2 * Math.PI * R;
    container.innerHTML = `<div class="ring ${tone}"><svg viewBox="0 0 120 120" aria-hidden="true">
        <circle cx="60" cy="60" r="${R}" class="ring-track"/>
        <circle cx="60" cy="60" r="${R}" class="ring-fill" stroke-dasharray="${C}" stroke-dashoffset="${C}"/></svg>
      <div class="ring-text"><strong>${esc(centre)}</strong><span>${esc(caption)}</span></div></div>`;
    const fill = container.querySelector(".ring-fill");
    requestAnimationFrame(() => requestAnimationFrame(() => { fill.style.strokeDashoffset = C * (1 - Math.max(0, Math.min(1, fraction))); }));
  }

  /** Copy a turn run from another page into the chat transcript, so the Chat page shows it too. */
  function logToChat(...entries) {
    const id = userId();
    const key = "pp_log_" + (store("pp_thread_" + id) || id);
    let log = [];
    try { log = JSON.parse(store(key) || "[]"); } catch { /* start fresh */ }
    store(key, JSON.stringify([...log, ...entries].slice(-60)));
  }

  /**
   * Run one chat turn without the chat UI. status(text) gets "Resume agent is working…" updates.
   * Resolves with {messages, interrupts}. Uses the main conversation so agents share what they learn.
   */
  async function runTurn(message, status = () => {}, action = null) {
    const id = userId(), thread = store("pp_thread_" + id) || id;
    const messages = [], interrupts = [];
    let error = null;
    await PP.chat(id, message, {
      agent: (d) => status(`${agentLabel(d.agent)} is working…`),
      tool: (d) => status(`Used ${d.tools.join(", ")}`),
      message: (d) => messages.push(d),
      interrupt: (p) => interrupts.push(p),
      error: (d) => { error = d.message; },
    }, thread, action);
    if (error && !messages.length) throw new Error(error);
    logToChat({ role: "user", content: message }, ...messages.map((m) => ({ role: "bot", ...m })));
    return { messages, interrupts };
  }

  /** Text boxes get focus automatically only with a mouse/trackpad, never on touch screens. */
  const canAutofocus = () => matchMedia("(pointer: fine)").matches;

  /**
   * Two-step confirm for destructive buttons: the first press turns the button red and asks again,
   * the second press within 3 s runs action(). Nothing is lost by an accidental tap.
   */
  function confirmTap(button, question, action) {
    const label = button.textContent;
    let timer = null;
    button.addEventListener("click", () => {
      if (timer) { clearTimeout(timer); timer = null; button.classList.remove("confirm"); button.textContent = label; action(); return; }
      button.classList.add("confirm"); button.textContent = question;
      timer = setTimeout(() => { timer = null; button.classList.remove("confirm"); button.textContent = label; }, 3000);
    });
  }

  /** Read and write one query-string value so filters and tabs survive reloads and can be shared. */
  function param(name, value) {
    const url = new URL(location.href);
    if (value === undefined) return url.searchParams.get(name);
    value ? url.searchParams.set(name, value) : url.searchParams.delete(name);
    history.replaceState(null, "", url);
    return value;
  }

  /** Warn before leaving the page while unsent work exists. dirty() returns true when there is some. */
  function guardUnsaved(dirty) {
    addEventListener("beforeunload", (e) => { if (dirty()) { e.preventDefault(); e.returnValue = ""; } });
  }

  const scoreTone = (score) => (score >= 75 ? "good" : score >= 50 ? "warn" : "bad");

  /** Press feedback for elements made clickable in JS (CSS :active covers real buttons). */
  function busy(button, on, text) {
    if (on) {
      button.dataset.label = button.innerHTML;
      button.innerHTML = `<span class="spin" aria-hidden="true"></span>${text ? esc(text) + "…" : ""}`;
      button.disabled = true;
    } else {
      button.innerHTML = button.dataset.label || button.innerHTML;
      button.disabled = false;
    }
  }

  return { pageUrl, currentPage, brand: () => MARK + WORD, userId, setUserId, requireUser, account, session, remember, signOut, viewedStudent, store, el, $, esc, nav, toast, openSheet, segmented, multiPick, pickOne, themeToggle, md, inline,
    fmtDate, fmtDay, fmtDateTime, agentLabel, logToChat, runTurn, canAutofocus, confirmTap, param, guardUnsaved, TYPE_LABELS, lineChart, barList, ring, scoreTone, busy };
})();

/* ---------- 3D icon tiles + cards that follow the cursor ----------
   Any element with data-icon="name" gets an orange icon tile in front of it. Cards get a soft light
   that follows the pointer, and small cards (links, stats) tilt slightly toward it. */
(() => {
  const P = {
    chat: '<path d="M5 5h14a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H10l-5 4V6a1 1 0 0 1 1-1Z"/><path d="M9 10h6"/>',
    resume: '<path d="M7 3h7l4 4v13a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1Z"/><path d="M14 3v4h4M9.5 12h5M9.5 16h5"/>',
    calendar: '<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M9 3v4M15 3v4"/>',
    interview: '<path d="M5 5h14a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H10l-5 4V6a1 1 0 0 1 1-1Z"/><path d="m9 10.5 2 2 4-4"/>',
    trend: '<path d="M4 19V5M4 19h16M8 15l4-4 3 3 5-6"/>',
    target: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r=".6"/>',
    upload: '<path d="M12 16V4M7 9l5-5 5 5M5 15v3a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-3"/>',
    briefcase: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2M3 12h18"/>',
    gauge: '<path d="M4 17a8 8 0 1 1 16 0"/><path d="m12 17 4-5"/>',
    bars: '<path d="M5 20V12M10 20V6M15 20v-9M20 20V9"/>',
    tag: '<path d="M3 12V4a1 1 0 0 1 1-1h8l9 9-9 9-9-9Z"/><circle cx="7.5" cy="7.5" r="1.2"/>',
    check: '<circle cx="12" cy="12" r="8.5"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',
    sparkle: '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8Z"/><path d="M19 16l.7 1.8 1.8.7-1.8.7L19 21l-.7-1.8-1.8-.7 1.8-.7Z"/>',
    bulb: '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.4 1 1.1 1 1.9V16h5v-.2c0-.8.4-1.5 1-1.9A6 6 0 0 0 12 3Z"/>',
    code: '<path d="m9 8-4 4 4 4M15 8l4 4-4 4"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M18 14a6.5 6.5 0 0 1 3.5 6"/>',
    history: '<path d="M4 12a8 8 0 1 0 2.4-5.7L4 8.6"/><path d="M4 4v4.6h4.6M12 8v4l3 2"/>',
    list: '<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r=".8"/><circle cx="4.5" cy="12" r=".8"/><circle cx="4.5" cy="18" r=".8"/>',
    graph: '<circle cx="6" cy="6" r="2"/><circle cx="18" cy="8" r="2"/><circle cx="10" cy="18" r="2"/><path d="M8 6.3l8 1.4M6.8 8l2.4 8M16.7 9.6l-5.4 7"/>',
    play: '<circle cx="12" cy="12" r="8.5"/><path d="m10 8.5 5 3.5-5 3.5Z"/>',
  };
  const svg = (k) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[k] || P.sparkle}</svg>`;
  /** An orange 3D icon tile; size "sm" for card headings. */
  UI.tile = (k, size = "") => UI.el("span", { class: `tile ${size ? "tile-" + size : ""}`, "aria-hidden": "true", html: svg(k) });
  UI.decorate = (root = document) => {
    root.querySelectorAll("[data-icon]:not([data-tiled])").forEach((host) => {
      host.dataset.tiled = "1";
      const t = UI.tile(host.dataset.icon, host.classList.contains("card-head") ? "sm" : "");
      const anchor = host.querySelector(":scope > .num");
      anchor ? anchor.after(t) : host.prepend(t);
    });
  };

  const fine = matchMedia("(hover: hover) and (pointer: fine)");
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const TILT = ".link-card, .stat.card, .card.tilt";
  let frame = 0;
  document.addEventListener("pointermove", (e) => {
    if (!fine.matches) return;
    const card = e.target.closest?.(".card");
    if (!card) return;
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      const r = card.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
      card.style.setProperty("--mx", `${(x * 100).toFixed(1)}%`);
      card.style.setProperty("--my", `${(y * 100).toFixed(1)}%`);
      if (!calm.matches && card.matches(TILT)) {   // at most 4 degrees: a hint of depth, not a wobble
        card.style.setProperty("--ry", `${((x - 0.5) * 8).toFixed(2)}deg`);
        card.style.setProperty("--rx", `${((0.5 - y) * 8).toFixed(2)}deg`);
      }
    });
  }, { passive: true });
  document.addEventListener("pointerout", (e) => {
    const card = e.target.closest?.(".card");
    if (card && !card.contains(e.relatedTarget)) { card.style.removeProperty("--rx"); card.style.removeProperty("--ry"); }
  });
  UI.decorate();

})();
