#!/usr/bin/env python3
"""NSE version of scan.py. Same commands: universe, daily, orb.

    python trader-scanner/scan_nse.py universe
    python trader-scanner/scan_nse.py daily
    python trader-scanner/scan_nse.py orb            # after 9:35 AM IST
    python trader-scanner/scan_nse.py daily --symbols RELIANCE,TCS,INFY

If NSE blocks the download, save EQUITY_L.csv in a browser and run:
    python trader-scanner/scan_nse.py universe --offline /folder/with/the/csv
Holidays cover the rest of 2026 and 2027. Times are IST.
"""
import csv
import datetime
import io
import json
import os
import re
import sys
import urllib.parse
import urllib.request

import scan

CSV_URL = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
IST = datetime.timedelta(hours=5, minutes=30)

# clock and calendar
scan.eastern_offset = lambda utc: 5.5
scan.eastern_to_utc = lambda local: local - IST
scan.OPEN = datetime.time(9, 15)
scan.CLOSE = datetime.time(15, 30)
scan.NYSE_EARLY_CLOSE = {}
scan.NYSE_HOLIDAYS = dict.fromkeys([
    "2026-12-25",
    "2027-01-26", "2027-03-10", "2027-03-22", "2027-03-26", "2027-04-14",
    "2027-04-15", "2027-04-19", "2027-05-17", "2027-06-16", "2027-10-29",
], "market holiday")

# Yahoo symbols
scan.to_yahoo = lambda sym: sym.upper() + ".NS"


def _q(sym):
    return urllib.parse.quote(scan.to_yahoo(sym))  # M&M, J&KBANK


scan.spark_path = lambda syms, rng, iv: "/v7/finance/spark?symbols=%s&range=%s&interval=%s" % (
    ",".join(_q(s) for s in syms), rng, iv)
scan.chart_path = lambda sym, rng, iv: "/v8/finance/chart/%s?range=%s&interval=%s" % (_q(sym), rng, iv)
scan.money = lambda x: "Rs {:,.2f}".format(x)
scan.DEFAULT_UNIVERSE = "trader/universe_nse.txt"


def cmd_universe(a):
    if a.offline:
        with open(os.path.join(a.offline, "EQUITY_L.csv"), encoding="utf-8-sig") as fh:
            text = fh.read()
    else:
        req = urllib.request.Request(CSV_URL, headers={"User-Agent": "Mozilla/5.0", "Accept": "*/*"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                text = r.read().decode("utf-8-sig", "replace")
        except OSError as e:
            raise scan.ScanError("could not download the NSE list: %s" % e)
    kept = []
    for row in csv.DictReader(io.StringIO(text)):
        row = {k.strip(): (v or "").strip() for k, v in row.items() if k}
        if row.get("SERIES") == "EQ":
            kept.append((row["SYMBOL"], row.get("NAME OF COMPANY", "")))
    if not kept:
        raise scan.ScanError("no EQ rows: that was not the NSE equity list")
    if not a.no_write:
        os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.writelines("%s|%s\n" % row for row in sorted(kept))
    if a.json:
        print(json.dumps({"count": len(kept), "out": None if a.no_write else a.out}))
    else:
        print("Kept %d NSE EQ-series stocks. %s" % (len(kept), "" if a.no_write else "Wrote " + a.out))
    return 0


scan.cmd_universe = cmd_universe


class Relabel:
    """Fix the US wording in what scan.py prints."""

    def __init__(self, out):
        self.out = out

    def write(self, s):
        s = re.sub(r"\bET\b", "IST", s)
        for old, new in (("NYSE", "NSE"), ("New York", "India"), ("9:30 to", "9:15 to"),
                         ("($", "(Rs "), ("/trader-news TICKER", "check the news")):
            s = s.replace(old, new)
        return self.out.write(s)

    def flush(self):
        self.out.flush()


def main():
    args = sys.argv[1:]
    if args and args[0] in ("daily", "orb"):
        # rupee-sized floors; anything you pass yourself comes later and wins
        floors = ["--min-price", "50"]
        if args[0] == "daily":
            floors += ["--min-volume", "200000"]
        args = [args[0]] + floors + args[1:]
    if not (args and "--json" in args):
        sys.stdout, sys.stderr = Relabel(sys.stdout), Relabel(sys.stderr)
    return scan.main(args)


if __name__ == "__main__":
    sys.exit(main())
