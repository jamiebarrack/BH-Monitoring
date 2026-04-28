#!/usr/bin/env python3
"""
Barrack Hill Monitoring System
================================
Monitors news, government announcements, and parliamentary activity for
Barrack Hill PR firm clients. Sends email alerts when relevant content is found.

Run once:   python monitor.py
Keep running continuously:  python monitor.py --schedule

Edit clients.json to add/remove/modify clients being monitored.
Edit .env to change email settings, API keys, and check frequency.
"""
import argparse
import json
import logging
import os
import sys

import config

# Configure logging before any other imports that use it
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL, logging.INFO),
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def load_clients() -> list[dict]:
    try:
        with open(config.CLIENTS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        clients = [c for c in data.get("clients", []) if c.get("active", True)]
        logger.info("Loaded %d active client(s): %s", len(clients), ", ".join(c["name"] for c in clients))
        return clients
    except FileNotFoundError:
        logger.error("clients.json not found at %s", config.CLIENTS_FILE)
        raise SystemExit("Cannot start: clients.json is missing.")
    except json.JSONDecodeError as e:
        logger.error("clients.json has invalid JSON: %s", e)
        raise SystemExit("Cannot start: clients.json has a formatting error. Check for missing commas or brackets.")


def run_once(clients: list[dict]) -> None:
    """Perform one full monitoring cycle."""
    from sources import news, government, parliament
    from core import relevance, notifier, storage

    logger.info("=" * 60)
    logger.info("Starting monitoring cycle...")

    # Load seen articles
    seen = storage.load()
    seen = storage.prune_old(seen)

    # ── Fetch from all sources ───────────────────────────────────────────────
    logger.info("Fetching news articles...")
    news_articles = news.fetch_all(clients)

    logger.info("Fetching government releases...")
    gov_articles = government.fetch_all()

    logger.info("Fetching parliamentary activity...")
    parl_articles = parliament.fetch_all(clients)

    all_articles = news_articles + gov_articles + parl_articles
    logger.info("Total articles fetched: %d", len(all_articles))

    # ── Filter out already-seen articles ────────────────────────────────────
    new_articles = [a for a in all_articles if storage.is_new(a["url"], seen)]
    logger.info("New (unseen) articles: %d", len(new_articles))

    if not new_articles:
        logger.info("Nothing new since last run. No email will be sent.")
        storage.save(seen)
        return

    # ── Mark all new articles as seen immediately ────────────────────────────
    # (even ones that turn out irrelevant, so we don't re-process them next run)
    for article in new_articles:
        storage.mark_seen(article["url"], article.get("title", ""), seen)
    storage.save(seen)

    # ── AI relevance assessment ──────────────────────────────────────────────
    logger.info("Assessing relevance with AI (this may take a minute)...")
    assessed = relevance.assess_articles(new_articles, clients)

    relevant = [a for a in assessed if a.get("relevant_clients")]
    logger.info(
        "Relevant articles found: %d (out of %d new)",
        len(relevant),
        len(new_articles),
    )

    # ── Send email digest ────────────────────────────────────────────────────
    if relevant:
        logger.info("Sending email digest...")
        notifier.send_digest(relevant)
    else:
        logger.info("No relevant articles found. No email will be sent.")

    logger.info("Monitoring cycle complete.")
    logger.info("=" * 60)


def run_scheduled() -> None:
    """Run on a repeating schedule using APScheduler."""
    try:
        from apscheduler.schedulers.blocking import BlockingScheduler
        from apscheduler.triggers.interval import IntervalTrigger
    except ImportError:
        logger.error("APScheduler not installed. Run: pip install apscheduler")
        raise SystemExit(1)

    clients = load_clients()

    scheduler = BlockingScheduler(timezone="America/Toronto")
    scheduler.add_job(
        func=lambda: run_once(clients),
        trigger=IntervalTrigger(hours=config.CHECK_INTERVAL_HOURS),
        id="monitoring_cycle",
        name="BH Monitoring Cycle",
        replace_existing=True,
        max_instances=1,
    )

    logger.info(
        "Scheduler started. Will check every %d hour(s). Press Ctrl+C to stop.",
        config.CHECK_INTERVAL_HOURS,
    )

    # Run immediately on startup, then on schedule
    run_once(clients)

    try:
        scheduler.start()
    except KeyboardInterrupt:
        logger.info("Scheduler stopped by user.")
        scheduler.shutdown()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Barrack Hill Monitoring System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python monitor.py               Run a single check right now
  python monitor.py --schedule    Run continuously on a schedule (recommended)
  python monitor.py --test-email  Send a test email to verify your settings
        """,
    )
    parser.add_argument(
        "--schedule",
        action="store_true",
        help=f"Run continuously, checking every {config.CHECK_INTERVAL_HOURS} hour(s)",
    )
    parser.add_argument(
        "--test-email",
        action="store_true",
        help="Send a test email to verify your email settings are working",
    )
    args = parser.parse_args()

    # Validate config before doing anything
    config.validate()

    if args.test_email:
        _send_test_email()
        return

    if args.schedule:
        run_scheduled()
    else:
        clients = load_clients()
        run_once(clients)


def _send_test_email() -> None:
    from core import notifier

    logger.info("Sending test email to: %s", ", ".join(config.ALERT_RECIPIENTS))
    test_articles = [
        {
            "title": "Test Alert: BH Monitoring System is Working",
            "url": "https://www.barrackhillgroup.com",
            "source_name": "BH Monitoring System",
            "source_type": "news",
            "published": "Right now",
            "summary": "This is a test alert to confirm your monitoring system is correctly configured and can send email notifications.",
            "relevant_clients": [
                {
                    "client_name": "Test Client",
                    "priority": "high",
                    "reason": "This is a test notification to verify the email system is working correctly.",
                }
            ],
        }
    ]
    success = notifier.send_digest(test_articles)
    if success:
        logger.info("Test email sent successfully.")
    else:
        logger.error("Test email failed. Check your SMTP settings in .env")
        sys.exit(1)


if __name__ == "__main__":
    main()
