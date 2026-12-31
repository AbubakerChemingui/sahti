# Deployment

| | Course demo | Public server |
|---|---|---|
| **Runs on** | One laptop, no internet needed | A Linux server with a domain name |
| **How** | [README, Getting started](../README.md#getting-started) | The steps below |
| **Medical data** | A draft, with a banner on every screen | Only data that a pharmacist has validated: the server refuses a draft |
| **Today** | ✅ This is what the defense shows | The steps were tried. There is no public server, because the data is not validated yet ([#51](https://github.com/AbubakerChemingui/sahti/issues/51)) |

What runs where: ![Deployment view](diagrams/d10_deployment.png)

## Steps for a public server

You need Python 3.10 or newer, git, nginx, a certificate for your domain (for example from Let's Encrypt) and a mailbox that can send emails. Replace `sahti.example.tn` with your domain.

**1. The code, with a user of its own**

```bash
sudo useradd --system --create-home --home-dir /srv/sahti --shell /usr/sbin/nologin sahti
sudo -u sahti git clone https://github.com/AbubakerChemingui/sahti.git /srv/sahti/app
sudo -u sahti mkdir -m 700 /srv/sahti/data
sudo -u sahti python3 -m venv /srv/sahti/app/.venv
sudo -u sahti /srv/sahti/app/.venv/bin/pip install -r /srv/sahti/app/requirements.txt
```

**2. The settings,** in `/etc/sahti.env`, which only root may read (`sudo chmod 600 /etc/sahti.env`):

```bash
SAHTI_PUBLIC_DEPLOYMENT=true
SAHTI_DATABASE_URL=sqlite:////srv/sahti/data/sahti.db
SAHTI_JWT_SECRET=first-random-value
SAHTI_FIELD_ENCRYPTION_KEY=second-random-value
SAHTI_SMTP_HOST=smtp.example.tn
SAHTI_SMTP_USER=no-reply@sahti.example.tn
SAHTI_SMTP_PASSWORD=password-of-the-mailbox
SAHTI_MAIL_FROM="Sahti <no-reply@sahti.example.tn>"
```

- Make each of the two random values with `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`.
- Keep a copy of `SAHTI_FIELD_ENCRYPTION_KEY` in a safe place outside this server. Without it, nobody can read the accounts and health records again.
- The server does not start when a secret or the mailbox is missing. The other settings are explained in [`.env.example`](../.env.example).

**3. The service,** in `/etc/systemd/system/sahti.service`. Start it with `sudo systemctl enable --now sahti`.

```ini
[Unit]
Description=Sahti
After=network-online.target

[Service]
User=sahti
WorkingDirectory=/srv/sahti/app
EnvironmentFile=/etc/sahti.env
ExecStart=/srv/sahti/app/.venv/bin/python -m uvicorn app.main:app --app-dir backend --port 8001 \
    --proxy-headers --forwarded-allow-ips 127.0.0.1
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

One process only, because the active medical data is kept in its memory. `--proxy-headers` gives the server the address of each visitor, which the limit on sign-ins needs.

**4. HTTPS,** in `/etc/nginx/conf.d/sahti.conf`. Then run `sudo nginx -t && sudo systemctl reload nginx`.

```nginx
server {
    listen 80;
    server_name sahti.example.tn;
    return 301 https://$host$request_uri;
}
server {
    listen 443 ssl;
    server_name sahti.example.tn;
    ssl_certificate     /etc/letsencrypt/live/sahti.example.tn/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/sahti.example.tn/privkey.pem;
    client_max_body_size 10m;
    location / {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

**5. The medical data.** Until it is active, people can create an account, but the server answers `E-DATA-002` to a profile or a consultation. Create an account for the administrator in the app, then, on the server, as root:

```bash
set -a; . /etc/sahti.env; set +a
cd /srv/sahti/app && export PYTHONPATH=backend
runuser -u sahti -- .venv/bin/python -m app.admin_cli promote admin@example.tn
.venv/bin/python -m app.admin_cli login admin@example.tn    # prints the line to run next
.venv/bin/python -m app.admin_cli import <folder of the validated data>
.venv/bin/python -m app.admin_cli activate <importId>
```

**6. Check it**

| Command | Expected |
|---|---|
| `curl https://sahti.example.tn/api/v1/health` | `"status":"ok"` and the version of the data |
| `curl -I http://sahti.example.tn/` | `301`, to the `https://` address |
| `curl -s -o /dev/null -D - https://sahti.example.tn/` | `200`, with `strict-transport-security` |

## Backup, update, going back

- **Backup,** while the server runs: `sudo -u sahti python3 -c "import sqlite3; sqlite3.connect('/srv/sahti/data/sahti.db').backup(sqlite3.connect('/srv/sahti/data/copy.db'))"`. Then take `copy.db` to another place. It is sealed: useless without the key, for a thief and for you.
- **Restore:** stop the service, copy `copy.db` over `sahti.db`, start the service.
- **Update:** make a backup, run `sudo -u sahti git -C /srv/sahti/app pull`, install the requirements again (step 1) and restart the service. New columns are added to the database at the start.
- **Go back to an older version:** `sudo -u sahti git -C /srv/sahti/app checkout <commit>` and restart. For the medical data, activate the older version again.
- **Logs:** `journalctl -u sahti -o cat > sahti.log`: one JSON line for each event, without personal data. `.venv/bin/python scripts/metrics_report.py sahti.log` counts from them.

## What was tried, and what is not done

On 31 December 2026 every step was run on one machine with Python 3.13, nginx 1.24, a test certificate and a test mail server: wrong settings refused, the draft refused, a consultation over HTTPS, a reset code by email, the limit on sign-ins, backup, restore, update and going back. The service was started with the command of its file, without systemd itself.

Not done: the choice of a host, logs kept for 30 days, alerts, a watch on the availability, PostgreSQL and more than one process ([#59](https://github.com/AbubakerChemingui/sahti/issues/59)).
