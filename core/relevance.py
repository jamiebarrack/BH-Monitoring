"""
Uses Claude AI to determine which clients an article is relevant to.

Each article is evaluated against all active clients in a single API call,
making this both fast and cost-efficient. Uses prompt caching so the client
profiles (which don't change) are only billed once per cache lifetime.
"""
import json
import logging
from typing import Any

import anthropic

import config

logger = logging.getLogger(__name__)

_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    return _client


def _build_client_profiles_text(clients: list[dict]) -> str:
    lines = []
    for c in clients:
        lines.append(f"CLIENT: {c['name']}")
        lines.append(f"  Description: {c['description']}")
        lines.append(f"  Industry/Sector: {c['industry']}")
        lines.append(f"  Direct names to watch for: {', '.join(c.get('direct_names', [c['name']]))}")
        lines.append(f"  Topics relevant to this client: {'; '.join(c.get('topics', []))}")
        lines.append(f"  Government departments they care about: {'; '.join(c.get('government_departments', []))}")
        if c.get("committee_topics"):
            lines.append(f"  Parliamentary topics to watch: {'; '.join(c['committee_topics'])}")
        lines.append("")
    return "\n".join(lines)


SYSTEM_PROMPT = """You are an intelligence analyst working for Barrack Hill, a Canadian public relations firm. Your job is to review news stories, government announcements, and parliamentary activities, and determine which of the firm's clients should be alerted.

A story is relevant to a client if ANY of the following are true:
- The client is directly mentioned by name
- The story is about their industry or sector in a way that could affect their business, reputation, or strategy
- A government department they deal with has made an announcement that could affect them
- A parliamentary committee is studying something that overlaps with their work
- A competitor, partner, or key stakeholder is mentioned in a significant way
- There is a funding opportunity, regulatory change, or policy shift that affects their space
- There is negative press about their industry that they should be aware of proactively

Be generous in your interpretation — it is better to flag something borderline than to miss something important. However, do not flag articles that have no plausible connection to the client.

For priority levels:
- HIGH: Client is directly named, or there is urgent/negative coverage, or an immediate action opportunity (funding opens, regulatory deadline)
- MEDIUM: Relevant industry or government news that affects the client's space
- LOW: Background context or tangentially relevant news worth knowing"""


def assess_articles(
    articles: list[dict[str, Any]],
    clients: list[dict],
) -> list[dict[str, Any]]:
    """
    For each article, determine which clients it is relevant to.

    Returns the same article list but with each article enriched with a
    'relevant_clients' key: a list of dicts with keys:
        client_name, priority (high/medium/low), reason
    """
    if not articles or not clients:
        return articles

    active_clients = [c for c in clients if c.get("active", True)]
    if not active_clients:
        return articles

    client_profiles_text = _build_client_profiles_text(active_clients)
    client_names = [c["name"] for c in active_clients]

    results = []
    # Process in batches of 10 articles to keep prompts manageable
    batch_size = 10
    for batch_start in range(0, len(articles), batch_size):
        batch = articles[batch_start : batch_start + batch_size]
        enriched = _assess_batch(batch, client_profiles_text, client_names)
        results.extend(enriched)

    return results


def _assess_batch(
    articles: list[dict],
    client_profiles_text: str,
    client_names: list[str],
) -> list[dict]:
    articles_text = ""
    for i, article in enumerate(articles, 1):
        articles_text += f"\nARTICLE {i}:\n"
        articles_text += f"  Title: {article.get('title', 'No title')}\n"
        articles_text += f"  Source: {article.get('source_name', 'Unknown')}\n"
        articles_text += f"  Type: {article.get('source_type', 'news')}\n"
        if article.get("summary"):
            articles_text += f"  Summary: {article['summary'][:500]}\n"

    user_message = f"""Here are the current client profiles you are monitoring for:

{client_profiles_text}

---

Please evaluate each of the following {len(articles)} articles and determine which clients (if any) should be alerted. Only include a client if the article is genuinely relevant to them.

{articles_text}

---

Respond with a JSON array. Each element corresponds to one article (in the same order), and contains:
- "article_index": the article number (1-based)
- "relevant_clients": an array of objects, each with:
    - "client_name": exact client name from the list above
    - "priority": "high", "medium", or "low"
    - "reason": one clear sentence explaining why this client should see this article

If an article is not relevant to any client, set "relevant_clients" to an empty array [].

Return only valid JSON. No explanation outside the JSON."""

    try:
        ai = _get_client()
        response = ai.messages.create(
            model=config.AI_MODEL,
            max_tokens=2000,
            system=[
                {
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[{"role": "user", "content": user_message}],
        )
        raw = response.content[0].text.strip()

        # Strip markdown code fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        raw = raw.strip()

        assessments = json.loads(raw)

        for item in assessments:
            idx = item.get("article_index", 0) - 1
            if 0 <= idx < len(articles):
                articles[idx]["relevant_clients"] = item.get("relevant_clients", [])

        # Any article not touched by AI gets an empty list
        for article in articles:
            if "relevant_clients" not in article:
                article["relevant_clients"] = []

    except json.JSONDecodeError as e:
        logger.error("AI returned invalid JSON: %s", e)
        for article in articles:
            article.setdefault("relevant_clients", [])
    except anthropic.APIError as e:
        logger.error("Anthropic API error during relevance check: %s", e)
        for article in articles:
            article.setdefault("relevant_clients", [])

    return articles
