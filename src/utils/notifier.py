import requests
from loguru import logger


class DiscordNotifier:
    def __init__(self, webhook_url: str):
        self._webhook_url = webhook_url
        self._enabled = bool(webhook_url)

    def notify(self, message: str):
        if not self._enabled:
            return

        try:
            payload = {"content": message}
            response = requests.post(self._webhook_url, json=payload, timeout=5)
            if response.status_code != 204:
                logger.warning(f"Discord notification failed: {response.status_code}")
        except Exception as e:
            logger.warning(f"Discord notification error: {e}")

    def notify_high_value_drop(self, item_name: str, quality: str, route: str):
        msg = f"**[D2R Bot] High Value Drop!**\n{quality.upper()}: **{item_name}**\nRoute: {route}"
        self.notify(msg)
