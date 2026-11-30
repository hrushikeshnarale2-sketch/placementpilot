// PlacementPilot API helper for the static frontend (no framework, no build step).
// Usage in a page:  <script src="api.js"></script>  then call PP.chat(...), PP.saveProfile(...), etc.
//
// Chat replies arrive as Server-Sent Events over a POST request. EventSource only supports GET,
// so we read the response body stream with fetch() and split it into events ourselves.

const PP = (() => {
  // Same origin when FastAPI serves the pages; override with window.PP_API_BASE for another dev server.
  const BASE = window.PP_API_BASE || "";

  async function request(method, path, body) {
    const res = await fetch(BASE + path, {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
    if (!res.ok) {
      signedOut(res);
      const detail = (await res.json().catch(() => ({}))).detail;
      throw new Error(typeof detail === "string" ? detail : detail ? JSON.stringify(detail) : `HTTP ${res.status}`);
    }
    return res.status === 204 ? null : res.json();
  }

  // A 401 means the session ended (signed out elsewhere or expired): go back to the login page.
  // A 403 with X-PP-Verify means the email is not confirmed yet: the login page asks for the code.
  function signedOut(res) {
    const away = !/\/login(\.html)?$/.test(location.pathname);
    if (away && (res.status === 401 || (res.status === 403 && res.headers.get("X-PP-Verify")))) location.replace("/login");
  }

  // Read an SSE stream and call handlers.<eventName>(data) for each event.
  // Events: agent, token, message, tool, interrupt, error, final.
  async function readEvents(res, handlers) {
    if (!res.ok) {  // e.g. 429 "Too many messages. Wait 20 s and try again."
      signedOut(res);
      const detail = (await res.json().catch(() => ({}))).detail;
      throw new Error(typeof detail === "string" ? detail : `HTTP ${res.status}`);
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let end;
      while ((end = buffer.indexOf("\n\n")) !== -1) {
        const frame = buffer.slice(0, end);
        buffer = buffer.slice(end + 2);
        const name = (frame.match(/^event: (.*)$/m) || [])[1];
        const data = (frame.match(/^data: (.*)$/m) || [])[1];
        if (name && data && handlers[name]) handlers[name](JSON.parse(data));
      }
    }
  }

  function stream(path, body, handlers) {
    return fetch(BASE + path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).then((res) => readEvents(res, handlers));
  }

  return {
    health: () => request("GET", "/health"),

    // Accounts. me() resolves to {auth: false} when logins are off, {auth: true, signedOut: true} when
    // nobody is signed in, or {auth: true, user_id, name, email, role}.
    me: async () => {
      const res = await fetch(BASE + "/auth/me");
      if (res.status === 401) return { auth: true, signedOut: true };
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return res.json();
    },
    signUp: (body) => request("POST", "/auth/signup", body),
    signIn: (email, password) => request("POST", "/auth/login", { email, password }),
    verifyEmail: (code) => request("POST", "/auth/verify", { code }),
    resendCode: () => request("POST", "/auth/verify/resend"),
    signOut: () => request("POST", "/auth/logout"),
    signOutEverywhere: () => request("POST", "/auth/logout-all"),
    changePassword: (current_password, new_password) => request("POST", "/auth/password", { current_password, new_password }),
    students: () => request("GET", "/teacher/students"),
    companies: () => request("GET", "/companies"),

    // profile: {user_id, name, branch, grad_year, target_companies: [], target_roles: [],
    //           placement_date: "YYYY-MM-DD", hours_per_day, github_username?, leetcode_username?}
    saveProfile: (profile) => request("POST", "/profile", profile),
    getProfile: (userId) => request("GET", `/profile/${encodeURIComponent(userId)}`),

    uploadResume: async (userId, file) => {
      const form = new FormData();
      form.append("user_id", userId);
      form.append("file", file);
      const res = await fetch(BASE + "/upload/resume", { method: "POST", body: form });
      if (!res.ok) { signedOut(res); throw new Error((await res.json().catch(() => ({}))).detail || `HTTP ${res.status}`); }
      return res.json(); // {file_path, resume_id, bytes, pages, warning?}
    },

    // Send a chat message. handlers: {agent, token, message, tool, interrupt, error, final}
    // action: a page button's fixed request ({kind: "plan"} or {kind: "ats", company, role, jd_text}).
    chat: (userId, message, handlers, threadId, action = null) =>
      stream("/chat", { user_id: userId, message, thread_id: threadId, action }, handlers),

    // Answer a pause. Plan: {action: "approve"} | {action: "edit", instructions} | {action: "reject"}.
    // Interview: the answer text (or "stop").
    resume: (userId, value, handlers, threadId) =>
      stream("/resume_graph", { user_id: userId, value, thread_id: threadId }, handlers),

    runCode: (language, code, stdin) => request("POST", "/run_code", { language, code, stdin }),
    liveJobs: (role, company, location) => request("GET", "/jobs?" + new URLSearchParams(
      Object.entries({ role, company, location }).filter(([, v]) => v))),
    getProgress: (userId) => request("GET", `/progress/${encodeURIComponent(userId)}`),
    // Forum: posts newest first (pinned on top); pass next_before to load older ones.
    forumPosts: (before) => request("GET", "/forum/posts" + (before ? `?before=${before}` : "")),
    forumPost: (userId, body, parentId = null) => request("POST", "/forum/posts", { user_id: userId, body, parent_id: parentId }),
    forumDelete: (id) => request("DELETE", `/forum/posts/${id}`),
    forumPin: (id, pinned) => request("POST", `/forum/posts/${id}/pin`, { pinned }),
    getPlan: (userId) => request("GET", `/plan/${encodeURIComponent(userId)}`),
    markTask: (userId, index, done = true) =>
      request("PATCH", `/plan/${encodeURIComponent(userId)}/tasks/${index}`, { done }),
    planIcsUrl: (userId) => `${BASE}/plan/${encodeURIComponent(userId)}.ics`,
  };
})();
