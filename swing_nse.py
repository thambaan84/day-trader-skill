#!/usr/bin/env python3
"""Daily swing backtest on 10 years of Yahoo data.

    python swing_nse.py

Buy: close above the previous 20 days' high, with Nifty above its 50-day average.
Sell: close below the previous 10 days' low. Orders fill at the next day's open.
Capital is split equally across the stocks; an unused share sits in cash at 0%.
0.25% round-trip cost. Prices exclude dividends, for the strategy and benchmarks alike.
"""
import datetime
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "trader-entry"))
import entry_nse  # noqa: E402,F401  (switches entry.py to NSE)
import entry  # noqa: E402
from backtest_nse import DEFAULT  # noqa: E402

SIDE_COST = 0.00125


def daily(path, name):
    """{date: (open, high, low, close)}, today left out."""
    today = entry.to_eastern(entry.utc_now()).date()
    out = {}
    for b in entry.parse_chart(entry.yahoo_get(path), name)["bars"]:
        d = entry.to_eastern(entry.utc_of(b["t"])).date()
        if d < today:
            out[d] = (b["o"], b["h"], b["l"], b["c"])
    return out


def run_stock(data, calendar, market_up):
    """One stock's share of capital, starting at 1.0 -> (values by calendar date, trades)."""
    value, holding, order, entry_value = 1.0, False, None, 1.0
    past, values, trades = [], [], []
    for d in calendar:
        bar = data.get(d)
        if bar:
            o, h, l, c = bar
            prev = past[-1][2] if past else o
            if order == "buy":
                entry_value = value
                value *= (1 - SIDE_COST) * c / o
                holding = True
            elif order == "sell":
                value *= (1 - SIDE_COST) * o / prev
                holding = False
                trades.append((d, value / entry_value - 1))
            elif holding:
                value *= c / prev
            order = None
            if len(past) >= 20:
                if holding and c < min(p[1] for p in past[-10:]):
                    order = "sell"
                elif not holding and market_up.get(d) and c > max(p[0] for p in past[-20:]):
                    order = "buy"
            past.append((h, l, c))
        values.append(value)
    return values, trades


def stats(dates, values):
    years = (dates[-1] - dates[0]).days / 365.25
    peak, worst = values[0], 0.0
    for v in values:
        peak = max(peak, v)
        worst = min(worst, v / peak - 1)
    return 100 * ((values[-1] / values[0]) ** (1 / years) - 1), 100 * worst


def hold(data, calendar):
    first, last, out = None, 1.0, []
    for d in calendar:
        if d in data:
            first = first or data[d][3]
            last = data[d][3] / first
        out.append(last)
    return out


def average(series):
    return [sum(x) / len(x) for x in zip(*series)]


def main():
    try:
        nifty = daily("/v8/finance/chart/%5ENSEI?range=10y&interval=1d", "NIFTY")
    except entry.EntryError as e:
        print("Could not get Nifty 50: %s" % e)
        return 1
    calendar = sorted(nifty)
    closes = [nifty[d][3] for d in calendar]
    market_up = {d: i >= 49 and closes[i] > sum(closes[i - 49:i + 1]) / 50 for i, d in enumerate(calendar)}
    strategy, holding, trades = [], [], []
    for sym in DEFAULT.split(","):
        try:
            data = daily(entry.chart_path(sym, "10y", "1d"), sym)
        except entry.EntryError as e:
            print("skip %s: %s" % (sym, e))
            continue
        values, t = run_stock(data, calendar, market_up)
        strategy.append(values)
        holding.append(hold(data, calendar))
        trades += t
        time.sleep(0.5)
    if not strategy or not trades:
        print("Not enough data.")
        return 1
    rows = (("Strategy", average(strategy)), ("Hold same stocks", average(holding)),
            ("Hold Nifty 50", hold(nifty, calendar)))
    cut = int(len(calendar) * 0.7)
    print("%d stocks, %s to %s" % (len(strategy), calendar[0], calendar[-1]))
    for name, a, b in (("ALL", 0, len(calendar)), ("FIRST 70%", 0, cut), ("LAST 30%", cut, len(calendar))):
        print("\n== %s (%s to %s) ==" % (name, calendar[a], calendar[b - 1]))
        for label, v in rows:
            print("%-17s %+6.1f%% a year | worst fall %6.1f%%" % ((label,) + stats(calendar[a:b], v[a:b])))
        part = [r for d, r in trades if calendar[a] <= d <= calendar[b - 1]]
        if part:
            print("closed trades %d | winners %.1f%% | avg %+.2f%%" % (
                len(part), 100.0 * sum(r > 0 for r in part) / len(part), 100 * sum(part) / len(part)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
