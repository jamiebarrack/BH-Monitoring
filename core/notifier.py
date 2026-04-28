"""
Sends HTML email digests to the Barrack Hill team.
Alerts are grouped by client and sorted by priority (high first).
"""
import logging
import smtplib
from collections import defaultdict
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import config

logger = logging.getLogger(__name__)

PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}
PRIORITY_COLORS = {
    "high": "#c0392b",
    "medium": "#e67e22",
    "low": "#27ae60",
}
PRIORITY_LABELS = {
    "high": "HIGH PRIORITY",
    "medium": "MEDIUM",
    "low": "LOW",
}
SOURCE_TYPE_LABELS = {
    "news": "News",
    "government": "Government Release",
    "parliament": "Parliamentary",
}


def send_digest(relevant_articles: list[dict]) -> bool:
    """
    Build and send one email digest covering all clients.
    Returns True on success, False on failure.
    """
    if not relevant_articles:
        logger.info("No relevant articles to send.")
        return True

    if not config.ALERT_RECIPIENTS:
        logger.error("No recipients configured. Cannot send email.")
        return False

    by_client: dict[str, list] = defaultdict(list)
    for article in relevant_articles:
        for match in article.get("relevant_clients", []):
            by_client[match["client_name"]].append(
                {
                    "title": article.get("title", "Untitled"),
                    "url": article.get("url", "#"),
                    "source_name": article.get("source_name", "Unknown source"),
                    "source_type": article.get("source_type", "news"),
                    "published": article.get("published", ""),
                    "summary": article.get("summary", ""),
                    "priority": match.get("priority", "medium"),
                    "reason": match.get("reason", ""),
                }
            )

    if not by_client:
        return True

    total = sum(len(v) for v in by_client.values())
    now_str = datetime.now().strftime("%B %d, %Y at %I:%M %p")
    subject = (
        f"BH Monitor: {total} alert{'s' if total != 1 else ''} "
        f"across {len(by_client)} client{'s' if len(by_client) != 1 else ''} "
        f"— {datetime.now().strftime('%b %d, %Y')}"
    )

    html = _build_html(by_client, now_str)
    text = _build_plaintext(by_client)

    return _send(subject, html, text)


def _sort_alerts(alerts: list[dict]) -> list[dict]:
    return sorted(alerts, key=lambda a: PRIORITY_ORDER.get(a["priority"], 1))


def _build_html(by_client: dict, generated_at: str) -> str:
    client_sections = ""
    for client_name, alerts in sorted(by_client.items()):
        alerts = _sort_alerts(alerts)
        rows = ""
        for a in alerts:
            priority = a["priority"].lower()
            color = PRIORITY_COLORS.get(priority, "#7f8c8d")
            label = PRIORITY_LABELS.get(priority, priority.upper())
            source_label = SOURCE_TYPE_LABELS.get(a["source_type"], a["source_type"].title())
            pub = f" &nbsp;·&nbsp; {a['published']}" if a.get("published") else ""
            rows += f"""
            <tr>
              <td style="padding:12px 16px; border-bottom:1px solid #f0f0f0; vertical-align:top;">
                <div style="margin-bottom:4px;">
                  <span style="display:inline-block; background:{color}; color:#fff;
                    font-size:10px; font-weight:700; letter-spacing:0.5px; padding:2px 7px;
                    border-radius:3px; text-transform:uppercase;">{label}</span>
                  <span style="color:#888; font-size:11px; margin-left:8px;">{source_label}{pub}</span>
                </div>
                <div style="margin-bottom:4px;">
                  <a href="{a['url']}" style="color:#1a3a5c; font-weight:600; font-size:14px;
                    text-decoration:none;">{a['title']}</a>
                </div>
                <div style="color:#555; font-size:12px; margin-bottom:3px;">
                  <strong>Source:</strong> {a['source_name']}
                </div>
                <div style="color:#444; font-size:12px; font-style:italic;">
                  {a['reason']}
                </div>
              </td>
            </tr>"""

        client_sections += f"""
        <div style="margin-bottom:32px;">
          <div style="background:#1a3a5c; color:#fff; padding:10px 16px; border-radius:6px 6px 0 0;
            font-size:16px; font-weight:700; letter-spacing:0.3px;">
            {client_name}
            <span style="font-weight:400; font-size:12px; opacity:0.8; margin-left:8px;">
              {len(alerts)} alert{'s' if len(alerts) != 1 else ''}
            </span>
          </div>
          <table width="100%" cellpadding="0" cellspacing="0"
            style="background:#fff; border:1px solid #dce3ea; border-top:none; border-radius:0 0 6px 6px;">
            {rows}
          </table>
        </div>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0; padding:0; background:#f4f6f8; font-family: -apple-system, BlinkMacSystemFont,
  'Segoe UI', Helvetica, Arial, sans-serif;">
  <div style="max-width:680px; margin:0 auto; padding:24px 16px;">

    <!-- Header -->
    <div style="text-align:center; margin-bottom:28px;">
      <div style="font-size:22px; font-weight:800; color:#1a3a5c; letter-spacing:-0.5px;">
        BARRACK HILL
      </div>
      <div style="font-size:13px; color:#7f8c8d; letter-spacing:1px; text-transform:uppercase;
        margin-top:2px;">Monitoring Report</div>
      <div style="font-size:12px; color:#aaa; margin-top:6px;">Generated {generated_at}</div>
    </div>

    <!-- Client Sections -->
    {client_sections}

    <!-- Footer -->
    <div style="text-align:center; padding-top:16px; border-top:1px solid #dce3ea;
      color:#aaa; font-size:11px;">
      Barrack Hill Monitoring System &nbsp;·&nbsp; Powered by Claude AI<br>
      To add or modify clients being monitored, edit <code>clients.json</code>.
    </div>

  </div>
</body>
</html>"""


def _build_plaintext(by_client: dict) -> str:
    lines = ["BARRACK HILL MONITORING REPORT", "=" * 50, ""]
    for client_name, alerts in sorted(by_client.items()):
        lines.append(f"CLIENT: {client_name.upper()}")
        lines.append("-" * 40)
        for a in _sort_alerts(alerts):
            priority = a["priority"].upper()
            lines.append(f"[{priority}] {a['title']}")
            lines.append(f"  Source: {a['source_name']}")
            lines.append(f"  Link:   {a['url']}")
            lines.append(f"  Why:    {a['reason']}")
            lines.append("")
        lines.append("")
    return "\n".join(lines)


def _send(subject: str, html: str, text: str) -> bool:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"{config.ALERT_FROM_NAME} <{config.ALERT_FROM_EMAIL}>"
    msg["To"] = ", ".join(config.ALERT_RECIPIENTS)
    msg.attach(MIMEText(text, "plain", "utf-8"))
    msg.attach(MIMEText(html, "html", "utf-8"))

    try:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(config.SMTP_USERNAME, config.SMTP_PASSWORD)
            server.sendmail(
                config.ALERT_FROM_EMAIL,
                config.ALERT_RECIPIENTS,
                msg.as_string(),
            )
        logger.info(
            "Email digest sent to %s", ", ".join(config.ALERT_RECIPIENTS)
        )
        return True
    except smtplib.SMTPAuthenticationError:
        logger.error(
            "Email authentication failed. Check SMTP_USERNAME and SMTP_PASSWORD in your .env file."
        )
    except smtplib.SMTPException as e:
        logger.error("Failed to send email: %s", e)
    except OSError as e:
        logger.error("Network error sending email: %s", e)
    return False
