#!/usr/bin/env python3
"""Backtest the NSE opening-range rule on Yahoo's last 60 days of 5-minute bars.

    python backtest_nse.py
    python backtest_nse.py --symbols CIPLA,TCS --cost-pct 0.15

Rule: first 5m close above the 9:15-9:30 high (by 15:00), stop at the range
midpoint, target 2R, else exit at 15:10. If one bar touches both, it counts as
the stop. Today is left out. --cost-pct is an assumed round-trip charges + slippage.
"""
import argparse
import datetime
import math
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "trader-entry"))
import entry_nse  # noqa: E402,F401  (switches entry.py to NSE)
import entry  # noqa: E402

DEFAULT = ("RELIANCE,HDFCBANK,ICICIBANK,INFY,TCS,SBIN,BHARTIARTL,ITC,LT,AXISBANK,KOTAKBANK,"
           "HINDUNILVR,BAJFINANCE,MARUTI,SUNPHARMA,TITAN,NTPC,POWERGRID,ONGC,TATASTEEL,"
           "JSWSTEEL,HCLTECH,WIPRO,M&M,ASIANPAINT,ULTRACEMCO,COALINDIA,CIPLA,DRREDDY,NESTLEIND")


def simulate(bars, cost_pct):
    """One day's bars [(time, o, h, l, c)] -> (result, net R, net %) or None."""
    rng = [b for b in bars if b[0] < datetime.time(9, 30)]
    if len(rng) != 3:
        return None
    high = max(b[2] for b in rng)
    stop = (high + min(b[3] for b in rng)) / 2
    for i in range(3, len(bars)):
        if bars[i][0] > datetime.time(14, 55):
            return None
        if bars[i][4] > high:
            break
    else:
        return None
    buy = bars[i][4]
    risk = buy - stop
    if risk < buy * 0.0005:
        return None
    target = buy + 2 * risk
    out, result = buy, "time"
    for t, o, h, l, c in bars[i + 1:]:
        if t >= datetime.time(15, 10):
            break
        if l <= stop:
            out, result = min(o, stop), "stop"
            break
        if h >= target:
            out, result = target, "target"
            break
        out = c
    net = out - buy - buy * cost_pct / 100
    return result, net / risk, 100 * net / buy


def report(name, trades):
    if not trades:
        print("%s: no trades" % name)
        return
    n = len(trades)
    count = {k: sum(1 for t in trades if t[1] == k) for k in ("target", "stop", "time")}
    print("%s: %d trades | target %d, stop %d, time exit %d" % (name, n, count["target"], count["stop"], count["time"]))
    print("  winners %.1f%% | avg %+.3f R | avg %+.3f%% | total %+.1f R" % (
        100.0 * sum(1 for t in trades if t[2] > 0) / n, sum(t[2] for t in trades) / n,
        sum(t[3] for t in trades) / n, sum(t[2] for t in trades)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", default=DEFAULT)
    ap.add_argument("--cost-pct", type=float, default=0.10)
    a = ap.parse_args()
    today = entry.to_eastern(entry.utc_now()).date()
    trades = []
    for sym in a.symbols.upper().split(","):
        try:
            chart = entry.parse_chart(entry.yahoo_get(entry.chart_path(sym, "60d", "5m")), sym)
        except entry.EntryError as e:
            print("skip %s: %s" % (sym, e))
            continue
        days = {}
        for b in chart["bars"]:
            if b["t"] % 300:
                continue
            when = entry.to_eastern(entry.utc_of(b["t"]))
            if when.date() < today and datetime.time(9, 15) <= when.time() < datetime.time(15, 30):
                days.setdefault(when.date(), []).append((when.time(), b["o"], b["h"], b["l"], b["c"]))
        for day, bars in days.items():
            r = simulate(sorted(bars), a.cost_pct)
            if r and not math.isnan(r[1]):
                trades.append((day,) + r)
        time.sleep(0.5)
    if not trades:
        print("No trades.")
        return 1
    dates = sorted({t[0] for t in trades})
    mid = dates[len(dates) // 2]
    print("%s to %s, cost %.2f%% a trade" % (dates[0], dates[-1], a.cost_pct))
    report("All", trades)
    report("First half", [t for t in trades if t[0] < mid])
    report("Second half", [t for t in trades if t[0] >= mid])
    return 0


if __name__ == "__main__":
    sys.exit(main())
