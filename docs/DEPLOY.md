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

1. Put the domain on Cloudflare: sign up at <https://dash.cloudflare.com> -> **Add a domain** -> your
   domain -> **Free** plan. Cloudflare shows two nameservers (like `ada.ns.cloudflare.com`); at the shop
   where you bought the domain, open **Nameservers** -> **Custom DNS** and replace what is there with those
   two. Wait for Cloudflare's email that the domain is **Active** (usually under an hour, at most a day).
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

The Oracle server keeps its own SQLite database on a Docker volume, so no outside database is needed.

**E. Lock it down (5 minutes)**

- Cloudflare -> **Security** -> **WAF** -> **Rate limiting rules**: one free rule, for example
  path contains `/auth/` -> 20 requests per 10 seconds per IP -> Block. (The app limits this too.)
- Cloudflare -> **Security** -> **Bots**: turn on **Bot Fight Mode**.
- Groq and Google AI Studio: set a usage limit or alert, in case someone floods the chat.
- Use a long random `TEACHER_CODE` and share it only with teachers.

## Option 2: Your laptop with a share link (demo day)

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
- **HTTPS.** The Cloudflare Tunnel (Option 1 D) serves HTTPS; set `COOKIE_SECURE=true` with it. On a
  plain-http address (the server's IP or a laptop link), passwords travel unencrypted: fine for a class
  demo, but ask students not to reuse a real password.
- **Storage.** SQLite on the server's Docker volume keeps accounts, profiles, reports, plans and forum
  posts across restarts. Point `DATABASE_URL` at Postgres for a host without a disk.
- **First answer after a start is slower.** The models load in the background as the server starts
  (about 20 s).
- **Security headers are always on.** Every page is sent with a content security policy (scripts only
  from the site itself), `nosniff`, a strict referrer policy and, over HTTPS, HSTS. `/docs` is off on
  the public site (`DOCS_ENABLED=false`).
