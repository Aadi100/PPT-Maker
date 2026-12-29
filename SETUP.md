# Setting up Radixyn Slides on your server

Written for Ubuntu 22.04 or 24.04 with 12 GB RAM and no GPU. Everything runs on the CPU.
Commands with `sudo` change the server, so read each one before you run it.

## 1. Install system packages
```bash
sudo apt update
sudo apt install -y python3-venv python3-pip poppler-utils fonts-crosextra-carlito \
     fonts-crosextra-caladea fonts-liberation fontconfig libcairo2 unzip
sudo apt install -y --no-install-recommends libreoffice-impress
```
- LibreOffice makes the PDFs and exact previews (about 300 to 500 MB of RAM while converting).
  `--no-install-recommends` skips the desktop extras you don't need on a server.
- Carlito and Caladea have the same letter widths as Calibri and Cambria, so PDFs match PowerPoint.

## 2. Put the app in place
```bash
sudo useradd --system --create-home --shell /usr/sbin/nologin radixyn
sudo mkdir -p /opt/radixyn-slides /var/lib/radixyn-slides
sudo git clone https://github.com/Aadi100/PPT-Maker /opt/radixyn-slides   # or: sudo unzip radixyn-slides-v11.zip -d /opt/
sudo chown -R radixyn:radixyn /opt/radixyn-slides /var/lib/radixyn-slides
cd /opt/radixyn-slides
sudo -u radixyn python3 -m venv .venv
sudo -u radixyn .venv/bin/pip install -r requirements.txt
sudo bash scripts/setup_fonts.sh                 # Urdu fonts + font-name mapping for PDFs
fc-match "Urdu Typesetting"                      # should print Noto Nastaliq Urdu
```

## 3. Settings
```bash
sudo -u radixyn cp .env.example .env
sudo -u radixyn nano .env
```
Fill in at least `RS_BASE_URL`, `RS_ADMIN_TOKEN`, `RS_DATA_DIR=/var/lib/radixyn-slides`, and the three shared
settings `RADIXYN_MONGODB_URI`, `RADIXYN_ACCOUNTS_DB` (the accounts database name) and `RADIXYN_SECRET`. Use the same
values in the summarizer and the WhatsApp assistant, so one Radixyn account works in all of them.

The data is stored in MongoDB. Use either a local server (`mongodb://localhost:27017`, install MongoDB Community)
or MongoDB Atlas (`mongodb+srv://user:password@cluster.mongodb.net/`). You can switch between them by changing
only `RADIXYN_MONGODB_URI` (or `MONGODB_URI`, which takes priority for this tool). The slide maker's own
collections go in the database `RS_MONGODB_DB` (default `radixyn_slides`).

**AI key.** Leave `RS_AI_PROVIDER=mock` to try the app with no key (the text is a rough demo).
For real decks, create an API key at platform.deepseek.com (it needs a small prepaid balance), then set
`RS_AI_PROVIDER=deepseek` and `DEEPSEEK_API_KEY`. `deepseek-flash` is the default model; `deepseek-v4-pro`
writes better and costs about 3 times more. DeepSeek charges double on weekdays 01:00-04:00 and 06:00-10:00 UTC
(6-9 AM and 11 AM-3 PM in Pakistan).

**Pictures and video clips.** `RS_IMAGE_SOURCE=auto` (the default) uses Openverse and Wikimedia Commons with no
key. For more and better photos, add free keys: `PEXELS_API_KEY` (pexels.com/api), `UNSPLASH_ACCESS_KEY`
(unsplash.com/developers) and `PIXABAY_API_KEY` (pixabay.com/api/docs). Video clips need a Pexels or Pixabay
key; without one, decks get photos only and the video switch is hidden. `RS_MAX_VIDEOS` sets clips per deck on
paid plans (default 2; free accounts get 1). Each clip is up to 40 seconds and 25 MB, so decks with clips are
bigger to download.

## 4. Start it
```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8080 --workers 1
curl -s http://127.0.0.1:8080/api/health
```
Keep `--workers 1`: limits and the job queue live in that one process. Two decks are built at the same time
(`RS_MAX_PARALLEL_JOBS`); more wait in line.

## 5. Web address and HTTPS
Point a subdomain such as `slides.radixyn.com` at the server, then:
```bash
sudo apt install -y nginx certbot python3-certbot-nginx
# add an nginx server block that proxies your domain to http://127.0.0.1:8080, then:
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d slides.radixyn.com
```
The app trusts `X-Forwarded-For` for the guest limit, so keep it behind nginx (port 8080 stays local).

## 6. Payments (shared by all Radixyn tools)
Plans are `free`, `pro` ($5) and `max` ($12) in every Radixyn tool, and one payment unlocks all of them.
Only one tool needs to receive the payment webhooks, because they write to the shared accounts database.
If the summarizer already receives them, skip the webhook steps here and only add the client token and prices.

**Paddle** (cards, Paddle handles tax as merchant of record):
1. In Paddle, create a product "Radixyn" with two monthly prices, Pro and Max. Put their `pri_...` IDs in
   `RADIXYN_PADDLE_PRICE_PRO` and `RADIXYN_PADDLE_PRICE_MAX`.
