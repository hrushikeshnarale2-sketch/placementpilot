# Hosting PlacementPilot

The API and the web pages run as one Docker container, so any host that runs a Dockerfile works.
The app loads two models (embeddings and a reranker) and needs about 2 GB of memory, which rules
out most free tiers (Render and Railway give 0.5 GB). Options:

## Option 1: Oracle Cloud free server (always on, data kept)

Oracle's Always Free tier includes an ARM server with up to 4 CPUs and 24 GB of memory, which is
plenty. Sign-up asks for a card to verify identity; the Always Free resources are not charged.

**A. Create the server** (Oracle Cloud console, <https://cloud.oracle.com>)

1. **Compute -> Instances -> Create instance.**
2. **Image:** Canonical Ubuntu 24.04. **Shape:** Ampere, `VM.Standard.A1.Flex`, 2 OCPUs and 12 GB
   (both inside the free allowance). If the console says "Out of capacity", try another
   availability domain or try again later; this is common in busy regions.
3. Keep "Assign a public IPv4 address" on, download the **private SSH key**, and create.
4. Note the server's **public IP address**.
5. Open the web port: on the instance page click the **subnet**, then its **security list**, then
   **Add Ingress Rules** with Source CIDR `0.0.0.0/0`, IP protocol TCP, destination port `80`.

**B. Install the site** (from your PC, in PowerShell or a terminal)

```bash
ssh -i path/to/your-key.key ubuntu@YOUR_SERVER_IP

git clone https://github.com/hrushikeshnarale2-sketch/placementpilot.git
cd placementpilot
cp .env.example .env && nano .env      # fill in GROQ_API_KEY, save with Ctrl+O, exit with Ctrl+X
bash scripts/setup_server.sh
```

If the GitHub repo is private, `git clone` asks for your GitHub username and a password. GitHub
does not accept your account password there: create a token at
<https://github.com/settings/tokens> (classic, with the `repo` scope) and paste it as the password.

The script installs Docker, opens port 80 on the server's own firewall, builds the image (10 to
20 minutes the first time) and starts the site. When it finishes, open `http://YOUR_SERVER_IP`.

**C. Day to day**

```bash
git pull && sudo docker compose up -d --build     # publish a newer version
sudo docker compose logs --tail 50                # see what the app is doing
sudo docker compose down                          # stop the site
```

Profiles, resumes, plans and interview history live on Docker volumes, so they survive rebuilds
and reboots. The site restarts by itself if the server reboots.

Things to know about this option:

- The address is plain `http://` on an IP. Browsers show "Not secure", which is fine for a demo.
  HTTPS needs a domain name (ask if you want it added).
- Pick the Ampere (ARM) shape. The other free shape, `VM.Standard.E2.1.Micro`, has 1 GB of
  memory. The script adds swap on small machines, but the site will be slow there.
- Oracle may reclaim Always Free servers that sit idle for a week
  (see <https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm>).
  If the site stops answering, start the instance again from the console.

**D. Your own domain with HTTPS (Cloudflare Tunnel, free)**

The tunnel is a small container that dials out from the server to Cloudflare, so visitors reach the
site through Cloudflare's HTTPS and the server needs no open web port. Its IP address stays private,
and nobody can skip Cloudflare to fake their address and dodge the sign-in limits.

1. Put the domain on Cloudflare: Option 2, step 6, points 1 to 4 (nameservers at the registrar).
2. Cloudflare dashboard -> **Zero Trust** -> **Networks** -> **Tunnels** -> **Create a tunnel** ->
   **Cloudflared** -> name it `placementpilot` -> **Save**. On the install page, copy the long token
   after `--token` (or `service install`). Skip the install commands: Docker runs cloudflared for you.
3. Next page, **Public hostname**: subdomain empty, domain `yourdomain.in`, path empty,
   service type **HTTP**, URL `app:8000` -> **Save**. Cloudflare creates the DNS record itself.
4. On the server, `nano .env` and set:

   ```
   COOKIE_SECURE=true
   DOCS_ENABLED=false
   CLIENT_IP_HEADER=cf-connecting-ip
   PP_BIND=127.0.0.1
   COMPOSE_PROFILES=tunnel
   TUNNEL_TOKEN=the-token-from-point-2
   ```

5. `sudo docker compose up -d` and open `https://yourdomain.in`. The tunnel shows **Healthy** in
   Cloudflare. `http://YOUR_SERVER_IP` stops answering, which is intended.
6. Optional: remove the port 80 ingress rule from the Oracle security list (A5); nothing uses it now.

