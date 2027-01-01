import os
import time
import threading
import requests
from http.server import HTTPServer, BaseHTTPRequestHandler

BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN is missing")

API = f"https://api.telegram.org/bot{BOT_TOKEN}"


def send_message(chat_id, message):
    requests.post(
        API + "/sendMessage",
        json={"chat_id": chat_id, "text": message},
        timeout=20
    ).raise_for_status()


def get_price(interval):
    ranges = {
        "1m": "7d",
        "5m": "10d"
    }

    url = "https://query1.finance.yahoo.com/v8/finance/chart/GC=F"

    response = requests.get(
        url,
        params={"range": ranges[interval], "interval": interval},
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=20
    )

    response.raise_for_status()

    data = response.json()
    result = data.get("chart", {}).get("result")

    if not result:
        raise ValueError("د بازار معلومات نشته")

    quote = result[0]["indicators"]["quote"][0]

    prices = [
        float(x) for x in (quote.get("close") or [])
        if x is not None
    ]

    if len(prices) < 30:
        raise ValueError("د معلوماتو شمېر کافي نه دی")

    return prices


def ema(values, period):
    k = 2 / (period + 1)
    result = values[0]

    for value in values[1:]:
        result = value * k + result * (1 - k)

    return result


def get_signal(interval):
    prices = get_price(interval)

    fast = ema(prices[-50:], 9)
    slow = ema(prices[-50:], 21)
    price = prices[-1]

    if fast > slow:
        signal = "BUY 🟢"
        stop_loss = price * 0.998
        take_profit = price * 1.004

    elif fast < slow:
        signal = "SELL 🔴"
        stop_loss = price * 1.002
        take_profit = price * 0.996

    else:
        signal = "WAIT 🟡"
        stop_loss = price
        take_profit = price

    return (
        f"🥇 GOLD XAUUSD\n\n"
        f"Timeframe: {interval}\n"
        f"Signal: {signal}\n"
        f"Entry: {price:.2f}\n"
        f"Stop Loss: {stop_loss:.2f}\n"
        f"Take Profit: {take_profit:.2f}\n"
        f"EMA 9: {fast:.2f}\n"
        f"EMA 21: {slow:.2f}\n\n"
        "دا تخنیکي اټکل دی، د ګټې ضمانت نه لري."
    )


def telegram_loop():
    offset = 0

    while True:
        try:
            response = requests.get(
                API + "/getUpdates",
                params={"offset": offset, "timeout": 25},
                timeout=35
            )

            response.raise_for_status()

            updates = response.json()

            for update in updates.get("result", []):
                offset = update["update_id"] + 1

                msg = update.get("message", {})
                chat_id = msg.get("chat", {}).get("id")
                command = msg.get("text", "").strip()

                if not chat_id:
                    continue

                if command == "/start":
                    send_message(
                        chat_id,
                        "سلام! د Zahid Gold Bot ته ښه راغلاست.\n\n"
                        "/signal1 د یوې دقیقې سیګنال\n"
                        "/signal5 د پنځو دقیقو سیګنال"
                    )

                elif command == "/signal1":
                    try:
                        send_message(chat_id, get_signal("1m"))
                    except Exception as e:
                        send_message(chat_id, f"ستونزه: {e}")

                elif command == "/signal5":
                    try:
                        send_message(chat_id, get_signal("5m"))
                    except Exception as e:
                        send_message(chat_id, f"ستونزه: {e}")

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
