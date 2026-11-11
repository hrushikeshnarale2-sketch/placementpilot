# Hosting PlacementPilot

The API and the web pages run as one Docker container, so any host that runs a Dockerfile works.
The app loads two models (embeddings and a reranker) and needs about 2 GB of memory, which rules
out most free tiers (Render and Railway give 0.5 GB). Three options that cost nothing:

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

## Option 2: Hugging Face Spaces (public link, free, no server to manage)

A free Space gives 2 CPUs and 16 GB of memory. It sleeps after about two days without visitors
and wakes on the next visit.

1. Create a free account at <https://huggingface.co/join>.
2. Create a token with **write** access at <https://huggingface.co/settings/tokens>.
3. In the project folder, with the virtual environment active:

   ```bash
   hf auth login                 # paste the token
   python scripts/deploy_space.py YOUR_USERNAME/placementpilot --set-secrets
   ```

   The script creates the Space, copies `GROQ_API_KEY` (and the model names) from your local `.env`
   into the Space's encrypted secrets, and uploads the code. Only files tracked by git are sent,
   so `.env` itself, uploaded resumes and local databases stay on your machine.
4. Open `https://huggingface.co/spaces/YOUR_USERNAME/placementpilot`. The first build takes
   10 to 15 minutes (it installs the libraries, downloads both models and builds the knowledge
   base into the image). After that the site is at `https://YOUR_USERNAME-placementpilot.hf.space`.

To publish a newer version, commit your changes and run the same command again.
Prefer not to let the script touch your keys? Leave out `--set-secrets` and add `GROQ_API_KEY`
by hand under the Space's **Settings -> Variables and secrets**.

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
- **Plain http.** Without HTTPS, passwords travel unencrypted between the browser and the server.
  Fine for a class demo; ask students not to reuse a real password. With a domain and HTTPS, set
  `COOKIE_SECURE=true`.
- **Storage resets on Spaces.** On a free Space the database, uploads and plans are wiped whenever the
  Space restarts or wakes from sleep. Run through the demo flow again after a restart.
- **First answer is slower.** The models load on the first question after a start (about 20 s).
