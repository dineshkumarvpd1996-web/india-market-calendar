"""Command line: india-market status MCX | india-market holidays NSE 2026"""

import argparse
import json
import sys

from . import EXCHANGES, holidays, market_status


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="india-market", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser("status", help="Is the exchange open right now?")
    p_status.add_argument("exchange", choices=EXCHANGES, type=str.upper)

    p_hol = sub.add_parser("holidays", help="List trading holidays for a year")
    p_hol.add_argument("exchange", choices=EXCHANGES, type=str.upper)
    p_hol.add_argument("year", type=int)

    args = parser.parse_args(argv)

    if args.command == "status":
        print(json.dumps(market_status(args.exchange), indent=2))
    else:
        for h in holidays(args.exchange, args.year):
            note = ""
            if args.exchange == "MCX" and not h.full_day:
                note = "  (morning closed, evening open)" if h.morning_closed else "  (morning open, evening closed)"
            print(f"{h.date:%Y-%m-%d} {h.date:%a}  {h.name}{note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
