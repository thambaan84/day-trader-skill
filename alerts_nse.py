#!/usr/bin/env python3
"""Send NEW opening-range breakouts to Telegram. Paper trading only.

    export TG_TOKEN=... TG_CHAT_ID=...
    python alerts_nse.py --test     # one test message
    python alerts_nse.py            # runs until 15:05 IST

Sent alerts are saved in trader/alerts_log.csv, so a restart does not repeat them.
"""
import argparse
import datetime
import os
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "trader-entry"))
import entry_nse  # noqa: E402,F401  (switches entry.py to NSE)
import entry  # noqa: E402
from backtest_nse import DEFAULT  # noqa: E402

LOG = "trader/alerts_log.csv"


def send(text):
    data = urllib.parse.urlencode({"chat_id": os.environ["TG_CHAT_ID"], "text": text}).encode()
    url = "https://api.telegram.org/bot%s/sendMessage" % os.environ["TG_TOKEN"]
    try:
        with urllib.request.urlopen(url, data, timeout=20):
            return True
    except OSError as e:
        print("Telegram failed: %s" % e)  # never print the URL: it holds the token
        return False


def already_sent(day):
    if not os.path.exists(LOG):
        return set()
    with open(LOG, encoding="utf-8") as fh:
        return {row.split(",")[1] for row in fh if row.startswith(day + ",")}


def scan(symbols, sent):
    for sym in symbols:
        if sym in sent:
            continue
        try:
            chart = entry.get_chart(sym, "5m")
            res = entry.evaluate(chart, entry.utc_now())
        except entry.EntryError as e:
            print("skip %s: %s" % (sym, e))
            continue
        time.sleep(0.3)
        t = res.get("trigger")
        if not t or res.get("minutes_since", 99) > 10:
            continue
        orr, price = res["opening_range"], t["price"]
        stop = int((orr["high"] + orr["low"]) * 50) / 100.0
        if res["last"]["close"] <= orr["high"] or price <= stop:
            continue
        target = price + 2 * (price - stop)
        day = res["date"]
        if send("PAPER TRADE ONLY (this rule lost in backtest)\n%s breakout %s\nentry %.2f\nstop %.2f\n"
                "target %.2f\nexit by 15:10" % (sym, t["time"], price, stop, target)):
            sent.add(sym)
            os.makedirs("trader", exist_ok=True)
            with open(LOG, "a", encoding="utf-8") as fh:
                fh.write("%s,%s,%s,%.2f,%.2f,%.2f\n" % (day, sym, t["time"], price, stop, target))
            print("sent %s" % sym)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", default=DEFAULT)
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if not os.environ.get("TG_TOKEN") or not os.environ.get("TG_CHAT_ID"):
        print("Set TG_TOKEN and TG_CHAT_ID first.")
        return 1
    if a.test:
        return 0 if send("NSE alert test") else 1
    symbols = a.symbols.upper().split(",")
    while True:
        now = entry.to_eastern(entry.utc_now())
        if not entry.session(now.date()) or now.time() >= datetime.time(15, 5):
            print("Market closed. Stopping.")
            return 0
        if now.time() >= datetime.time(9, 35):
            print("%s scanning..." % now.strftime("%H:%M"))
            scan(symbols, already_sent(now.date().isoformat()))
        # wake about a minute after the next 5-minute bar closes
        now = entry.to_eastern(entry.utc_now())
        time.sleep(300 - (now.minute % 5 * 60 + now.second) + 65)


if __name__ == "__main__":
    sys.exit(main())
