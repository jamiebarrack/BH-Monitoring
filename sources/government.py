"""
Monitors Canadian federal government news releases and announcements.

Sources:
- Canada.ca Atom feed (all departments)
- Individual department Atom feeds for key departments
- Each item is tagged with its source department for the AI to use when
  assessing client relevance.
"""
import logging
import time

import feedparser
import requests

import config

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; BH-Monitoring/1.0; "
        "https://github.com/barrackhillgroup/bh-monitoring)"
    )
}

# Federal government Atom/RSS feeds.
# Canada.ca department feeds follow the pattern:
#   https://www.canada.ca/en/{department-slug}.atom
# The general news feed covers all releases across all departments.
GOVERNMENT_FEEDS = [
    # ── General / cross-government ───────────────────────────────────────────
    {
        "name": "Canada.ca — All News Releases",
        "url": "https://www.canada.ca/en/news.atom",
        "department": "Government of Canada",
    },
    # ── Health ───────────────────────────────────────────────────────────────
    {
        "name": "Health Canada",
        "url": "https://www.canada.ca/en/health-canada/news.atom",
        "department": "Health Canada",
    },
    {
        "name": "Public Health Agency of Canada (PHAC)",
        "url": "https://www.canada.ca/en/public-health/news.atom",
        "department": "Public Health Agency of Canada",
    },
    # ── Transport & Infrastructure ───────────────────────────────────────────
    {
        "name": "Transport Canada",
        "url": "https://www.canada.ca/en/transport-canada/news.atom",
        "department": "Transport Canada",
    },
    {
        "name": "Infrastructure Canada",
        "url": "https://www.canada.ca/en/office-infrastructure/news.atom",
        "department": "Infrastructure Canada",
    },
    # ── Economy & Industry ──────────────────────────────────────────────────
    {
        "name": "Innovation, Science and Economic Development Canada (ISED)",
        "url": "https://www.canada.ca/en/innovation-science-economic-development/news.atom",
        "department": "Innovation Science and Economic Development Canada",
    },
    {
        "name": "Finance Canada",
        "url": "https://www.canada.ca/en/department-finance/news.atom",
        "department": "Department of Finance Canada",
    },
    {
        "name": "Agriculture and Agri-Food Canada",
        "url": "https://www.canada.ca/en/agriculture-agri-food/news.atom",
        "department": "Agriculture and Agri-Food Canada",
    },
    # ── Defence & Safety ────────────────────────────────────────────────────
    {
        "name": "Department of National Defence",
        "url": "https://www.canada.ca/en/department-national-defence/news.atom",
        "department": "Department of National Defence",
    },
    {
        "name": "Public Safety Canada",
        "url": "https://www.canada.ca/en/public-safety-canada/news.atom",
        "department": "Public Safety Canada",
    },
    {
        "name": "Royal Canadian Mounted Police (RCMP)",
        "url": "https://www.canada.ca/en/royal-canadian-mounted-police/news.atom",
        "department": "Royal Canadian Mounted Police",
    },
    # ── Justice & Law ────────────────────────────────────────────────────────
    {
        "name": "Department of Justice Canada",
        "url": "https://www.canada.ca/en/department-justice/news.atom",
        "department": "Department of Justice Canada",
    },
    # ── Environment & Natural Resources ─────────────────────────────────────
    {
        "name": "Environment and Climate Change Canada",
        "url": "https://www.canada.ca/en/environment-climate-change/news.atom",
        "department": "Environment and Climate Change Canada",
    },
    {
        "name": "Natural Resources Canada",
        "url": "https://www.canada.ca/en/natural-resources-canada/news.atom",
        "department": "Natural Resources Canada",
    },
    # ── Social ───────────────────────────────────────────────────────────────
    {
        "name": "Employment and Social Development Canada",
        "url": "https://www.canada.ca/en/employment-social-development/news.atom",
        "department": "Employment and Social Development Canada",
    },
    {
        "name": "Indigenous Services Canada",
        "url": "https://www.canada.ca/en/indigenous-services-canada/news.atom",
        "department": "Indigenous Services Canada",
    },
    {
        "name": "Crown-Indigenous Relations and Northern Affairs",
        "url": "https://www.canada.ca/en/crown-indigenous-relations-northern-affairs/news.atom",
        "department": "Crown-Indigenous Relations and Northern Affairs Canada",
    },
    # ── Trade & Foreign Affairs ──────────────────────────────────────────────
    {
        "name": "Global Affairs Canada",
        "url": "https://www.canada.ca/en/global-affairs/news.atom",
        "department": "Global Affairs Canada",
    },
    # ── Treasury & Government Operations ─────────────────────────────────────
    {
        "name": "Treasury Board of Canada Secretariat",
        "url": "https://www.canada.ca/en/treasury-board-secretariat/news.atom",
        "department": "Treasury Board of Canada Secretariat",
    },
    {
        "name": "Public Services and Procurement Canada",
        "url": "https://www.canada.ca/en/public-services-procurement/news.atom",
        "department": "Public Services and Procurement Canada",
    },
]


def fetch_all() -> list[dict]:
    """Fetch news releases from all configured federal government feeds."""
    articles = []
    seen_urls: set[str] = set()

    for feed_info in GOVERNMENT_FEEDS:
        fetched = _fetch_feed(feed_info)
        for item in fetched:
            if item["url"] not in seen_urls:
                seen_urls.add(item["url"])
                articles.append(item)
        time.sleep(0.5)

    logger.info("Government: fetched %d unique releases.", len(articles))
    return articles


def _fetch_feed(feed_info: dict) -> list[dict]:
    url = feed_info["url"]
    dept = feed_info["department"]
    name = feed_info["name"]

    try:
        resp = requests.get(url, headers=HEADERS, timeout=config.REQUEST_TIMEOUT)
        resp.raise_for_status()
        feed = feedparser.parse(resp.content)
    except requests.RequestException as e:
        logger.warning("Could not fetch government feed %s: %s", name, e)
        return []

    items = []
    for entry in feed.entries[: config.MAX_ARTICLES_PER_SOURCE]:
        entry_url = entry.get("link", "")
        if not entry_url:
            continue

        # Atom feeds use 'summary' or 'content'
        summary = ""
        if hasattr(entry, "content") and entry.content:
            summary = entry.content[0].get("value", "")
        if not summary:
            summary = entry.get("summary", "")
        summary = _clean_text(summary)

        published = ""
        if hasattr(entry, "published"):
            published = entry.published
        elif hasattr(entry, "updated"):
            published = entry.updated

        # Prepend department name so the AI knows which department this is from
        source_name = f"{dept} (via canada.ca)"

        items.append(
            {
                "title": _clean_text(entry.get("title", "No title")),
                "url": entry_url,
                "summary": summary[:600],
                "source_name": source_name,
                "source_type": "government",
                "department": dept,
                "published": published,
            }
        )

    return items


def _clean_text(text: str) -> str:
    import re
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()
