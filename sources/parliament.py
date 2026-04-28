"""
Monitors the House of Commons and Senate for:
- Committee study announcements and new activities
- New committee reports
- Bill progress on tracked legislation

The House of Commons publishes RSS/Atom feeds per committee, and a general
committees feed. The Senate publishes similar feeds.
"""
import logging
import re
import time

import feedparser
import requests
from bs4 import BeautifulSoup

import config

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; BH-Monitoring/1.0; "
        "https://github.com/barrackhillgroup/bh-monitoring)"
    )
}

# House of Commons — general committee activities feed
HOC_COMMITTEES_FEED = "https://www.ourcommons.ca/en/rss/committees"

# Individual committee feeds (House of Commons)
# Format: https://www.ourcommons.ca/Committees/en/{CODE}/rss
HOC_COMMITTEE_FEEDS = [
    {"code": "AGRI", "name": "Standing Committee on Agriculture and Agri-Food"},
    {"code": "CIMM", "name": "Standing Committee on Citizenship and Immigration"},
    {"code": "ENVI", "name": "Standing Committee on Environment and Sustainable Development"},
    {"code": "FINA", "name": "Standing Committee on Finance"},
    {"code": "HESA", "name": "Standing Committee on Health"},
    {"code": "INAN", "name": "Standing Committee on Indigenous and Northern Affairs"},
    {"code": "INDU", "name": "Standing Committee on Industry and Technology"},
    {"code": "JUST", "name": "Standing Committee on Justice and Human Rights"},
    {"code": "NDDN", "name": "Standing Committee on National Defence"},
    {"code": "OGGO", "name": "Standing Committee on Government Operations and Estimates"},
    {"code": "PACP", "name": "Standing Committee on Public Accounts"},
    {"code": "SECU", "name": "Standing Committee on Public Safety and National Security"},
    {"code": "TRAN", "name": "Standing Committee on Transport, Infrastructure and Communities"},
    {"code": "HUMA", "name": "Standing Committee on Human Resources, Skills and Social Development"},
    {"code": "ACVA", "name": "Standing Committee on Veterans Affairs"},
    {"code": "ETHI", "name": "Standing Committee on Access to Information, Privacy and Ethics"},
]

# Senate committee feeds
SENATE_FEEDS = [
    {
        "name": "Senate of Canada — Committee News",
        "url": "https://sencanada.ca/en/rss/committees/",
    },
    {
        "name": "Senate of Canada — Latest News",
        "url": "https://sencanada.ca/en/rss/",
    },
]

# LEGISinfo — track progress of bills across all stages
LEGISINFO_FEED = "https://www.parl.ca/legisinfo/en/bills/rss"


def fetch_all(clients: list[dict]) -> list[dict]:
    """
    Fetch parliamentary activity.
    Prioritises committees that are relevant to at least one active client.
    """
    articles = []
    seen_urls: set[str] = set()

    # Collect committee codes that any active client cares about
    watched_codes = _watched_committee_codes(clients)

    # 1. General HOC committees feed
    general = _fetch_feed(HOC_COMMITTEES_FEED, "House of Commons — Committees (General)")
    for item in general:
        if item["url"] not in seen_urls:
            seen_urls.add(item["url"])
            articles.append(item)

    # 2. Individual committee feeds — watched committees first, then the rest
    ordered = sorted(
        HOC_COMMITTEE_FEEDS,
        key=lambda c: (0 if c["code"] in watched_codes else 1),
    )
    for committee in ordered:
        url = f"https://www.ourcommons.ca/Committees/en/{committee['code']}/rss"
        source_name = f"HOC Committee — {committee['name']} ({committee['code']})"
        fetched = _fetch_feed(url, source_name)
        for item in fetched:
            if item["url"] not in seen_urls:
                seen_urls.add(item["url"])
                articles.append(item)
        time.sleep(0.3)

    # 3. Senate feeds
    for sf in SENATE_FEEDS:
        fetched = _fetch_feed(sf["url"], sf["name"])
        for item in fetched:
            if item["url"] not in seen_urls:
                seen_urls.add(item["url"])
                articles.append(item)

    # 4. LEGISinfo bill tracker
    bills = _fetch_feed(LEGISINFO_FEED, "Parliament of Canada — Bills (LEGISinfo)")
    for item in bills:
        if item["url"] not in seen_urls:
            seen_urls.add(item["url"])
            articles.append(item)

    logger.info("Parliament: fetched %d unique items.", len(articles))
    return articles


def _watched_committee_codes(clients: list[dict]) -> set[str]:
    codes = set()
    for client in clients:
        if client.get("active", True):
            codes.update(client.get("watch_committees", []))
    return codes


def _fetch_feed(url: str, source_name: str) -> list[dict]:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=config.REQUEST_TIMEOUT)
        resp.raise_for_status()
        feed = feedparser.parse(resp.content)
    except requests.RequestException as e:
        logger.warning("Could not fetch parliamentary feed %s: %s", source_name, e)
        return []

    items = []
    for entry in feed.entries[: config.MAX_ARTICLES_PER_SOURCE]:
        entry_url = entry.get("link", "")
        if not entry_url:
            continue

        summary = ""
        if hasattr(entry, "content") and entry.content:
            summary = entry.content[0].get("value", "")
        if not summary:
            summary = entry.get("summary", entry.get("description", ""))
        summary = _clean_text(summary)

        published = ""
        if hasattr(entry, "published"):
            published = entry.published
        elif hasattr(entry, "updated"):
            published = entry.updated

        items.append(
            {
                "title": _clean_text(entry.get("title", "No title")),
                "url": entry_url,
                "summary": summary[:600],
                "source_name": source_name,
                "source_type": "parliament",
                "published": published,
            }
        )

    return items


def _clean_text(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()
