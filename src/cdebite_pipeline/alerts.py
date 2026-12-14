"""Failure notifications. Slack incoming webhook if configured, otherwise a log line."""

from __future__ import annotations

import json
import os
import urllib.request

from cdebite_pipeline.log import get_logger

log = get_logger(__name__)


def send_alert(title: str, details: str) -> bool:
    """Post to Slack. Returns True if sent; never raises, so an alert can't mask the real failure."""
    webhook = os.environ.get("SLACK_WEBHOOK_URL")
    if not webhook:
        log.warning("ALERT (no SLACK_WEBHOOK_URL configured): %s | %s", title, details)
        return False
    if not webhook.startswith("https://"):
        log.error("SLACK_WEBHOOK_URL must be an https:// URL; alert not sent")
        return False
    body = json.dumps({"text": f":rotating_light: *{title}*\n{details}"}).encode("utf-8")
    req = urllib.request.Request(  # noqa: S310 - https enforced above
        webhook, data=body, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310 - https enforced above
            return 200 <= resp.status < 300
    except Exception as exc:  # pragma: no cover - network failure path
        log.error("Could not send Slack alert: %s", exc)
        return False