With the tunnel, the Oracle server keeps its own SQLite database on a Docker volume, so Neon is not
needed. Option 2's step 8 (rate limit rule, Bot Fight Mode, Groq usage limit) applies here too.

## Option 2: Hugging Face Spaces + your own domain (needs Hugging Face PRO)

Docker Spaces on free CPU now need a PRO subscription (creating one fails with
`402 Payment Required`). Static Spaces are still free, but this app needs Docker. Use Option 1 unless
you already pay for PRO.

### How the pieces fit

```
Visitor's browser
   │  https://yourdomain.me
   ▼
Cloudflare (DNS, free HTTPS certificate, firewall, flood protection)
   │
   ▼
Cloudflare Worker  (deploy/cloudflare-worker.js: forwards each request, keeps your domain in the address bar)
   │
   ▼
Hugging Face Space (runs our Docker image: FastAPI + web pages + the two search models)
   │                      │
   ▼                      ▼
Neon Postgres          Groq / Gemini
(accounts, profiles,   (the language model; key kept in the Space's secrets)
 reports, scores)
```

- **Hugging Face Space** runs the app. Free: 2 CPUs, 16 GB of memory. It sleeps after about two
  days without visitors and the next visit wakes it in about a minute.
- **Neon** keeps the data. A free Space wipes its disk whenever it restarts, so without an outside
  database every account would disappear. Chat history and uploaded resume files still live on the
  Space's disk and are lost on a restart; the parsed resume, scores and plans are in Postgres.
- **Cloudflare + Worker** put the site on your own domain. Skip steps 5 to 7 if the `hf.space`
  address is enough.
- **n8n is not needed.** It automates tasks between apps; hosting does not use it.

### Step 1. Database (Neon, about 5 minutes)

1. Sign up at <https://neon.tech> (free plan) and create a project, region **Singapore** (closest to India).
2. On the project dashboard click **Connect** and copy the connection string. It looks like
   `postgresql://user:password@ep-xxxx.ap-southeast-1.aws.neon.tech/neondb?sslmode=require`.
3. Keep it private: it is the password to your database. The app creates its tables by itself on
   first start.

### Step 2. Hugging Face account and token

1. Sign up at <https://huggingface.co/join>.
2. Create a token with **Write** access at <https://huggingface.co/settings/tokens>.

### Step 3. Publish the Space (PowerShell, in the project folder)

```powershell
.\.venv\Scripts\Activate.ps1
git pull origin main
pip install -r requirements.txt
hf auth login                                              # paste the Write token
python scripts/deploy_space.py YOUR_HF_USERNAME/placementpilot --set-secrets
```

The script creates the Space, copies `GROQ_API_KEY`, `GOOGLE_API_KEY`, `GITHUB_TOKEN`,
`ADZUNA_APP_ID`/`ADZUNA_APP_KEY`,
`CALENDARIFIC_API_KEY` and `TEACHER_CODE` from your `.env` into the Space's encrypted secrets, and always sets the public-site
switches `COOKIE_SECURE=true`, `AUTH_REQUIRED=true` and `DOCS_ENABLED=false`. Only files tracked by
git are uploaded, so `.env`, local databases and uploaded resumes stay on your PC.

### Step 4. Connect the database and check the Space

1. Open `https://huggingface.co/spaces/YOUR_HF_USERNAME/placementpilot` -> **Settings** ->
   **Variables and secrets** -> **New secret**: name `DATABASE_URL`, value = the Neon string.
   (Set it here, not in your local `.env`, so your laptop keeps its own SQLite database.)
2. The Space rebuilds. The first build takes 10 to 15 minutes; watch it under **Logs**.
3. When it says **Running**, open the direct address. Find it under the **⋮** menu ->
   **Embed this Space** -> **Direct URL**, e.g. `https://your-hf-username-placementpilot.hf.space`.
4. Create an account, fill in the profile, ask a chat question. Then **Settings** -> **Restart
   this Space** and sign in again: if your account is still there, Neon is working.

### Step 5. Domain (optional)

