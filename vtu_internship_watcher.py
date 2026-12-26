
import json
import os
import smtplib
from email.mime.text import MIMEText
from pathlib import Path
from urllib.parse import quote

import requests
from dotenv import load_dotenv

load_dotenv()

BASE_URL = "https://vtuapi.internyet.in/api/v2/internships"
SEEN_FILE = Path("seen_internships.json")

SMTP_EMAIL = os.getenv("SMTP_EMAIL", "")
SMTP_APP_PASSWORD = os.getenv("SMTP_APP_PASSWORD", "")
ALERT_EMAIL_TO = os.getenv("ALERT_EMAIL_TO", "")

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

CALLMEBOT_PHONE = os.getenv("CALLMEBOT_PHONE", "")
CALLMEBOT_APIKEY = os.getenv("CALLMEBOT_APIKEY", "")

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json",
}


def load_seen() -> set[str]:
    if not SEEN_FILE.exists():
        return set()

    return set(json.loads(SEEN_FILE.read_text(encoding="utf-8")))


def save_seen(seen: set[str]) -> None:
    SEEN_FILE.write_text(
        json.dumps(sorted(seen), indent=2),
        encoding="utf-8",
    )


def fetch_internships(internship_type=None) -> list[dict]:
    params = {
        "page": 1,
        "sort_by": "latest",
    }

    if internship_type:
        params["internship_type"] = internship_type

    response = requests.get(
        BASE_URL,
        params=params,
        headers=HEADERS,
        timeout=20,
    )

    response.raise_for_status()

    payload = response.json()

    if not isinstance(payload, dict) or payload.get("success") is not True:
        raise RuntimeError("VTU API returned an unsuccessful response")

    data = payload.get("data")

    if not isinstance(data, list):
        raise RuntimeError("Unexpected VTU API response format")

    return data


def format_alert(item: dict) -> tuple[str, str]:
    item_id = str(item.get("id", ""))
    slug = item.get("slug")

    title = item.get("title", "Untitled Internship")
    internship_type = item.get("type") or "Unknown"
    stipend = item.get("stipend")
    fee = item.get("fee")
    duration = item.get("duration") or "N/A"

    if stipend:
        pay_info = f"Stipend: {stipend}"
    elif fee:
        pay_info = f"Fee: {fee}"
    else:
        pay_info = "Free / Unpaid"

    url = (
        f"https://vtu.internyet.in/internships/{quote(str(slug), safe='')}"
        if slug
        else "https://vtu.internyet.in/internships"
    )

    message = (
        f"🚨 New VTU Internship ({internship_type})\n\n"
        f"Role: {title}\n"
        f"{pay_info}\n"
        f"Duration: {duration}\n\n"
        f"Apply here: {url}"
    )

    return item_id, message


def notify_email(subject: str, message: str) -> None:
    if not (SMTP_EMAIL and SMTP_APP_PASSWORD and ALERT_EMAIL_TO):
        raise RuntimeError("Gmail SMTP credentials are missing")

    msg = MIMEText(message, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = SMTP_EMAIL
    msg["To"] = ALERT_EMAIL_TO

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
        server.login(SMTP_EMAIL, SMTP_APP_PASSWORD)
        server.send_message(msg)


def notify_telegram(message: str) -> None:
    if not (TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID):
        return

    response = requests.post(
        f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
        json={
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message,
        },
        timeout=20,
    )

    response.raise_for_status()


def notify_whatsapp_callmebot(message: str) -> None:
    if not (CALLMEBOT_PHONE and CALLMEBOT_APIKEY):
        return

    url = (
        "https://api.callmebot.com/whatsapp.php"
        f"?phone={quote(CALLMEBOT_PHONE)}"
        f"&text={quote(message)}"
        f"&apikey={quote(CALLMEBOT_APIKEY)}"
    )

    response = requests.get(url, timeout=20)
    response.raise_for_status()


def main() -> None:
    first_run = not SEEN_FILE.exists()
    seen = load_seen()

    print("Checking VTU Internyet for internships...")

    # Fetch both categories. Use a dictionary to avoid duplicate IDs.
    internships = {}

    for category in (None, "Stipend"):
        results = fetch_internships(category)

        for item in results:
            item_id = str(item.get("id", ""))

            if item_id:
                internships[item_id] = item

    print(f"Fetched {len(internships)} unique internships.")

    # First execution initializes the baseline without sending alerts.
    if first_run:
        save_seen(set(internships.keys()))
        print(f"Initial baseline saved: {len(internships)} internships.")
        return

    new_internships = [
        item
        for item_id, item in internships.items()
        if item_id not in seen
    ]

    if not new_internships:
        print("No new internships found.")
        return

    print(f"Found {len(new_internships)} new internships!")

    for item in new_internships:
        item_id, message = format_alert(item)

        internship_type = item.get("type") or "New"
        subject = f"New VTU {internship_type} Internship"

        print(f"\nProcessing internship ID: {item_id}")
        print(message)

        # Email is the primary notification channel.
        # If it fails, do not mark this internship as seen.
        notify_email(subject, message)
        print("Email notification sent successfully.")

        # Optional notification channels.
        for notifier in (
            notify_telegram,
            notify_whatsapp_callmebot,
        ):
            try:
                notifier(message)
            except Exception as exc:
                print(f"Optional notification failed: {exc}")

        # Save each successfully emailed ID immediately.
        seen.add(item_id)
        save_seen(seen)

    print("\nWatcher execution completed successfully.")


if __name__ == "__main__":
    main()
