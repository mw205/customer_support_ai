from typing import Any

import requests

from config import get_settings


def send_escalation_webhook(payload: dict[str, Any]) -> None:
    settings = get_settings()
    response = requests.post(settings.n8n_webhook_url, json=payload, timeout=10)
    response.raise_for_status()