- Free: the GitHub Student Developer Pack (<https://education.github.com/pack>) has included a free
  `.me` (Namecheap) or `.tech` domain for a year. Check the pack's current offers.
- Paid: Namecheap, GoDaddy or Hostinger, roughly ₹200 to ₹900 a year for `.in`, `.me` or `.xyz`.

### Step 6. Put the domain on Cloudflare (free)

1. Sign up at <https://dash.cloudflare.com> -> **Add a domain** -> type your domain -> **Free** plan.
2. Cloudflare shows two nameservers, like `ada.ns.cloudflare.com` and `bob.ns.cloudflare.com`.
3. At the shop where you bought the domain, open the domain -> **Nameservers** -> **Custom DNS**,
   and replace what is there with those two. Save.
4. Wait for Cloudflare's email that the domain is **Active** (usually under an hour, at most a day).
5. In Cloudflare, **SSL/TLS** -> set mode to **Full (strict)**, and turn on **Always Use HTTPS**.

### Step 7. The Worker that serves the Space on your domain

1. Cloudflare dashboard -> **Workers & Pages** -> **Create** -> **Create Worker** -> name it
   `placementpilot` -> **Deploy** -> **Edit code**.
2. Replace the sample code with the contents of `deploy/cloudflare-worker.js` -> **Deploy**.
3. Worker -> **Settings** -> **Variables and Secrets** -> **Add**: name `ORIGIN`, type Text,
   value = the Space's direct URL from step 4 (no trailing slash) -> **Deploy**.
4. Worker -> **Settings** -> **Domains & Routes** -> **Add** -> **Custom domain** -> your domain
   (for example `placementpilot.me`, or `app.yourdomain.me`). Cloudflare creates the DNS record and
   the HTTPS certificate itself.
5. Open `https://yourdomain.me`. Sign in, ask a chat question and check the answer streams in.

The Worker overwrites `X-Forwarded-For` with the visitor's real address (taken from Cloudflare,
not from the visitor), so the app's per-address limits on sign-in attempts still work.

The app believes that address only when the request also carries the Worker's secret, because anyone
can call the `hf.space` URL directly with a made-up `X-Forwarded-For`. Make one long random value (40+
characters from a password manager's generator), then add it in two places:

- Worker -> **Settings** -> **Variables and Secrets** -> **Add**: name `PROXY_SECRET`, type **Secret**.
- `.env` as `PROXY_SECRET=...`, then run step 3's deploy command again (it uploads it as a Space secret).

Without it the app falls back to the address Hugging Face's own proxy saw (`TRUSTED_PROXY_HOPS=1`).

### Step 8. Lock it down (5 minutes)

- Cloudflare -> **Security** -> **WAF** -> **Rate limiting rules**: one free rule, for example
  path contains `/auth/` -> 20 requests per 10 seconds per IP -> Block. (The app limits this too.)
- Cloudflare -> **Security** -> **Bots**: turn on **Bot Fight Mode**.
- Groq and Google AI Studio: set a usage limit or alert, in case someone floods the chat.
- Use a long random `TEACHER_CODE` and share it only with teachers.

### Publishing a new version

Commit, push, then run step 3's deploy command again. The Worker, domain and database need no change.

## Option 3: Your laptop with a share link (demo day)

Nothing to deploy: run the site locally and open a temporary tunnel to it.

```bash
make api                                           # terminal 1
cloudflared tunnel --url http://localhost:8000     # terminal 2, prints a https://....trycloudflare.com link
```

Install `cloudflared` from <https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/>.
The link works only while both terminals are running.

## Any other Docker host

```bash
docker build -t placementpilot .
docker run -e GROQ_API_KEY=... -p 8000:8000 placementpilot
```

The container listens on `$PORT` (default 8000), which is what Render, Railway and Fly expect.

## Before you share the link

- **Logins are on.** Students create an account with email and password and only ever see their
  own data. Set `TEACHER_CODE` in `.env` to a phrase only your teachers know; they enter it when
  creating a teacher account, which shows every student's progress (read-only).
- **Sign-up is open.** Anyone with the link can create a student account, and every request spends
  your Groq quota (limit: 20 chat requests a minute per account).
- **HTTPS.** Spaces and Cloudflare serve HTTPS, and the deploy script sets `COOKIE_SECURE=true`. On a
  plain-http host (the Oracle server or a laptop link), passwords travel unencrypted: fine for a class
  demo, but ask students not to reuse a real password.
- **Storage resets on Spaces unless `DATABASE_URL` points to Postgres.** With Neon (step 1 above),
  accounts, profiles, reports and plans survive restarts; chat history and uploaded files do not.
- **First answer after a start is slower.** The models load in the background as the server starts
  (about 20 s).
- **Security headers are always on.** Every page is sent with a content security policy (scripts only
  from the site itself), `nosniff`, a strict referrer policy and, over HTTPS, HSTS. `/docs` is off on
  the public site (`DOCS_ENABLED=false`).
