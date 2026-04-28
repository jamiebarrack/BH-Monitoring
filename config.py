import os
import logging
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")

_recipients_raw = os.getenv("ALERT_RECIPIENTS", "")
ALERT_RECIPIENTS = [r.strip() for r in _recipients_raw.split(",") if r.strip()]

ALERT_FROM_NAME = os.getenv("ALERT_FROM_NAME", "BH Monitoring System")
ALERT_FROM_EMAIL = os.getenv("ALERT_FROM_EMAIL", SMTP_USERNAME)

CHECK_INTERVAL_HOURS = int(os.getenv("CHECK_INTERVAL_HOURS", "4"))

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

CLIENTS_FILE = os.path.join(os.path.dirname(__file__), "clients.json")
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
SEEN_ARTICLES_FILE = os.path.join(DATA_DIR, "seen_articles.json")

AI_MODEL = "claude-haiku-4-5-20251001"

REQUEST_TIMEOUT = 20
MAX_ARTICLES_PER_SOURCE = 30


def validate():
    errors = []
    if not ANTHROPIC_API_KEY or ANTHROPIC_API_KEY.startswith("sk-ant-YOUR"):
        errors.append("ANTHROPIC_API_KEY is not set in your .env file")
    if not SMTP_USERNAME:
        errors.append("SMTP_USERNAME is not set in your .env file")
    if not SMTP_PASSWORD:
        errors.append("SMTP_PASSWORD is not set in your .env file")
    if not ALERT_RECIPIENTS:
        errors.append("ALERT_RECIPIENTS is not set in your .env file")
    if errors:
        for e in errors:
            logging.error("Config error: %s", e)
        raise SystemExit(
            "\nConfiguration incomplete. Please edit your .env file and fix the above errors."
        )
