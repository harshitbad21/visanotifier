import datetime
import statistics
import time
from curl_cffi import requests  # Bypasses Cloudflare 403 blocks
import pytz

# ==========================================
# 1. CONFIGURATION
# ==========================================
BOT_TOKEN = "8741421458:AAFE2isPm7UVstSXniVDRFQ2DB042D6Hn3o"
CHAT_ID = "1654911111"

API_URL = "https://checkvisaslots.com/api/appointments/slot-availability/?visaType=F-1%20(Regular)&country=in"

HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://checkvisaslots.com/visa-slots-info/in/f-1-regular/",
}

IST = pytz.timezone("Asia/Kolkata")
NOTIFIED_SLOTS = set()
LAST_PREDICTION_TIME = None


# ==========================================
# 2. HELPER FUNCTIONS
# ==========================================
def send_telegram_alert(message):
    """Sends a formatted alert to Telegram."""
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {"chat_id": CHAT_ID, "text": message, "parse_mode": "Markdown"}
    try:
        requests.post(url, json=payload, timeout=5)
    except Exception as e:
        print(f"Error sending Telegram message: {e}")


def parse_timestamp(ts_str):
    """Converts API timestamp string into a Python datetime object."""
    try:
        return datetime.datetime.fromisoformat(
            ts_str.replace("Z", "+00:00")
        ).astimezone(IST)
    except Exception:
        return None


def calculate_dynamic_predictions(data):
    """Analyzes live timestamp gaps to dynamically predict the next slot drop."""
    global LAST_PREDICTION_TIME
    now_ist = datetime.datetime.now(IST)

    items = (
        data
        if isinstance(data, list)
        else data.get("slot_availability", data.get("data", []))
    )
    if not isinstance(items, list) or len(items) < 2:
        return

    timestamps = []
    for entry in items:
        ts_raw = entry.get("created_at") or entry.get("updated_at")
        if ts_raw:
            parsed = parse_timestamp(ts_raw)
            if parsed:
                timestamps.append(parsed)

    timestamps.sort(reverse=True)

    if len(timestamps) >= 3:
        latest_sight = timestamps[0]

        time_gaps = []
        for i in range(len(timestamps) - 1):
            gap = (timestamps[i] - timestamps[i + 1]).total_seconds() / 60.0
            if 1 <= gap <= 120:
                time_gaps.append(gap)

        if time_gaps:
            avg_interval = statistics.mean(time_gaps)
            predicted_next_drop = latest_sight + datetime.timedelta(
                minutes=avg_interval
            )

            mins_until_predicted = (
                predicted_next_drop - now_ist
            ).total_seconds() / 60.0

            if 3.0 <= mins_until_predicted <= 15.0:
                pred_key = predicted_next_drop.strftime("%Y-%m-%d_%H:%M")

                if LAST_PREDICTION_TIME != pred_key:
                    LAST_PREDICTION_TIME = pred_key

                    alert_msg = (
                        f"📊 *DYNAMIC LIVE-DATA PREDICTION* 📊\n\n"
                        f"⚡ *Live Activity:* {len(time_gaps)} recent updates analyzed.\n"
                        f"📈 *Release Pace:* 1 drop every ~{int(avg_interval)} mins.\n"
                        f"⏳ *Next Expected Drop:* **~{int(mins_until_predicted)} Mins** "
                        f"({predicted_next_drop.strftime('%I:%M %p IST')})\n\n"
                        f"💡 *Action:* Log into usvisascheduling.com & keep 2FA ready!"
                    )
                    print(
                        f"[{now_ist.strftime('%H:%M:%S')}] Dynamic Prediction Alert Sent! Next drop ~{int(mins_until_predicted)}m"
                    )
                    send_telegram_alert(alert_msg)


def check_live_slots():
    """Polls live API using browser impersonation to prevent 403 errors."""
    global NOTIFIED_SLOTS
    now_ist = datetime.datetime.now(IST)

    try:
        # impersonate="chrome" mimics real browser TLS fingerprints
        response = requests.get(
            API_URL, headers=HEADERS, impersonate="chrome", timeout=10
        )
        if response.status_code == 200:
            data = response.json()
            print(
                f"[{now_ist.strftime('%H:%M:%S IST')}] Live API fetched successfully (200 OK)."
            )

            calculate_dynamic_predictions(data)

            items = (
                data
                if isinstance(data, list)
                else data.get("slot_availability", data.get("data", []))
            )

            if isinstance(items, list):
                for entry in items:
                    location = entry.get(
                        "location", entry.get("city", "Unknown VAC")
                    )
                    slots_count = entry.get("slots", entry.get("count", 0))
                    last_updated = entry.get(
                        "created_at", entry.get("last_seen", "Recently")
                    )

                    slot_id = f"{location}_{last_updated}"

                    if slots_count > 0 and slot_id not in NOTIFIED_SLOTS:
                        NOTIFIED_SLOTS.add(slot_id)

                        alert_msg = (
                            f"🚨 *LIVE F-1 SLOT DETECTED!* 🚨\n\n"
                            f"📍 *Location:* {location}\n"
                            f"🎓 *Visa Type:* F-1 Student\n"
                            f"🔢 *Slots Available:* {slots_count}\n"
                            f"🕒 *Spotted:* {last_updated}\n\n"
                            f"⚡ *LOG INTO USVISASCHEDULING NOW!*"
                        )
                        print(
                            f"[{now_ist.strftime('%H:%M:%S')}] LIVE SLOT MATCHED: {location}"
                        )
                        send_telegram_alert(alert_msg)
        else:
            print(
                f"[{now_ist.strftime('%H:%M:%S IST')}] API Status Code: {response.status_code}"
            )
    except Exception as e:
        print(f"Fetch Exception: {e}")


# ==========================================
# 3. MAIN EXECUTION LOOP
# ==========================================
if __name__ == "__main__":
    print("🚀 Live-Data Driven Visa Bot active!")
    send_telegram_alert(
        "✅ *Dynamic Live-Data Visa Prediction Engine ACTIVE!*"
    )

    while True:
        check_live_slots()
        time.sleep(60)