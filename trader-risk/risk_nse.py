#!/usr/bin/env python3
"""NSE sizing + risk check for trader/plan.json. It never places an order.

    python trader-risk/risk_nse.py --capital 50000 --max-loss 500

Blocks signals over 15 minutes old and breakouts that fell back into the range.
No leverage. Charges and slippage are not included. It does not track
daily loss or trades per day.
"""
import argparse
import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "trader-entry"))
import entry_nse  # noqa: E402,F401  (switches entry.py to NSE)
import entry  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Size trader/plan.json and check it.")
    ap.add_argument("--capital", type=float, required=True, help="cash you will use, in rupees")
    ap.add_argument("--max-loss", type=float, required=True, help="most you will lose on this trade")
    ap.add_argument("--plan", default="trader/plan.json")
    a = ap.parse_args()
    if a.capital <= 0 or a.max_loss <= 0:
        ap.error("--capital and --max-loss must be above 0")
    try:
        with open(a.plan, encoding="utf-8") as fh:
            p = json.load(fh)
        stop, target, planned = float(p["stop"]), float(p["target"]), float(p["entry"])
        level = float((p.get("opening_range") or {}).get("high") or planned)
        signal = datetime.datetime.strptime(p["date"] + " " + p["entry_time"], "%Y-%m-%d %I:%M %p")
        chart = entry.get_chart(p["symbol"], "5m")
        price = float(chart["meta"]["regularMarketPrice"])
        traded = entry.utc_of(chart["data_time"])
    except (OSError, ValueError, KeyError, TypeError, entry.EntryError) as e:
        print("BLOCK: could not read the plan or a live price: %s" % e)
        return 1

    now_utc = entry.utc_now()
    now = entry.to_eastern(now_utc)
    age = (now - signal).total_seconds() / 60
    why = []
    if p["date"] != now.date().isoformat():
        why.append("the plan is not from today")
    elif age > 15:
        why.append("the signal is %d minutes old" % age)
    if not entry.session(now.date()):
        why.append("the market is closed today")
    elif not datetime.time(9, 30) <= now.time() <= datetime.time(15, 0):
        why.append("outside the 09:30 to 15:00 IST entry window")
    if (now_utc - traded).total_seconds() > 300:
        why.append("the price is more than 5 minutes old")
    if price <= stop:
        why.append("price is already at or under the stop")
    elif price <= level:
        why.append("price fell back to or under the breakout level")
    elif price >= target:
        why.append("price is already at or over the target")
    elif price - planned > 0.25 * (planned - stop):
        why.append("price ran too far above the planned entry (late entry)")

    buy = max(price, planned)
    risk = buy - stop
    qty = int(min(a.max_loss // risk, a.capital // buy)) if risk > 0 else 0
    if qty < 1:
        why.append("not even 1 share fits your limits")
    elif risk > 0 and (target - buy) / risk < 1.5:
        why.append("reward:risk from here is under 1.5")

    print("%s  now Rs %.2f | plan entry %.2f, stop %.2f, target %.2f" % (
        p["symbol"], price, planned, stop, target))
    if why:
        print("BLOCK: " + "; ".join(why) + ".")
        return 1
    print("PASS: %d shares, about Rs %.2f, loss at the stop about Rs %.2f." % (qty, qty * buy, qty * risk))
    print("A stop can fill worse than its price. Nothing was placed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
