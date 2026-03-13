#!/bin/bash
set -euo pipefail

echo "=== Global Radio Monitor — VPS Setup ==="

apt-get update && apt-get upgrade -y
apt-get install -y ca-certificates curl gnupg lsb-release git ffmpeg

install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
chmod a+r /etc/apt/keyrings/docker.gpg
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | tee /etc/apt/sources.list.d/docker.list > /dev/null
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
systemctl enable docker
systemctl start docker

read -rp "Repository URL (leave blank to use current directory): " REPO_URL
if [[ -n "${REPO_URL}" ]]; then
  rm -rf /opt/global-radio-monitor
  git clone "$REPO_URL" /opt/global-radio-monitor
else
  mkdir -p /opt/global-radio-monitor
  rsync -a --delete ./ /opt/global-radio-monitor/
fi
cd /opt/global-radio-monitor

cp -n .env.example .env
read -rp "ANTHROPIC_API_KEY: " ANTHROPIC_API_KEY
read -rsp "DASHBOARD_PASSWORD: " DASHBOARD_PASSWORD
echo
SECRET_KEY=$(openssl rand -hex 32)
sed -i "s|^ANTHROPIC_API_KEY=.*|ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY}|" .env
sed -i "s|^DASHBOARD_PASSWORD=.*|DASHBOARD_PASSWORD=${DASHBOARD_PASSWORD}|" .env
sed -i "s|^SECRET_KEY=.*|SECRET_KEY=${SECRET_KEY}|" .env

mkdir -p data/digests data/logs
chmod -R 755 data

docker compose -f deploy/docker-compose.yml build
cp deploy/radio-monitor.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable radio-monitor
systemctl start radio-monitor

sleep 30
systemctl --no-pager status radio-monitor || true

echo ""
echo "✅ Setup complete!"
echo "Dashboard: http://$(curl -s ifconfig.me)"
echo "Username: admin"
echo "Password: [what you entered]"
echo "Logs: journalctl -u radio-monitor -f"
