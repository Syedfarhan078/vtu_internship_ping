
import json
import os
import smtplib
import time

from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from pathlib import Path
from urllib.parse import quote

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from dotenv import load_dotenv


load_dotenv()


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_URL = "https://vtuapi.internyet.in/api/v2/internships"
SEEN_FILE = Path("seen_internships.json")
STATE_FILE = Path("watcher_state.json")

FULL_SCAN_INTERVAL = timedelta(hours=24)

SMTP_EMAIL = os.getenv("SMTP_EMAIL", "")
SMTP_APP_PASSWORD = os.getenv("SMTP_APP_PASSWORD", "")
ALERT_EMAIL_TO = os.getenv("ALERT_EMAIL_TO", "")

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

CALLMEBOT_PHONE = os.getenv("CALLMEBOT_PHONE", "")
CALLMEBOT_APIKEY = os.getenv("CALLMEBOT_APIKEY", "")

HEADERS = {
    "User-Agent": "VTU-Internship-Watcher/1.0",
    "Accept": "application/json",
}


# --------------------------------------------------
# HTTP SESSION WITH RETRIES
# --------------------------------------------------

def create_session():
    retry = Retry(
        total=3,
        connect=3,
        read=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )

    adapter = HTTPAdapter(max_retries=retry)

    session = requests.Session()
    session.headers.update(HEADERS)
    session.mount("https://", adapter)

    return session


SESSION = create_session()


# --------------------------------------------------
# PERSISTENT STORAGE
# --------------------------------------------------

def load_seen() -> set[str]:
    if not SEEN_FILE.exists():
        return set()

    data = json.loads(SEEN_FILE.read_text(encoding="utf-8"))

    if not isinstance(data, list):
        raise RuntimeError("seen_internships.json must contain a JSON list")

    return {str(item) for item in data}


def save_seen(seen: set[str]) -> None:
    temporary_file = SEEN_FILE.with_suffix(".tmp")

    temporary_file.write_text(
        json.dumps(sorted(seen), indent=2),
        encoding="utf-8",
    )

    temporary_file.replace(SEEN_FILE)


def load_state() -> dict:
    if not STATE_FILE.exists():
        return {}

    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))

    if not isinstance(state, dict):
        raise RuntimeError("watcher_state.json must contain a JSON object")

    return state


def save_state(state: dict) -> None:
    temporary_file = STATE_FILE.with_suffix(".tmp")

    temporary_file.write_text(
        json.dumps(state, indent=2),
        encoding="utf-8",
    )

    temporary_file.replace(STATE_FILE)


# --------------------------------------------------
# API FETCHING
# --------------------------------------------------

def fetch_page(page: int) -> tuple[list[dict], dict]:
    response = SESSION.get(
        BASE_URL,
        params={
            "page": page,
            "sort_by": "latest",
        },
        timeout=30,
    )

    response.raise_for_status()

    payload = response.json()

    if not isinstance(payload, dict) or payload.get("success") is not True:
        raise RuntimeError(f"API returned an unsuccessful response on page {page}")

    data = payload.get("data")
    pagination = payload.get("meta", {}).get("pagination")

    if not isinstance(data, list) or not isinstance(pagination, dict):
        raise RuntimeError(f"Unexpected API response on page {page}")

    if pagination.get("current_page") != page:
        raise RuntimeError(f"Unexpected pagination page returned for page {page}")

    if not isinstance(pagination.get("last_page"), int):
        raise RuntimeError("API did not return a valid last_page value")

    if pagination["last_page"] < 1:
        raise RuntimeError("API returned an invalid last_page value")

    if page < pagination["last_page"] and not data:
        raise RuntimeError(f"Unexpected empty page {page}")

    return data, pagination


def fetch_all_pages() -> dict[str, dict]:
    """Fetch every available page."""

    internships = {}

    first_page_data, pagination = fetch_page(1)

    last_page = pagination["last_page"]

    print(f"API reports {pagination.get('total')} internships.")
    print(f"Scanning {last_page} pages...")

    for item in first_page_data:
        item_id = str(item.get("id", ""))

        if item_id:
            internships[item_id] = item

    for page in range(2, last_page + 1):
        data, _ = fetch_page(page)

        for item in data:
            item_id = str(item.get("id", ""))

            if item_id:
                internships[item_id] = item

        print(f"Fetched page {page}/{last_page}")

        time.sleep(0.2)

    return internships


