"""
Fetches news articles from Google News (via RSS) and major Canadian news outlets.

Google News RSS allows keyword searches, so we generate targeted queries for
each client's name and key topics. This catches both direct mentions and
contextually relevant stories.
"""
import logging
import time
from urllib.parse import quote_plus

import feedparser
import requests

import config

logger = logging.getLogger(__name__)

# Google News RSS — highly reliable for Canadian news
GOOGLE_NEWS_RSS = "https://news.google.com/rss/search?q={query}&hl=en-CA&gl=CA&ceid=CA:en"

# Permanent RSS feeds for major Canadian outlets (general top stories)
CANADIAN_OUTLET_FEEDS = [
    {"name": "CBC News",          "url": "https://www.cbc.ca/cmlink/rss-topstories"},
    {"name": "CBC Politics",      "url": "https://www.cbc.ca/cmlink/rss-politics"},
    {"name": "CBC Business",      "url": "https://www.cbc.ca/cmlink/rss-business"},
    {"name": "National Post",     "url": "https://nationalpost.com/feed"},
    {"name": "Globe and Mail",    "url": "https://www.theglobeandmail.com/arc/outboundfeeds/rss/category/politics/"},
    {"name": "Montreal Gazette",  "url": "https://montrealgazette.com/feed"},
    {"name": "Toronto Star",      "url": "https://www.thestar.com/search/?f=rss&t=article&c=news*&l=50&s=start_time&sd=desc"},
    {"name": "Ottawa Citizen",    "url": "https://ottawacitizen.com/feed"},
    {"name": "Vancouver Sun",     "url": "https://vancouversun.com/feed"},
    {"name": "iPolitics",         "url": "https://ipolitics.ca/feed/"},
    {"name": "Hill Times",        "url": "https://www.hilltimes.com/feed"},
    {"name": "BNN Bloomberg CA",  "url": "https://www.bnnbloomberg.ca/rss"},
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; BH-Monitoring/1.0; "
        "https://github.com/barrackhillgroup/bh-monitoring)"
    )
}


def fetch_all(clients: list[dict]) -> list[dict]:
    """
    Fetch news articles from:
    1. Google News targeted searches per client
    2. General Canadian news outlet RSS feeds
    """
    articles = []
    seen_urls: set[str] = set()

    # 1. Targeted Google News searches per client
    queries = _build_google_queries(clients)
    for query_info in queries:
        url = GOOGLE_NEWS_RSS.format(query=quote_plus(query_info["query"]))
        fetched = _fetch_rss(url, source_name=f"Google News ({query_info['label']})")
        new = _dedupe(fetched, seen_urls)
        articles.extend(new)
        # Be polite to Google News
        time.sleep(1)

    # 2. General Canadian outlet feeds
    for outlet in CANADIAN_OUTLET_FEEDS:
        fetched = _fetch_rss(outlet["url"], source_name=outlet["name"])
        new = _dedupe(fetched, seen_urls)
        articles.extend(new)

    logger.info("News: fetched %d unique articles total.", len(articles))
    return articles


def _build_google_queries(clients: list[dict]) -> list[dict]:
    """Build targeted Google News search queries from client profiles."""
    queries = []

    for client in clients:
        if not client.get("active", True):
            continue

        # Direct name search
        for name in client.get("direct_names", [client["name"]]):
            queries.append({
                "query": f'"{name}" Canada',
                "label": f"{client['name']} — direct",
            })

        # Keyword-based searches (captures stories even without name mention)
        for kw in client.get("keywords", []):
            # Only add keyword searches that are not already covered by direct names
            if kw not in client.get("direct_names", []):
                queries.append({
                    "query": kw,
                    "label": f"{client['name']} — {kw[:30]}",
                })

    # General Canadian political/government news for context
    queries.append({"query": "Canada government policy announcement", "label": "Canada Gov General"})

    return queries


def _fetch_rss(url: str, source_name: str) -> list[dict]:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=config.REQUEST_TIMEOUT)
        resp.raise_for_status()
        feed = feedparser.parse(resp.content)
    except requests.RequestException as e:
        logger.warning("Could not fetch %s (%s): %s", source_name, url, e)
        return []

    articles = []
    for entry in feed.entries[: config.MAX_ARTICLES_PER_SOURCE]:
        article_url = entry.get("link", "")
        if not article_url:
            continue

        summary = _clean_text(
            entry.get("summary", "")
            or entry.get("description", "")
        )

        published = ""
        if hasattr(entry, "published"):
            published = entry.published

        articles.append(
            {
                "title": _clean_text(entry.get("title", "No title")),
                "url": article_url,
                "summary": summary[:600],
                "source_name": source_name,
                "source_type": "news",
                "published": published,
            }
        )

    return articles


def _dedupe(articles: list[dict], seen_urls: set) -> list[dict]:
    new = []
    for a in articles:
        if a["url"] not in seen_urls:
            seen_urls.add(a["url"])
            new.append(a)
    return new


def _clean_text(text: str) -> str:
    """Strip HTML tags and extra whitespace."""
    import re
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()
