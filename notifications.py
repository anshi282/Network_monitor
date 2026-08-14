"""
notifications.py
Handles all external alert channels: Telegram, Discord/Slack webhooks, and Email.
Configuration is read from config/notifications.json.
"""

import json
import smtplib
import threading
from email.mime.text import MIMEText
from pathlib import Path

try:
    import requests as _requests
    _HAS_REQUESTS = True
except ImportError:
    _HAS_REQUESTS = False

NOTIF_CONFIG_FILE = Path("config/notifications.json")

_DEFAULT_CONFIG = {
    "telegram": {
        "enabled": False,
        "bot_token": "",
        "chat_id": ""
    },
    "discord": {
        "enabled": False,
        "webhook_url": ""
    },
    "slack": {
        "enabled": False,
        "webhook_url": ""
    },
    "email": {
        "enabled": False,
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 587,
        "username": "",
        "password": "",
        "to": ""
    }
}


def load_config() -> dict:
    """Load notification config. Creates a default file if missing."""
    if not NOTIF_CONFIG_FILE.exists():
        NOTIF_CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(NOTIF_CONFIG_FILE, "w") as f:
            json.dump(_DEFAULT_CONFIG, f, indent=4)
        return _DEFAULT_CONFIG
    with open(NOTIF_CONFIG_FILE, "r") as f:
        return json.load(f)


def _send_telegram(bot_token: str, chat_id: str, message: str) -> None:
    """Send a Telegram message via Bot API."""
    if not _HAS_REQUESTS:
        return
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    try:
        _requests.post(url, json={"chat_id": chat_id, "text": f"🚨 NETWATCH ALERT\n\n{message}"}, timeout=10)
    except Exception:
        pass


def _send_webhook(webhook_url: str, message: str, service: str = "discord") -> None:
    """Send a message to a Discord or Slack webhook."""
    if not _HAS_REQUESTS:
        return
    try:
        if service == "discord":
            payload = {"content": f"🚨 **NETWATCH ALERT**\n{message}"}
        else:  # Slack
            payload = {"text": f"🚨 *NETWATCH ALERT*\n{message}"}
        _requests.post(webhook_url, json=payload, timeout=10)
    except Exception:
        pass


def _send_email(cfg: dict, message: str) -> None:
    """Send an email alert via SMTP."""
    try:
        msg = MIMEText(f"NETWATCH ALERT\n\n{message}")
        msg["Subject"] = "🚨 Netwatch Alert"
        msg["From"] = cfg["username"]
        msg["To"] = cfg["to"]
        with smtplib.SMTP(cfg["smtp_host"], cfg["smtp_port"]) as server:
            server.starttls()
            server.login(cfg["username"], cfg["password"])
            server.sendmail(cfg["username"], cfg["to"], msg.as_string())
    except Exception:
        pass


def send_alert(message: str) -> None:
    """
    Dispatch an alert to all enabled notification channels.
    Runs in a background thread so it never blocks the TUI.
    """
    def _dispatch():
        cfg = load_config()

        tg = cfg.get("telegram", {})
        if tg.get("enabled") and tg.get("bot_token") and tg.get("chat_id"):
            _send_telegram(tg["bot_token"], tg["chat_id"], message)

        discord = cfg.get("discord", {})
        if discord.get("enabled") and discord.get("webhook_url"):
            _send_webhook(discord["webhook_url"], message, service="discord")

        slack = cfg.get("slack", {})
        if slack.get("enabled") and slack.get("webhook_url"):
            _send_webhook(slack["webhook_url"], message, service="slack")

        email = cfg.get("email", {})
        if email.get("enabled") and email.get("username") and email.get("to"):
            _send_email(email, message)

    threading.Thread(target=_dispatch, daemon=True).start()
