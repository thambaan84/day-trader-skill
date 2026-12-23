#!/usr/bin/env python3
"""NSE version of exit.py. Same commands: plan, show.

    python trader-entry/entry_nse.py check CIPLA --write
    python trader-exit/exit_nse.py plan --write

Flat by 15:10 IST unless trader/config.json says otherwise. atr: stops are not converted.
Prices are not rounded to the NSE tick size. It never places an order.
"""
import datetime
import re
import sys

# the file is named exit.py, so import it by module name (not the exit() builtin)
import importlib

ex = importlib.import_module("exit")

IST = datetime.timedelta(hours=5, minutes=30)

ex.eastern_offset = lambda utc: 5.5
ex.eastern_to_utc = lambda local: local - IST
ex.OPEN = datetime.time(9, 15)
ex.CLOSE = datetime.time(15, 30)
ex.NYSE_EARLY_CLOSE = {}
ex.NYSE_HOLIDAYS = dict.fromkeys([
    "2026-12-25",
    "2027-01-26", "2027-03-10", "2027-03-22", "2027-03-26", "2027-04-14",
    "2027-04-15", "2027-04-19", "2027-05-17", "2027-06-16", "2027-10-29",
], "market holiday")
ex.DEFAULTS["flat_by"] = "15:10"


def no_atr(*args, **kwargs):
    raise ex.PlanError("atr stops are not converted for NSE yet: use or-mid, or-low, price:X or pct:X")


ex.load_chart = no_atr


class Relabel:
    """Fix the US wording in what exit.py prints."""

    def __init__(self, out):
        self.out = out

    def write(self, s):
        s = re.sub(r"\bET\b", "IST", s)
        s = s.replace("New York", "India").replace("$", "Rs ")
        if s.startswith("Next: /trader-timemachine"):
            s = "Nothing was placed. Round prices to the stock's tick size in your broker app."
        return self.out.write(s)

    def flush(self):
        self.out.flush()


def main():
    if "--json" not in sys.argv:
        sys.stdout, sys.stderr = Relabel(sys.stdout), Relabel(sys.stderr)
    return ex.main()


if __name__ == "__main__":
    sys.exit(main())
