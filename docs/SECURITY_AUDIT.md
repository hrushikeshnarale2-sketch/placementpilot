# Security audit: 20-point checklist

PlacementPilot was checked against an external 20-point checklist for AI-coded apps (November 2026). Each line
records what the code actually does, with the file to look at. **Fixed** means the problem was real and is now
fixed, with a test in `tests/test_security.py`. This audit does not make the app "100% secure". It records which
of these 20 attacks apply and what stops each one.

| # | Check | Result | Where / why |
|---|---|---|---|
| 1 | Username truncation | OK | Logins use email, not a username. Pydantic caps it at 254 characters before the database sees it (`routes/auth.py`), and SQLite does not silently truncate. |
| 2 | Unicode lookalike accounts | **Fixed** | Previously the email check accepted any character, so `аsha@…` (Cyrillic а) could pose as `asha@…` on the teacher's list. Now the email is NFKC-normalised and must be ASCII (`auth.normalise_email`, `auth.EMAIL`). |
| 3 | SAML signature wrapping | Not used | No SAML login. |
| 4 | Microsoft OAuth email spoofing | Not used | No OAuth login. Google Calendar OAuth runs only locally and does not sign anyone in. |
| 5 | 2FA brute force via GraphQL aliases | Not used | No 2FA and no GraphQL server. The LeetCode GraphQL call is outgoing only. |
| 6 | TOTP replay | Not used | No 2FA. |
| 7 | JWT algorithm confusion | Not used | No JWTs. A session is a random token in an HttpOnly cookie, and the database stores only its SHA-256 (`app/api/auth.py`). |
| 8 | Predictable random tokens | OK | Tokens and salts come from Python's `secrets` module. `Math.random` appears nowhere in `frontend/`. `random.shuffle` in the interview only mixes the order of questions. |
| 9 | Timing attacks on secrets | OK | The password, teacher code and Worker secret are compared with `hmac.compare_digest`. A session token is looked up by its hash, so the response time reveals nothing about the token. |
| 10 | Cookie padding oracle | Not used | Cookies are not encrypted. The cookie holds an opaque random token, so there is nothing to decrypt. |
| 11 | HTTP/2 Rapid Reset | Infra | Uvicorn speaks HTTP/1.1 only. HTTP/2 ends at Hugging Face and Cloudflare, which patched this in 2023. This cannot be checked from the code. |
| 12 | Request smuggling (CL + TE) | **Fixed** | h11 accepted requests that carry both headers. A middleware now refuses them with 400 (`RejectAmbiguousLength` in `app/api/main.py`). |
| 13 | Cache poisoning via headers | OK | No response reflects `X-Forwarded-Host` or `Host`. Redirects and URLs are relative or come from settings. |
| 14 | Rate-limit bypass with fake IPs | **Fixed** | The Dockerfile ran uvicorn with `--forwarded-allow-ips='*'`, which takes the *first* `X-Forwarded-For` entry, and the visitor writes that one. Anyone calling the `hf.space` URL could send a new fake IP per request and never hit the sign-in limit. Now `app/api/client.py` trusts only the entry our own proxy added (`TRUSTED_PROXY_HOPS`), or the Worker's entry when the request carries its secret (`PROXY_SECRET`). |
| 15 | Row-level security on SQL views | Not used | SQLite has no views or RLS here. The same idea, "only your own rows", is enforced in code by `auth.own()` on every route that takes a `user_id`. |
| 16 | ReDoS | **Fixed** | Two patterns took quadratic time on hostile text: the email finder used to mask PII in resumes (0.7 s on 20,000 characters, worse on longer text) and the `(topic: …)` marker. Both are now bounded and run in linear time, under 10 ms on 60,000 characters. The guardrail patterns were already bounded. |
| 17 | Prototype pollution | OK | The backend is Python. The frontend has no deep-merge helper and never assigns parsed JSON keys onto objects. |
| 18 | Template injection | OK | Prompts are filled by `render_prompt`, which inserts each value once as plain text and never evaluates it. No Jinja/`str.format` runs on user text. |
| 19 | XML external entities | OK | python-docx parses with `resolve_entities=False`. lxml's defaults block DTD loading and network access. PDFs are read by PyMuPDF, which does no XML. |
| 20 | WebSocket hijacking | Not used | No WebSockets. Chat streams over SSE on a POST. The session cookie is `SameSite=Lax`, so another site's form cannot send it. CORS allows only two localhost dev origins and no credentials. |

## Also fixed while testing

- **Phone numbers at the end of a sentence were not masked.** "Call +91 98765 43210." was missed because of the
  full stop, so the number reached the LLM. The pattern now treats only `.<digit>` as a decimal.

## Added after the audit: email verification

- **Format:** ASCII-only pattern plus NFKC (#2 above).
- **Domain:** a DNS MX lookup refuses domains that cannot receive mail (`app/api/email_check.py`). If DNS
  cannot be reached, sign-up is allowed, so a network fault never locks students out.
- **Ownership:** a 6-digit code from `secrets` (#8) is mailed to the address. Only its SHA-256 is stored. It is
  compared in constant time (#9), expires in 10 minutes, works once, and locks after 5 wrong tries. A new code
  can be sent once a minute, at most 5 an hour, so a guesser gets about 25 tries an hour out of a million.
  Until the code is entered, every route except sign-in, `/auth/me` and the code routes answers 403.

## What depends on deployment, not code

- `TRUSTED_PROXY_HOPS=1` assumes Hugging Face's proxy appends one `X-Forwarded-For` entry. If sign-in limits
  ever apply to everyone at once, the hop count is wrong for the host. Log `client_ip` once to check.
- `PROXY_SECRET` must be set to the same value in the Cloudflare Worker and the Space (docs/DEPLOY.md, step 7).
  Without it the app still works and falls back to the hop rule.
- HTTP/2 limits (#11) and cache rules (#13) live in Cloudflare and Hugging Face.