2. Developer tools > Authentication: create a client-side token, put it in `RADIXYN_PADDLE_CLIENT_TOKEN`.
3. Developer tools > Notifications: add a destination `https://slides.radixyn.com/billing/paddle` with the
   subscription events (created, activated, updated, canceled, paused, resumed) and transaction.completed.
   Copy its secret key to `RADIXYN_PADDLE_WEBHOOK_SECRET`.
4. Add your domain to Paddle's approved website list, test with `RADIXYN_PADDLE_ENV=sandbox`, then switch to
   `production` with production IDs. Restart: `sudo systemctl restart radixyn-slides`.

**Gumroad** (optional): make Pro and Max membership products. Put their product IDs in
`RADIXYN_GUMROAD_PRODUCT_PRO` / `_MAX` and their pages in `RADIXYN_GUMROAD_URL_PRO` / `_MAX`. Set
`RADIXYN_GUMROAD_SECRET` to a long random string, and in Gumroad > Settings > Advanced set the Ping URL to
`https://slides.radixyn.com/billing/gumroad/<that secret>`. Buyers who use the same email as their Radixyn
account get the plan straight away; buyers who pay first get it when they sign up with that email.

**By hand** (for bank transfer, JazzCash or Easypaisa buyers):
```bash
curl -X POST https://slides.radixyn.com/api/admin/plan -H "Authorization: Bearer $RS_ADMIN_TOKEN" \
  -H "Content-Type: application/json" -d '{"email": "buyer@example.com", "plan": "pro", "days": 31}'
```
Numbers for the month: `curl https://slides.radixyn.com/api/admin/stats -H "Authorization: Bearer $RS_ADMIN_TOKEN"`

## 7. Backups and upkeep
- Back up `/var/lib/radixyn-slides` (decks) and the MongoDB databases `radixyn_slides` and `radixyn_accounts` (every account and plan; `mongodump` or Atlas backups) daily.
- Old decks and uploaded files are kept until users delete them. To clear uploads older than 30 days:
  `find /var/lib/radixyn-slides/sources -mtime +30 -delete`
- Logs: `journalctl -u radixyn-slides -f`

## 8. Check it end to end
Open the site, make a deck from a topic, change one slide, download the PowerPoint and the PDF, and open the
.pptx in PowerPoint or Google Slides. Then make an Urdu deck and check the text runs right to left.

## 9. Check the AI's slides with your key (optional, under $0.10)
Once `RS_AI_PROVIDER=deepseek` and `DEEPSEEK_API_KEY` are in `.env`, run this once from the app folder:

```
cd /opt/radixyn-slides
sudo -u radixyn .venv/bin/python scripts/ai_quality_check.py
```

It makes up to 20 small test decks (English, Urdu, Roman Urdu, from topics, a document and templates, no photos)
and stops once the AI cost passes $0.10. With deepseek-flash a deck costs about $0.005 ($0.01 in busy hours),
so all 20 usually fit; the first 8 already cover every language, a document and templates. It stops at once if the key or model name is wrong. It prints where the report is, usually
the `reports/ai-quality-<date>/` folder inside the data folder. Open `report.md` to read it, and send back `report.json` so the prompts can be
tuned. The report holds no keys. The test decks are in the same folder as `.pptx` files.

### Running the AI check on a Windows PC instead
You don't need the server for the AI check. Install Python 3.11 or newer from python.org (tick "Add python.exe
to PATH") and Git for Windows, then in PowerShell:

```
git clone https://github.com/Aadi100/PPT-Maker
cd PPT-Maker
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env
notepad .env
```

In Notepad, put your DeepSeek key after `DEEPSEEK_API_KEY=` and change the `RS_DATA_DIR=` line to `RS_DATA_DIR=data`, then
save. Run the check:

```
.venv\Scripts\python scripts\ai_quality_check.py
```

The report is in `data\reports\ai-quality-<date>\`. On Windows the slides use your real Office fonts. Icons are
drawn as simple rings unless the Cairo library is installed, which doesn't affect the AI report.

### Running the web app on a Windows PC (for trying it out)
In the PPT-Maker folder, set these lines in `.env`, then start it:

```
RS_BASE_URL=http://localhost:8080
RS_DATA_DIR=data
RADIXYN_MONGODB_URI=mongodb://localhost:27017   # or your Atlas URI
RADIXYN_ACCOUNTS_DB=radixyn_accounts
```

```
.venv\Scripts\python -m uvicorn app.main:app --port 8080
```

Open http://localhost:8080 in your browser. Stop it with Ctrl+C.

**To see the templates' designs in the editor, install LibreOffice** (free, from libreoffice.org, the normal
Windows installer). The app finds it in `C:\Program Files\LibreOffice` by itself; nothing else is needed, because
the slide pictures are made with `pypdfium2`, which `pip install -r requirements.txt` adds. Without LibreOffice
the editor only draws a quick text sketch of each slide and the PDF download is off; the PowerPoint download
always has the full design. After installing it, or after any `git pull`, stop the server with Ctrl+C, run
`.venv\Scripts\pip install -r requirements.txt`, and start it again.
