#!/bin/bash
# Deploys the app to a Google Cloud Compute Engine VM (Debian 12).
# Run on the VM:   bash deploy_gcp.sh
# Safe to run again later: it pulls the latest code and restarts the app,
# but keeps the existing database (delete job_tracker.db first to reset it).
#
#   Internet --port 80--> nginx --127.0.0.1:8000--> gunicorn (Flask app) --> job_tracker.db
set -euo pipefail

REPO="${REPO:-https://github.com/lzapas/cs348-job-application-db.git}"
APP_DIR=/opt/jobtracker
APP_USER=jobtracker

# 1. System packages. unattended-upgrades installs security updates automatically.
sudo apt-get update
sudo apt-get install -y git python3-venv nginx unattended-upgrades

# 2. A system user with no login shell runs the app, so a bug in the app can't act as root.
if ! id "$APP_USER" >/dev/null 2>&1; then
    sudo useradd --system --home-dir "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"
fi

# 3. Get the code (first run: clone, later runs: pull).
if [ ! -d "$APP_DIR/.git" ]; then
    sudo mkdir -p "$APP_DIR"
    sudo chown "$APP_USER:$APP_USER" "$APP_DIR"
    sudo -u "$APP_USER" git clone "$REPO" "$APP_DIR"
else
    sudo -u "$APP_USER" git -C "$APP_DIR" pull
fi

# 4. Python packages in a virtual environment.
sudo -u "$APP_USER" python3 -m venv "$APP_DIR/venv"
sudo -u "$APP_USER" "$APP_DIR/venv/bin/pip" install --quiet -r "$APP_DIR/requirements.txt"

# 5. Create the database with the sample data, only if it doesn't exist yet.
if [ ! -f "$APP_DIR/job_tracker.db" ]; then
    (cd "$APP_DIR" && sudo -u "$APP_USER" venv/bin/python init_db.py > /dev/null)
fi

# 6. Run the app with gunicorn as a service: starts on boot, restarts if it crashes.
#    It only listens on 127.0.0.1, so it can't be reached from outside except through nginx.
#    (Flask's debug mode is never used here; python app.py is only for local development.)
sudo tee /etc/systemd/system/jobtracker.service > /dev/null <<EOF
[Unit]
Description=Job Application Tracker (gunicorn)
After=network.target

[Service]
User=$APP_USER
WorkingDirectory=$APP_DIR
ExecStart=$APP_DIR/venv/bin/gunicorn --workers 2 --bind 127.0.0.1:8000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable jobtracker
sudo systemctl restart jobtracker

# 7. nginx receives requests on port 80 and passes them to gunicorn.
sudo tee /etc/nginx/sites-available/jobtracker > /dev/null <<'EOF'
server {
    listen 80 default_server;
    server_tokens off;   # don't advertise the nginx version

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
EOF
sudo ln -sf /etc/nginx/sites-available/jobtracker /etc/nginx/sites-enabled/jobtracker
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl restart nginx

echo
echo "Done. The app is running at: http://$(curl -s -H 'Metadata-Flavor: Google' \
  http://metadata.google.internal/computeMetadata/v1/instance/network-interfaces/0/access-configs/0/external-ip \
  || echo '<this VM external IP>')"
