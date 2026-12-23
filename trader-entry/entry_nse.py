#!/usr/bin/env python3
"""NSE version of entry.py. Same commands: check, watch, watchlist.

    python trader-entry/entry_nse.py check RELIANCE
    python trader-entry/entry_nse.py watch RELIANCE
    python trader-entry/entry_nse.py watchlist     # every hit in trader/watchlist.json

Times are IST. No entries before 09:30 or after 15:00 unless trader/config.json says otherwise.
Holidays cover the rest of 2026 and 2027. It never places an order.
"""
import datetime
import re
import sys
import urllib.parse

import entry

IST = datetime.timedelta(hours=5, minutes=30)

entry.eastern_offset = lambda utc: 5.5
entry.eastern_to_utc = lambda local: local - IST
entry.OPEN = datetime.time(9, 15)
entry.CLOSE = datetime.time(15, 30)
entry.NYSE_EARLY_CLOSE = {}
entry.NYSE_HOLIDAYS = dict.fromkeys([
    "2026-12-25",
    "2027-01-26", "2027-03-10", "2027-03-22", "2027-03-26", "2027-04-14",
    "2027-04-15", "2027-04-19", "2027-05-17", "2027-06-16", "2027-10-29",
], "market holiday")
entry.DEFAULTS.update(no_entries_before="09:30", no_entries_after="15:00")


def yahoo_symbol(sym):
    sym = sym.upper()
    return sym if sym.endswith(".NS") else sym + ".NS"


entry.yahoo_symbol = yahoo_symbol
entry.chart_path = lambda sym, rng, iv: "/v8/finance/chart/%s?range=%s&interval=%s" % (
    urllib.parse.quote(yahoo_symbol(sym)), rng, iv)


class Relabel:
    """Fix the US wording in what entry.py prints."""

    def __init__(self, out):
        self.out = out

    def write(self, s):
        s = re.sub(r"\bET\b", "IST", s)
        for old, new in (("NYSE", "NSE"), ("nyse.com", "nseindia.com"), ("New York", "India"),
                         ("opens at 9:30", "opens at 9:15"), (" 09:30 India", " 09:15 India"), ("$", "Rs ")):
            s = s.replace(old, new)
        if s.startswith("Next: set the stop"):
            s = "Next: set your stop and target before you buy (NSE exit tool not converted yet)."
        return self.out.write(s)

    def flush(self):
        self.out.flush()


def main():
    if "--json" not in sys.argv:
        sys.stdout, sys.stderr = Relabel(sys.stdout), Relabel(sys.stderr)
    return entry.main()


if __name__ == "__main__":
    sys.exit(main())
