import os
import time
import threading
import requests
from http.server import HTTPServer, BaseHTTPRequestHandler

BOT_TOKEN = os.getenv("BOT_TOKEN")
API = f"https://api.telegram.org/bot{BOT_TOKEN}"

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN is missing")


def send_message(chat_id, message):
    requests.post(
        API + "/sendMessage",
        json={"chat_id": chat_id, "text": message},
        timeout=20
    ).raise_for_status()


def get_price(interval):
    ranges = {"1m": "7d", "5m": "10d"}

    url = "https://query1.finance.yahoo.com/v8/finance/chart/GC=F"

    response = requests.get(
        url,
        params={
            "range": ranges[interval],
            "interval": interval
        },
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=20
    )
    response.raise_for_status()

    result = response.json()["chart"]["result"][0]
    prices = [
        float(x) for x in result["indicators"]["quote"][0]["close"]
        if x is not None
    ]

    if len(prices) < 50:
        raise ValueError("د بازار معلومات کافي نه دي")

    return prices


def ema(values, period):
    k = 2 / (period + 1)
    result = values[0]

    for value in values[1:]:
        result = value * k + result * (1 - k)

    return result


def analyze(interval):
    prices = get_price(interval)
    fast = ema(prices[-50:], 9)
    slow = ema(prices[-50:], 21)

    if fast > slow:
        return "BUY", prices[-1]

    if fast < slow:
        return "SELL", prices[-1]

    return "WAIT", prices[-1]


def get_signal():
    signal5, price5 = analyze("5m")
    signal1, price1 = analyze("1m")

    if signal1 == signal5 and signal1 != "WAIT":
        signal = signal1
        if signal == "BUY":
            sl = price1 * 0.998
            tp = price1 * 1.004
        else:
            sl = price1 * 1.002
            tp = price1 * 0.996
    else:
        signal = "WAIT"
        sl = price1
        tp = price1

    return (
        "🥇 ZAHID GOLD BOT\n\n"
        f"1 Minute: {signal1}\n"
        f"5 Minutes: {signal5}\n\n"
        f"Final Signal: {signal}\n"
        f"Entry: {price1:.2f}\n"
        f"Stop Loss: {sl:.2f}\n"
        f"Take Profit: {tp:.2f}\n\n"
        "⚠️ تخنیکي اټکل دی، د ګټې ضمانت نه لري."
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

            for update in response.json().get("result", []):
                offset = update["update_id"] + 1
                msg = update.get("message", {})
                chat_id = msg.get("chat", {}).get("id")
                command = msg.get("text", "").strip()

                if not chat_id:
                    continue

                if command == "/start":
                    send_message(
                        chat_id,
                        "سلام! Zahid Gold Bot ته ښه راغلاست.\n\n"
                        "/signal1 د ګډ تحلیل سیګنال\n"
                        "/signal5 د ګډ تحلیل سیګنال"
                    )

                elif command in ["/signal1", "/signal5"]:
                    try:
                        send_message(chat_id, get_signal())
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
