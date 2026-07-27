import sys
import datetime
import time
from curl_cffi import requests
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
PREDICTION_NOTIFIED = set()

# Engine 1: Historical Peak Drop Windows (IST)
DROP_WINDOWS = [
    {"hour": 1, "min": 30, "label": "Late-Night US Sync Window"},
    {"hour": 13, "min": 30, "label": "Afternoon Operations Drop"},
    {"hour": 15, "min": 0, "label": "Mid-Afternoon Batch"},
    {"hour": 22, "min": 30, "label": "Late Evening Rollover"},
]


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


def check_predictions_and_surges(data):
    """Engine 1 (Historical Peak Countdown) + Engine 2 (Live Wave Prediction)."""
    now_ist = datetime.datetime.now(IST)

    # -------------------------------------------------------------
    # ENGINE 1: Historical Peak Drop Countdown Alerts
    # -------------------------------------------------------------
    for window in DROP_WINDOWS:
        w_hour = window["hour"]
        w_min = window["min"]

        target_time = now_ist.replace(
            hour=w_hour, minute=w_min, second=0, microsecond=0
        )
        if w_hour < 4 and now_ist.hour > 20:
            target_time += datetime.timedelta(days=1)

        time_diff = (target_time - now_ist).total_seconds() / 60.0

        for mark in [15, 5]:
            alert_key = (
                f"{window['label']}_{target_time.strftime('%Y-%m-%d')}_{mark}m"
            )
            if (
                abs(time_diff - mark) <= 1.0
                and alert_key not in PREDICTION_NOTIFIED
            ):
                PREDICTION_NOTIFIED.add(alert_key)
                send_telegram_alert(
                    f"⏰ *HISTORICAL PEAK DROP ALERT ({mark} Mins Out)* ⏰\n\n"
                    f"🎯 *Expected Window:* {window['label']}\n"
                    f"🕒 *Target Time:* {w_hour:02d}:{w_min:02d} IST\n\n"
                    f"💡 *Action:* Log into usvisascheduling.com & stay on the appointment screen!"
                )

    # -------------------------------------------------------------
    # ENGINE 2: Live Wave / Surge Detection (Unusual Drop Times)
    # -------------------------------------------------------------
    items = (
        data
        if isinstance(data, list)
        else data.get("slot_availability", data.get("data", []))
    )
    if isinstance(items, list) and len(items) >= 2:
        recent_activity_count = 0

        for entry in items:
            ts_raw = entry.get("created_at") or entry.get("updated_at")
            if ts_raw:
                try:
                    ts_dt = datetime.datetime.fromisoformat(
                        ts_raw.replace("Z", "+00:00")
                    ).astimezone(IST)
                    # Count sightings in the last 30 minutes
                    if (now_ist - ts_dt).total_seconds() <= 1800:
                        recent_activity_count += 1
                except Exception:
                    pass

        wave_key = f"ACTIVE_WAVE_{now_ist.strftime('%Y-%m-%d_%H')}"
        if recent_activity_count >= 3 and wave_key not in PREDICTION_NOTIFIED:
            PREDICTION_NOTIFIED.add(wave_key)
            send_telegram_alert(
                f"⚡ *ACTIVE DROP WAVE DETECTED!* ⚡\n\n"
                f"📊 *Activity Surge:* {recent_activity_count} slot updates spotted in the last 30 mins!\n"
                f"🔥 *A live release wave is happening right now.* Log in immediately!"
            )


def check_live_slots():
    """Live Spot Alert Scanner."""
    global NOTIFIED_SLOTS
    now_ist = datetime.datetime.now(IST)

    try:
        response = requests.get(
            API_URL, headers=HEADERS, impersonate="chrome", timeout=10
        )
        if response.status_code == 200:
            data = response.json()
            print(
                f"[{now_ist.strftime('%H:%M:%S IST')}] Polled API (200 OK). Scanning..."
            )

            # Run prediction engines
            check_predictions_and_surges(data)

            # Run live on-the-spot scanner
            items = (
                data
                if isinstance(data, list)
                else data.get("slot_availability", data.get("data", []))
            )

            if isinstance(items, list):
                for entry in items:
                    location = entry.get(
                        "location", entry.get("city", "Unknown Location")
                    )
                    slots_count = entry.get("slots", entry.get("count", 0))
                    last_updated = entry.get(
                        "created_at", entry.get("last_seen", "Recently")
                    )

                    slot_id = f"{location}_{last_updated}"

                    # Live on-the-spot trigger for open slots
                    if slots_count > 0 and slot_id not in NOTIFIED_SLOTS:
                        NOTIFIED_SLOTS.add(slot_id)

                        alert_msg = (
                            f"🚨 *LIVE SLOT DETECTED ON THE SPOT!* 🚨\n\n"
                            f"📍 *Location:* {location}\n"
                            f"🎓 *Visa Type:* F-1 Student\n"
                            f"🔢 *Slots Available:* {slots_count}\n"
                            f"🕒 *Spotted:* {last_updated}\n\n"
                            f"⚡ *LOG INTO USVISASCHEDULING NOW!*"
                        )
                        print(
                            f"[{now_ist.strftime('%H:%M:%S')}] LIVE MATCH: {location}"
                        )
                        send_telegram_alert(alert_msg)
        else:
            print(
                f"[{now_ist.strftime('%H:%M:%S IST')}] API Status Code: {response.status_code}"
            )
    except Exception as e:
        print(f"Fetch Exception: {e}")


# ==========================================
# 3. MAIN EXECUTION
# ==========================================
if __name__ == "__main__":
    print("🚀 Running Dual-Engine Visa Check...")
    try:
        check_live_slots()
    except Exception as e:
        print(f"Error during execution: {e}")
    finally:
        print("Done. Exiting process.")
        sys.exit(0)  # Forces GitHub Actions to close the process immediately