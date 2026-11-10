// Shared UI helpers for every page: navigation, the current user, toasts, sheets, markdown and small charts.
// Load after api.js:  <script src="api.js"></script><script src="app.js"></script>

const UI = (() => {
  const USER_KEY = "pp_user_id";
  const PAGES = [
    ["index.html", "Home"], ["chat.html", "Chat"], ["resume.html", "Resume"],
    ["plan.html", "Plan"], ["interview.html", "Interview"], ["progress.html", "Progress"],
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

  /** Pages other than Home need a profile; send the student to onboarding if there is none. */
  function requireUser() {
    const id = userId();
    if (!id) { location.href = "index.html?next=" + encodeURIComponent(location.pathname.split("/").pop()); }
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

  // ---------- navigation bar ----------
  function nav() {
    const here = location.pathname.split("/").pop() || "index.html";
    const links = PAGES.map(([href, label]) =>
      el("a", { class: "nav-link", href, "aria-current": href === here ? "page" : null, text: label }));
    const id = userId();
    const bar = el("nav", { class: "nav", "aria-label": "Main" },
      el("div", { class: "nav-inner" },
        el("a", { class: "brand", href: "index.html", translate: "no" }, el("span", { class: "brand-mark", "aria-hidden": "true", text: "P" }), "PlacementPilot"),
        el("div", { class: "nav-links" }, links),
        id ? el("span", { class: "chip user-pill", title: "Signed in as", translate: "no", text: id }) : null));
    document.body.prepend(bar);
    const skip = el("a", { class: "skip", href: "#main", text: "Skip to Content" });
    skip.addEventListener("click", (e) => { e.preventDefault(); const m = $("#main"); if (m) { m.focus(); m.scrollIntoView(); } });
    document.body.prepend(skip);
  }

  // ---------- toast ----------
  let toastTimer;
  function toast(message, kind = "") {
    let t = $(".toast");
    if (!t) { t = el("div", { class: "toast", role: "status", "aria-live": "polite" }); document.body.append(t); }
    t.textContent = message;
    t.className = "toast " + kind;
    requestAnimationFrame(() => t.classList.add("show"));
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove("show"), 3200);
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
  async function runTurn(message, status = () => {}) {
    const id = userId(), thread = store("pp_thread_" + id) || id;
    const messages = [], interrupts = [];
    let error = null;
    await PP.chat(id, message, {
      agent: (d) => status(`${agentLabel(d.agent)} is working…`),
      tool: (d) => status(`Used ${d.tools.join(", ")}`),
      message: (d) => messages.push(d),
      interrupt: (p) => interrupts.push(p),
      error: (d) => { error = d.message; },
    }, thread);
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

  return { userId, setUserId, requireUser, store, el, $, esc, nav, toast, openSheet, segmented, md, inline,
    fmtDate, fmtDay, fmtDateTime, agentLabel, logToChat, runTurn, canAutofocus, confirmTap, param, guardUnsaved, TYPE_LABELS, lineChart, barList, ring, scoreTone, busy };
})();
