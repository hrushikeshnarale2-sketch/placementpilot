// Forum page: post updates, reply, and (teachers) pin or remove posts. Bodies are shown as plain text.

(() => {
  const { $, el, toast } = UI;
  const uid = UI.requireUser();
  if (!uid) return;
  UI.nav();

  const list = $("#posts"), more = $("#more"), body = $("#body"), count = $("#count");
  let canModerate = false, nextBefore = null;
  const initials = (name) => name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("") || "?";

  function head(item) {
    return el("div", { class: "post-head" },
      el("span", { class: "avatar", "aria-hidden": "true", text: initials(item.author) }),
      el("span", { class: "post-author", translate: "no", text: item.author }),
      item.role === "teacher" ? el("span", { class: "chip chip-accent", text: "Teacher" }) : null,
      item.pinned ? el("span", { class: "chip chip-warn", text: "Pinned" }) : null,
      el("time", { class: "small muted", datetime: item.created_at, text: UI.fmtDateTime(item.created_at) }));
  }

  function removeButton(item, node) {
    if (!(item.mine || canModerate)) return null;
    const btn = el("button", { class: "btn btn-sm btn-plain", type: "button", text: "Remove" });
    UI.confirmTap(btn, "Remove it?", async () => {
      try { await PP.forumDelete(item.id); node.remove(); toast("Removed"); if (!list.children.length) drawEmpty(); }
      catch (e) { toast(`Could not remove (${e.message})`, "bad"); }
    });
    return btn;
  }

  function reply(item) {
    const node = el("div", { class: "reply" }, head(item), el("p", { class: "post-body", text: item.body }));
    const rm = removeButton(item, node);
    if (rm) node.append(el("div", { class: "post-actions" }, rm));
    return node;
  }

  function post(item) {
    const card = el("article", { class: "card post" + (item.pinned ? " pinned" : "") });
    const replies = el("div", { class: "replies" }, item.replies.map(reply));
    const field = el("textarea", { class: "field", rows: "2", maxlength: "2000", placeholder: "Write a reply…", "aria-label": "Reply" });
    const form = el("form", { class: "reply-form hidden" }, field,
      el("div", { class: "compose-foot" }, el("button", { class: "btn btn-sm btn-primary", type: "submit", text: "Reply" })));
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const text = field.value.trim();
      if (!text) return field.focus();
      const btn = form.querySelector("button");
      UI.busy(btn, true);
      try { replies.append(reply(await PP.forumPost(uid, text, item.id))); field.value = ""; form.classList.add("hidden"); }
      catch (err) { toast(`Could not reply (${err.message})`, "bad"); }
      finally { UI.busy(btn, false); }
    });
    const actions = el("div", { class: "post-actions" },
      el("button", { class: "btn btn-sm btn-plain", type: "button", text: "Reply",
        onclick: () => { form.classList.toggle("hidden"); if (!form.classList.contains("hidden")) field.focus(); } }));
    if (canModerate) {
      actions.append(el("button", { class: "btn btn-sm btn-plain", type: "button", text: item.pinned ? "Unpin" : "Pin",
        onclick: async () => {
          try { await PP.forumPin(item.id, !item.pinned); await load(); toast(item.pinned ? "Unpinned" : "Pinned to the top"); }
          catch (e) { toast(`Could not change the pin (${e.message})`, "bad"); }
        } }));
    }
    const rm = removeButton(item, card);
    if (rm) actions.append(rm);
    card.append(head(item), el("p", { class: "post-body", text: item.body }), actions, replies, form);
    return card;
  }

  function drawEmpty() {
    list.replaceChildren(el("div", { class: "card empty", "data-icon": "chat" },
      el("h2", { class: "h3", text: "No posts yet" }), el("p", { text: "Be the first to share an update." })));
  }

  async function load(before = null) {
    try {
      const page = await PP.forumPosts(before);
      canModerate = page.can_moderate;
      nextBefore = page.next_before;
      const cards = page.posts.map(post);
      if (before) list.append(...cards);
      else if (cards.length) list.replaceChildren(...cards);
      else drawEmpty();
      more.classList.toggle("hidden", !nextBefore);
    } catch (e) { toast(`Could not load the forum (${e.message}). Reload to try again.`, "bad"); }
  }

  body.addEventListener("input", () => { count.textContent = `${body.value.length} / 2000`; });
  $("#compose").addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = body.value.trim();
    if (!text) return body.focus();
    const btn = $("#send");
    UI.busy(btn, true, " Posting");
    try { await PP.forumPost(uid, text); body.value = ""; count.textContent = "0 / 2000"; await load(); }
    catch (err) { toast(`Could not post (${err.message})`, "bad"); }
    finally { UI.busy(btn, false); }
  });
  more.addEventListener("click", () => load(nextBefore));
  UI.guardUnsaved(() => body.value.trim().length > 0);
  load();
})();
