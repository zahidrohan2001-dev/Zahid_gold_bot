import os
import time
import threading
import requests
from http.server import HTTPServer, BaseHTTPRequestHandler

BOT_TOKEN = os.getenv("BOT_TOKEN")
CHAT_ID = None

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN environment variable is missing")

API = f"https://api.telegram.org/bot{BOT_TOKEN}"

def send_message(chat_id, message):
    requests.post(
        API + "/sendMessage",
        json={"chat_id": chat_id, "text": message},
        timeout=20
    )
def get_price():
    url = "https://query1.finance.yahoo.com/v8/finance/chart/GC=F"
    params = {"range": "3mo", "interval": "1d"}
    headers = {"User-Agent": "Mozilla/5.0"}

    response = requests.get(url, params=params, headers=headers, timeout=20)
    response.raise_for_status()

    data = response.json()
    result = data.get("chart", {}).get("result")

    if not result:
        raise ValueError("د سرو زرو معلومات ترلاسه نه شول")

    quote = result[0]["indicators"]["quote"][0]
    prices = [x for x in quote.get("close", []) if x is not None]

    if not prices:
        raise ValueError("د بیې معلومات نشته")

    return prices


def ema(values, period):
    k = 2 / (period + 1)
    result = values[0]
    for value in values[1:]:
        result = value * k + result * (1 - k)
    return result

def get_signal():
    prices = get_price()

    if len(prices) < 30:
        return "د معلوماتو شمېر کافي نه دی."

    fast = ema(prices[-30:], 9)
    slow = ema(prices[-30:], 21)
    price = prices[-1]

    if fast > slow:
        signal = "BUY 🟢"
    elif fast < slow:
        signal = "SELL 🔴"
    else:
        signal = "WAIT 🟡"

    return (
        f"Gold XAUUSD\n"
        f"Price: {price:.2f}\n"
        f"Signal: {signal}\n"
        f"EMA 9: {fast:.2f}\n"
        f"EMA 21: {slow:.2f}\n\n"
        "دا تخنیکي اټکل دی، د ګټې ضمانت نه لري."
    )

def telegram_loop():
    global CHAT_ID
    offset = 0

    while True:
        try:
            updates = requests.get(
                API + "/getUpdates",
                params={"offset": offset, "timeout": 25},
                timeout=35
            ).json()

            for update in updates.get("result", []):
                offset = update["update_id"] + 1

                msg = update.get("message", {})
                chat_id = msg.get("chat", {}).get("id")
                command = msg.get("text", "")

                if not chat_id:
                    continue

                CHAT_ID = chat_id

                if command == "/start":
                    send_message(
                        chat_id,
                        "سلام! د Zahid Gold Bot ته ښه راغلاست.\n"
                        "/price د سرو زرو بیه\n"
                        "/signal د ټریډ سیګنال"
                    )

                elif command in ["/price", "/signal"]:
                    try:
                        send_message(chat_id, get_signal())
                    except Exception as e:
                        send_message(chat_id, f"د بیې ستونزه: {e}")

        except Exception as e:
            print("Telegram error:", e)
            time.sleep(5)

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Gold Bot is running")

def start_server():
    port = int(os.environ.get("PORT", 10000))
    HTTPServer(("0.0.0.0", port), Handler).serve_forever()

threading.Thread(target=start_server, daemon=True).start()
telegram_loop()
