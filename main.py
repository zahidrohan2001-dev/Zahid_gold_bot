import os
import time
import json
import threading
import urllib.request
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler

BOT_TOKEN = os.environ["BOT_TOKEN"]
ITICK_TOKEN = os.environ["ITICK_TOKEN"]

BASE = "https://api-free.itick.org"
CHAT_ID = None
LAST_UPDATE = 0


def api(url, headers=None, params=None):
    if params:
        url += "?" + urllib.parse.urlencode(params)

    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


def get_signal():
    result = api(
        BASE + "/forex/kline",
        {
            "accept": "application/json",
            "token": ITICK_TOKEN
        },
        {
            "region": "GB",
            "code": "XAUUSD",
            "kType": "2",
            "limit": "100"
        }
    )

    candles = result.get("data", [])
    candles.sort(key=lambda x: x["t"])

    closes = [float(x["c"]) for x in candles[:-1]]

    if len(closes) < 30:
        return "د قیمت معلومات کافي نه دي."

    def ema(values, period):
        k = 2 / (period + 1)
        value = sum(values[:period]) / period
        for price in values[period:]:
            value = price * k + value * (1 - k)
        return value

    changes = [closes[i] - closes[i-1]
               for i in range(1, len(closes))]
    gains = [max(x, 0) for x in changes[-14:]]
    losses = [max(-x, 0) for x in changes[-14:]]

    avg_gain = sum(gains) / 14
    avg_loss = sum(losses) / 14

    if avg_loss == 0:
        rsi = 100
    else:
        rsi = 100 - (100 / (1 + avg_gain / avg_loss))

    fast = ema(closes, 9)
    slow = ema(closes, 21)
    price = closes[-1]

    if fast > slow and 50 < rsi < 70:
        signal = "🟢 BUY"
        sl = price - 3
        tp = price + 4.5
    elif fast < slow and 30 < rsi < 50:
        signal = "🔴 SELL"
        sl = price + 3
        tp = price - 4.5
    else:
        signal = "⏳ WAIT"
        sl = tp = None

    message = (
        "🥇 ZAHID GOLD SIGNAL BOT\n\n"
        f"💰 Price: {price}\n"
        f"📊 Signal: {signal}\n"
        f"📈 RSI: {rsi:.2f}\n"
    )

    if sl is not None:
        message += f"🛑 Stop Loss: {sl:.2f}\n"
        message += f"🎯 Take Profit: {tp:.2f}\n"

    return message


def send_message(chat_id, message):
    api(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        params={"chat_id": chat_id, "text": message}
    )


def telegram_loop():
    global CHAT_ID, LAST_UPDATE

    while True:
        try:
            data = api(
                f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates",
                params={"offset": LAST_UPDATE + 1, "timeout": "10"}
            )

            for update in data.get("result", []):
                LAST_UPDATE = update["update_id"]
                msg = update.get("message", {})
                chat = msg.get("chat", {})
                chat_id = chat.get("id")
                text = msg.get("text", "")

                if text == "/start" and chat_id:
                    CHAT_ID = chat_id
                    send_message(CHAT_ID, get_signal())

                elif text == "/signal" and chat_id:
                    send_message(chat_id, get_signal())

        except Exception as e:
            print("Telegram error:", e)

        time.sleep(2)


def automatic_signals():
    while True:
        try:
            if CHAT_ID:
                send_message(CHAT_ID, get_signal())
        except Exception as e:
            print("Signal error:", e)

        time.sleep(60)


class Handler(BaseHTTPRequestHandler):
