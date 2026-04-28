# Barrack Hill Monitoring System

Automatically monitors news, Canadian government announcements, and parliamentary committee activity for your clients. Sends you an email alert whenever something relevant is published.

---

## What It Monitors

### 1. News
- Searches Google News for each client by name and relevant keywords
- Monitors CBC, Globe and Mail, National Post, Montreal Gazette, Ottawa Citizen, iPolitics, Hill Times, and other major Canadian outlets
- **Smart matching**: flags stories relevant to a client's sector even if the client isn't named (e.g. a story about Canadian UAV policy would be flagged for a drone company client)

### 2. Government Releases
Monitors all major federal departments including:
- Health Canada & PHAC
- Transport Canada
- Infrastructure Canada
- Department of National Defence
- Innovation, Science and Economic Development Canada (ISED)
- Department of Justice Canada
- Finance Canada, Treasury Board, and more

### 3. Parliamentary Committees
Monitors all major House of Commons standing committees plus Senate committees, including:
- HESA (Health)
- TRAN (Transport, Infrastructure and Communities)
- NDDN (National Defence)
- JUST (Justice and Human Rights)
- INDU (Industry and Technology)
- And 10+ more

---

## Setup (One Time)

### Step 1 — Install Python
Download and install **Python 3.11 or later** from https://www.python.org/downloads/

### Step 2 — Run Setup
Open a terminal (Mac: Terminal app, Windows: Command Prompt), navigate to this folder, and run:

```bash
bash setup.sh
```

This creates the Python environment and the configuration file.

### Step 3 — Configure Your Settings

Open the `.env` file in a text editor (e.g. Notepad, TextEdit) and fill in:

| Setting | What to enter |
|---------|--------------|
| `ANTHROPIC_API_KEY` | Your Claude AI API key from https://console.anthropic.com |
| `SMTP_USERNAME` | Your Gmail address (e.g. `you@gmail.com`) |
| `SMTP_PASSWORD` | A Gmail **App Password** (see note below) |
| `ALERT_RECIPIENTS` | Email(s) that receive alerts, comma-separated |
| `CHECK_INTERVAL_HOURS` | How often to check — default is `4` (every 4 hours) |

**Gmail App Password**: Go to your Google Account → Security → 2-Step Verification → App passwords. Create a new app password for "Mail". Use that 16-character password, not your normal Gmail password.

### Step 4 — Test Your Email

```bash
source venv/bin/activate
python monitor.py --test-email
```

You should receive a test email within a minute. If you don't, check your spam folder and your `.env` settings.

---

## Running the System

### Run one check right now
```bash
source venv/bin/activate
python monitor.py
```

### Run continuously on a schedule (recommended)
```bash
source venv/bin/activate
python monitor.py --schedule
```

This checks for new content every 4 hours (configurable in `.env`). Leave this running in the background or set it up as an automated task (see below).

---

## Keeping It Running Automatically

### Mac — Run at login
Open Terminal and run:
```bash
crontab -e
```
Add this line (replace `/path/to/BH-Monitoring` with the actual path to this folder):
```
0 */4 * * * cd /path/to/BH-Monitoring && venv/bin/python monitor.py >> data/monitor.log 2>&1
```
This runs the monitor every 4 hours and saves a log.

### Windows — Task Scheduler
1. Open **Task Scheduler** (search for it in the Start menu)
2. Click **Create Basic Task**
3. Name it: `BH Monitoring`
4. Trigger: **Daily**, repeat every **4 hours**
5. Action: **Start a program**
6. Program: `C:\path\to\BH-Monitoring\venv\Scripts\python.exe`
7. Arguments: `monitor.py`
8. Start in: `C:\path\to\BH-Monitoring`

---

## Managing Clients

Client profiles are stored in `clients.json`. Open it in any text editor.

### Adding a new client

Find the `"clients"` array and add a new entry following this pattern:

```json
{
  "name": "Client Name",
  "active": true,
  "description": "What they do, in one or two sentences.",
  "direct_names": [
    "Client Name",
    "Any alternate name or abbreviation"
  ],
  "industry": "Their industry and sector",
  "topics": [
    "Topic relevant to them even if not mentioned by name",
    "Another relevant topic area"
  ],
  "keywords": [
    "search term 1",
    "search term 2"
  ],
  "government_departments": [
    "Department of Health Canada"
  ],
  "watch_committees": ["HESA", "TRAN"],
  "committee_topics": [
    "health committee study topic",
    "transport issue they care about"
  ]
}
```

**Tip**: The more detail you add to `topics`, the smarter the matching. Think about: what government policy areas affect them? What industry news would they care about? What types of funding or regulatory changes matter?

### Pausing a client
Set `"active": false` to stop monitoring without deleting their profile.

### Committee codes reference

| Code | Committee |
|------|-----------|
| HESA | Health |
| TRAN | Transport, Infrastructure and Communities |
| NDDN | National Defence |
| JUST | Justice and Human Rights |
| INDU | Industry and Technology |
| FINA | Finance |
| SECU | Public Safety and National Security |
| ENVI | Environment and Sustainable Development |
| AGRI | Agriculture and Agri-Food |
| INAN | Indigenous and Northern Affairs |
| HUMA | Human Resources, Skills and Social Development |
| OGGO | Government Operations and Estimates |
| JUST | Justice and Human Rights |

---

## Understanding the Emails

Emails group alerts by client. Each alert shows:

- **Priority badge** — `HIGH` (direct mention or urgent), `MEDIUM` (relevant industry news), `LOW` (background context)
- **Source type** — News / Government Release / Parliamentary
- **Headline** — clickable link to the full story
- **Why flagged** — one-sentence explanation from the AI

---

## Cost

The system uses Claude AI (Haiku model) for relevance matching. Typical cost is under **$1–3 per month** depending on how many clients you monitor and how frequently you run checks.

You can monitor your API usage at https://console.anthropic.com

---

## Troubleshooting

**No emails arriving**
- Run `python monitor.py --test-email` — if this fails, your SMTP settings in `.env` are wrong
- Check your spam folder
- Make sure you used a Gmail App Password, not your regular Gmail password

**"Configuration incomplete" error**
- Open `.env` and make sure all required fields are filled in (no placeholder text left)

**"clients.json has a formatting error"**
- Open `clients.json` in a code editor (or https://jsonlint.com) to check for missing commas or brackets

**Too many or too few alerts**
- Too many: Add more specificity to `topics` in `clients.json`, or set `CHECK_INTERVAL_HOURS` to a higher number
- Too few: Check that `active` is `true` for each client, and that their `topics` list is comprehensive

**Logs**
- Run `python monitor.py` and watch the terminal output
- For more detail, set `LOG_LEVEL=DEBUG` in your `.env`
