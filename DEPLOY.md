# Deploying to the VPS (ppt-maker.radixyn.com)

Ubuntu server, app in `~/ppt-maker`, service `ppt-maker` on `127.0.0.1:8030`, nginx in front with HTTPS.
It shares the server's existing MongoDB but uses its own databases (`radixyn_slides`, `radixyn_accounts`).

## 1. Checks (read-only)
```bash
mongosh --quiet --eval 'db.adminCommand({listDatabases:1}).databases.map(d=>d.name)'   # works without a login?
which certbot; sudo ss -tlnp | grep 8030 || echo "8030 free"
```

## 2. Code and dependencies
```bash
sudo apt update
sudo apt install -y python3-venv libreoffice-impress libreoffice-writer poppler-utils libcairo2 fontconfig \
  fonts-liberation fonts-crosextra-carlito fonts-crosextra-caladea unzip nginx certbot python3-certbot-nginx
cd ~ && git clone https://github.com/Aadi100/PPT-Maker.git ppt-maker-src && cp -a ppt-maker-src/. ppt-maker/ && rm -rf ppt-maker-src
cd ~/ppt-maker
python3 -m venv .venv && .venv/bin/pip install -U pip && .venv/bin/pip install -r requirements.txt
bash scripts/setup_fonts.sh        # Urdu fonts
chmod +x deploy.sh
```

## 3. Server .env (never commit it)
```bash
cd ~/ppt-maker && cp .env.example .env && chmod 600 .env
python3 -c "import secrets; print('RADIXYN_SECRET=' + secrets.token_urlsafe(48))" >> .env
python3 -c "import secrets; print('RS_ADMIN_TOKEN=' + secrets.token_urlsafe(32))" >> .env
nano .env
```
Set: `RS_BASE_URL=https://ppt-maker.radixyn.com`, `RS_DATA_DIR=/home/ubuntu/ppt-maker/data`,
`RADIXYN_MONGODB_URI=mongodb://localhost:27017` (add user:pass if Mongo needs a login),
`DEEPSEEK_API_KEY=...`. Remove the empty `RADIXYN_SECRET=` / `RS_ADMIN_TOKEN=` lines from the template so only the
generated ones remain. Optional: Pexels/Unsplash/Pixabay keys, Paddle/Gumroad keys.

## 4. systemd service
```bash
sudo tee /etc/systemd/system/ppt-maker.service >/dev/null <<'EOF'
[Unit]
Description=Radixyn Slides (ppt-maker)
After=network.target mongod.service

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/ppt-maker
ExecStart=/home/ubuntu/ppt-maker/.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8030 --workers 1
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload && sudo systemctl enable --now ppt-maker
```
The app reads `~/ppt-maker/.env` itself. Keep `--workers 1`: limits and the job queue live in that process.

## 5. nginx and HTTPS
```bash
sudo tee /etc/nginx/sites-available/ppt-maker >/dev/null <<'EOF'
server {
    listen 80;
    listen [::]:80;
    server_name ppt-maker.radixyn.com;
    client_max_body_size 30m;
    location / {
        proxy_pass http://127.0.0.1:8030;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 300s;
    }
}
EOF
sudo ln -s /etc/nginx/sites-available/ppt-maker /etc/nginx/sites-enabled/ppt-maker
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d ppt-maker.radixyn.com
```

## 6. Verify
```bash
systemctl is-active ppt-maker
curl -s http://127.0.0.1:8030/api/health
curl -sI https://ppt-maker.radixyn.com | head -1
sudo journalctl -u ppt-maker -n 50 --no-pager
```

## Redeploy, logs, restart, roll back
```bash
cd ~/ppt-maker && ./deploy.sh                          # pull, install, restart, health check
sudo journalctl -u ppt-maker -f                        # live logs
sudo systemctl restart ppt-maker                       # restart
git log --oneline -5                                   # roll back: pick an older commit, then
git checkout <commit> && sudo systemctl restart ppt-maker   # (git checkout main && ./deploy.sh to return)
```
Data lives in MongoDB and `~/ppt-maker/data` (decks). Back up both: `mongodump --db radixyn_slides --db radixyn_accounts`.
