#!/usr/bin/env bash
# Set up PlacementPilot on a fresh Ubuntu server (written for Oracle Cloud's Always Free VM).
# Run it from inside the cloned repo:   bash scripts/setup_server.sh
# Safe to run again: it only installs what is missing, then rebuilds and restarts the site.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f .env ] || ! grep -Eq '^(GROQ_API_KEY|GOOGLE_API_KEY)=.+' .env; then
  echo "No API key found. Create the settings file first:"
  echo "    cp .env.example .env && nano .env      # fill in GROQ_API_KEY, save with Ctrl+O, exit with Ctrl+X"
  exit 1
fi

if ! command -v docker >/dev/null || ! sudo docker compose version >/dev/null 2>&1; then
  echo "Installing Docker..."
  sudo apt-get update -y
  sudo apt-get install -y docker.io docker-compose-v2
  sudo systemctl enable --now docker
fi

# Oracle's Ubuntu images block every port except SSH on the machine itself (separately from the
# cloud firewall), so allow web traffic on port 80 and keep the rule across reboots.
if ! sudo iptables -C INPUT -p tcp --dport 80 -j ACCEPT 2>/dev/null; then
  echo "Opening port 80 on the server firewall..."
  sudo iptables -I INPUT 1 -p tcp --dport 80 -j ACCEPT
  if command -v netfilter-persistent >/dev/null; then sudo netfilter-persistent save; fi
fi

# Models need about 2 GB. Add swap on small machines so the build and first start do not run out.
if [ "$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)" -lt 3500 ] && [ ! -f /swapfile ]; then
  echo "Less than 4 GB of memory: adding a 4 GB swap file..."
  sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

echo "Building and starting PlacementPilot (the first build takes 10 to 20 minutes)..."
sudo docker compose up -d --build

echo "Waiting for the site to answer..."
for _ in $(seq 1 60); do
  if curl -fsS http://localhost/health >/dev/null 2>&1; then
    ip=$(curl -fsS --max-time 5 https://ifconfig.me 2>/dev/null || echo "YOUR_SERVER_IP")
    echo "PlacementPilot is running: http://$ip"
    exit 0
  fi
  sleep 5
done
echo "The site did not answer yet. Check the log with:  sudo docker compose logs --tail 50"
exit 1
