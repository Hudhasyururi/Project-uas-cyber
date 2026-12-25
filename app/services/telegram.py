"""Telegram Bot API notifications for Mini-SOC."""
import requests


def send_telegram_message(token, chat_id, message, timeout=8):
    """Send a Telegram message. Returns a safe result without raising network errors."""
    if not token or not chat_id:
        return {"ok": False, "configured": False, "error": "TELEGRAM_BOT_TOKEN atau TELEGRAM_CHAT_ID belum diisi"}

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        response = requests.post(
            url,
            json={"chat_id": chat_id, "text": message, "disable_web_page_preview": True},
            timeout=timeout,
        )
        try:
            payload = response.json()
        except ValueError:
            payload = {}
        if response.ok and payload.get("ok") is True:
            return {"ok": True, "configured": True}
        description = str(payload.get("description") or f"Telegram API HTTP {response.status_code}")
        description = description.replace(token, "***")
        return {"ok": False, "configured": True, "error": description}
    except requests.RequestException as exc:
        # str(exc) contains the full request URL, which includes the bot token. Never return it.
        return {"ok": False, "configured": True,
                "error": "Gagal menghubungi server Telegram. Periksa koneksi internet server."}
