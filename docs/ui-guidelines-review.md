# Frontend review: Web Interface Guidelines

Checked `frontend/` against the Vercel Web Interface Guidelines (fetched 2026-11-10), then fixed every finding below.
Verified afterwards with an axe-core audit on all 6 pages in light and dark mode (0 violations) and a full browser walkthrough (0 console errors).

Line numbers refer to the files before the fix.

## All pages (`*.html`)

- `<head>` - no `<meta name="theme-color">` → added light and dark values matching the page background
- `<main>` - no skip link → "Skip to Content" link added by `app.js`, `<main id="main">` is its target

## frontend/index.html

- index.html:19-24 - emoji icons not `aria-hidden`; card headings `h3` directly under `h1` (skipped a level) → `aria-hidden`, `h2.h3`
- index.html:42 - username input: no `spellcheck="false"`; placeholder doesn't end with `…`
- index.html:48-65 - non-auth inputs without `autocomplete="off"`; no `inputmode` on number inputs; placeholders missing `…`
- index.html:63-65 - handle inputs: spellcheck not disabled
- index.html:69 - "I already have a profile": first person → "Load Existing Profile"
- index.html:71 - vague "Continue" → "Create Profile"
- buttons/headings in sentence case → Title Case

## frontend/chat.html / chat.js

- chat.html:16 - `#send` started `disabled` (submit must stay enabled until the request starts) → always enabled, empty submit focuses the box
- chat.html:16 - "↑" glyph not hidden from screen readers → `aria-hidden`
- chat.js:31 - straight apostrophe → `’`
- chat.js:87 - "⚙" decorative glyph read aloud; tool names could be auto-translated → `aria-hidden`, `translate="no"`
- chat.js:121 - answer textarea had no label → `aria-labelledby` the question
- chat.js:129 - "End interview" ended the session on one tap → two-tap confirm
- chat.js:131, 175 - focus jumped into text boxes on phones (pops keyboard) → only with a fine pointer
- chat.js error banner/toast - stated the problem only → now says what to do next
- no warning before leaving with a typed message → `beforeunload` guard

## frontend/resume.html / resume.js

- resume.html:21 - file input `hidden`: drop zone not reachable by keyboard → visually hidden but focusable, focus ring on the zone
- resume.html:24 - "5 MB" → `5&nbsp;MB`
- resume.html:30 - JD tab not in the URL → `?jd=paste`
- resume.html:34-40 - inputs without `name`/`autocomplete`; placeholders missing `…`
- resume.html:71 - straight apostrophe in "Coach's notes" → `’`
- resume.js:86 - icon-ish "Copy" button needs context → `aria-label="Copy improved bullet"`
- resume.js toasts - errors now include the fix

## frontend/plan.html / plan.js / views.js

- views.js:26 - checkbox and row were separate hit targets → the row is the checkbox's `<label>`
- views.js:84 - "Discard" plan was immediate → two-tap confirm
- plan.js:12 - Upcoming/All/Done filter not in the URL → `?view=all|done`
- plan.js:56 - `h3` under `h1` → `h2.h3`
- plan list renders up to ~100 sessions → `content-visibility: auto` per day

## frontend/interview.html / interview.js

- interview.html:21-28 - segmented controls had no accessible name; no arrow-key support → `aria-labelledby`, ←/→ keys
- interview.html:37 - answer box unlabeled; "Ctrl + Enter" breakable → `aria-labelledby`, `&nbsp;`
- interview.js:33 - autofocus on phones → fine pointer only
- interview.js - "End interview" one tap → two-tap confirm; leaving mid-session now warns

## frontend/app.js

- app.js:fmtDate - `toLocaleDateString` per call → cached `Intl.DateTimeFormat`
- app.js:busy - loading labels didn't end with `…` ("Saving") → "Saving…"
- app.js:barList - animated `width` → `transform: scaleX()`
- app.js:openSheet - focused the text box even on touch devices → fine pointer only
- brand name could be auto-translated → `translate="no"`

## frontend/styles.css

- no global `:focus-visible` style (`.check`, `.cite`, `.suggestion`, `.send`, links had none) → one rule for all
- `.composer textarea { outline: none }` without replacement → `:focus-within` ring on the composer
- `.seg .thumb` animated `width` → transform only
- `.sheet-body` - no `overscroll-behavior: contain`
- no `env(safe-area-inset-*)` on the sticky composer, nav and toast
- tap highlight / `touch-action: manipulation` only on `.btn` → all interactive elements
- no `text-wrap: balance` on headings
- sticky nav could cover focused elements → `scroll-padding-top`
- colour contrast: grey text, blue text on grey fills, green/orange chips and white-on-blue in dark mode were 3.3–4.4:1 → new `--accent-text`, `--accent-strong` tokens and darker/lighter steps, all ≥ 4.5:1

## Kept on purpose

- Large page headlines ("How far you have come.") stay in sentence case: they are taglines, not titles.
- `getBoundingClientRect` in `openSheet` runs once per open (to grow the sheet from its button), not during render.