def fetch_incrementally(seen: set[str]) -> dict[str, dict]:
    """
    Scan newest pages until a completely known page is reached.

    A periodic full scan checks older pages for listings
    that may have been inserted or reordered.
    """

    internships = {}

    page = 1

    while True:
        data, pagination = fetch_page(page)

        page_ids = set()

        for item in data:
            item_id = str(item.get("id", ""))

            if not item_id:
                continue

            page_ids.add(item_id)
            internships[item_id] = item

        print(
            f"Page {page}: {len(data)} records, "
            f"{len(page_ids - seen)} unseen"
        )

        if page_ids and page_ids.issubset(seen):
            print("Reached a page containing only previously seen internships.")
            break

        if not pagination.get("has_more", False):
            break

        if page >= pagination["last_page"]:
            break

        page += 1
        time.sleep(0.2)

    return internships


# --------------------------------------------------
# NOTIFICATIONS
# --------------------------------------------------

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
        f"New VTU Internship ({internship_type})\n\n"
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

    with smtplib.SMTP_SSL(
        "smtp.gmail.com",
        465,
        timeout=30
    ) as server:
        server.login(SMTP_EMAIL, SMTP_APP_PASSWORD)
        server.send_message(msg)


def notify_telegram(message: str) -> None:
    if not (TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID):
        return

    response = SESSION.post(
        f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
        json={
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message,
        },
        timeout=30,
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

    response = SESSION.get(url, timeout=30)
    response.raise_for_status()


def send_notifications(item: dict) -> None:
    item_id, message = format_alert(item)

    internship_type = item.get("type") or "New"
    subject = f"New VTU {internship_type} Internship"

    print(f"\nProcessing internship ID: {item_id}")
    print(message)

    # Email is mandatory.
    # An email failure prevents this ID from being marked as seen.
    notify_email(subject, message)

    print("Email notification sent successfully.")

    # Optional channels must not stop the watcher.
    for notifier in (
        notify_telegram,
        notify_whatsapp_callmebot,
    ):
        try:
            notifier(message)
        except Exception as exc:
            print(f"Optional notification failed: {exc}")


# --------------------------------------------------
# WATCHER
# --------------------------------------------------

def main() -> None:
    print("Checking VTU Internyet for internships...")

    seen = load_seen()
    state = load_state()

    now = datetime.now(timezone.utc)

    # ----------------------------------------------
    # FIRST-TIME HISTORICAL BASELINE
    # ----------------------------------------------

    if not state.get("baseline_completed", False):
        print("\nInitial historical baseline required.")

        internships = fetch_all_pages()

        seen.update(internships.keys())
        save_seen(seen)

        state["baseline_completed"] = True
        state["last_full_scan"] = now.isoformat()

        save_state(state)

        print(
            f"\nBaseline completed. "
            f"{len(internships)} historical internships recorded."
        )
        print("No historical notification emails were sent.")

        return

    # ----------------------------------------------
    # DECIDE SCAN TYPE
    # ----------------------------------------------

    last_full_scan_text = state.get("last_full_scan")
    full_scan_required = True

    if last_full_scan_text:
        try:
            last_full_scan = datetime.fromisoformat(
                last_full_scan_text
            )

            full_scan_required = (
                now - last_full_scan >= FULL_SCAN_INTERVAL
            )

        except (ValueError, TypeError):
            print("Invalid full-scan timestamp. Running a full scan.")

    if full_scan_required:
        print("\nRunning scheduled full historical scan.")
        internships = fetch_all_pages()
    else:
        print("\nRunning incremental scan.")
        internships = fetch_incrementally(seen)

    print(f"\nFetched {len(internships)} internships.")

    # ----------------------------------------------
    # IDENTIFY NEW INTERNSHIPS
    # ----------------------------------------------

    new_internships = [
        item
        for item_id, item in internships.items()
        if item_id not in seen
    ]

    print(f"New internships found: {len(new_internships)}")

    # ----------------------------------------------
    # SEND ALERTS
    # ----------------------------------------------

    for item in new_internships:
        item_id, _ = format_alert(item)

        send_notifications(item)

        # Save immediately after successful email delivery.
        seen.add(item_id)
        save_seen(seen)

    # ----------------------------------------------
    # UPDATE FULL-SCAN TIMESTAMP
    # ----------------------------------------------

    if full_scan_required:
        state["last_full_scan"] = now.isoformat()
        save_state(state)

    print("\nWatcher execution completed successfully.")


if __name__ == "__main__":
    main()
