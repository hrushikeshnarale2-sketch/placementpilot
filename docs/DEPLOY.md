# Hosting PlacementPilot

The API and the web pages run as one Docker container, so any host that runs a Dockerfile works.
The app loads two models (embeddings and a reranker) and needs about 2 GB of memory, which rules
out most free tiers (Render and Railway give 0.5 GB). Two options that cost nothing:

## Option 1: Hugging Face Spaces (public link, free)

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

- **There is no login.** Anyone with the link can use the site, and every request spends your
  Groq quota. The built-in limit is 20 chat requests a minute per user id. Share the link with
  the people who need it, or add `--private` to keep the Space to yourself.
- **Profiles are picked by user id**, so a visitor who types someone else's id sees that profile.
  Do not upload a resume you would not show the class.
- **Storage resets.** On a free Space the database, uploads and plans are wiped whenever the
  Space restarts or wakes from sleep. Run through the demo flow again after a restart.
- **First answer is slower.** The models load on the first question after a start (about 20 s).
