# india-market-calendar

**Is the Indian market open right now?** Trading holidays and market hours for **NSE, BSE and MCX** in one small Python library with no dependencies.

It's built for algo-trading bots, schedulers and dashboards that need to know before placing an order whether the exchange is actually open.

```python
import india_market_calendar as imc

imc.is_open("MCX")                  # True / False, right now (IST)
imc.is_trading_day("NSE", "2026-12-25")   # False - Christmas
imc.next_open("NSE")                # datetime of the next session start
```

## Why

Most Indian trading bots hard-code holiday lists or "9:15 to 3:30" checks, and they break on things like:

- **MCX partial holidays**: on most festivals the morning session is closed but the evening session (5 PM onward) is open. On New Year's Day it's the other way round.
- **MCX evening close changes**: 11:30 PM while US daylight saving is in effect, 11:55 PM otherwise.
- **Special sessions**: Muhurat trading on Diwali, Budget-day sessions on weekends.
- **Timezones**: servers running in UTC.

This library handles all of these.

## Install

```bash
pip install india-market-calendar
```

Requires Python 3.9+. No other dependencies.

## Usage

```python
from datetime import datetime
import india_market_calendar as imc

# Is it open at a specific time? (naive datetimes are treated as IST;
# timezone-aware datetimes, e.g. UTC, are converted automatically)
imc.is_open("MCX", datetime(2026, 11, 24, 18, 0))   # True  - evening session on Guru Nanak Jayanti
imc.is_open("MCX", datetime(2026, 11, 24, 11, 0))   # False - morning session closed

# Sessions on a day
imc.sessions("MCX", "2026-11-24")
# [Session(start=2026-11-24 17:00+05:30, end=2026-11-24 23:55+05:30, name='evening')]

# Next open / close
imc.next_open("NSE", datetime(2026, 12, 24, 16, 0))  # 2026-12-28 09:15 IST (skips Christmas + weekend)
imc.next_close("MCX")

# Holiday list
for h in imc.holidays("MCX", 2026):
    print(h.date, h.name, "full day" if h.full_day else "partial")

# One-call summary for logs / health checks
imc.market_status("MCX")
# {'exchange': 'MCX', 'time': '...', 'is_open': True, 'holiday': None,
#  'next_open': None, 'next_close': '2026-12-04T23:55+05:30'}
```

### In a trading bot

```python
import india_market_calendar as imc

if not imc.is_open("MCX"):
    print("MCX closed, next open:", imc.next_open("MCX"))
    return
place_order(...)
```

### Command line

```bash
india-market status MCX
india-market holidays NSE 2026
```

## Market hours used

| Exchange | Session | Time (IST) |
|---|---|---|
| NSE / BSE (equity, F&O) | Regular | 09:15 – 15:30 |
| MCX (energy, metals) | Morning | 09:00 – 17:00 |
| MCX (energy, metals) | Evening | 17:00 – 23:30 (US DST) / 23:55 (otherwise) |

Pre-open sessions are not counted as "open". MCX agri commodities have shorter evening hours and are not modelled yet.

## Data coverage

| Year | NSE | BSE | MCX |
|---|---|---|---|
| 2026 | ✅ | ✅ | ✅ (incl. partial sessions) |

If you ask about a year with no bundled data, the library raises `HolidayDataMissing` instead of guessing. That's deliberate: a bot should never assume the market is open on a day it knows nothing about.

Sources: NSE circular NSE/FAOP/71777, MCX circular MCX/TRD/636/2025, and the exchanges' Muhurat trading circulars. Always check the official exchange circulars for anything critical.

## Contributing

Exchanges publish next year's holidays every December. The most helpful contribution is adding `src/india_market_calendar/data/<year>.json` (copy the format of `2026.json`) with a link to the official circular in the PR.

```bash
git clone https://github.com/dineshkumarvpd1996-web/india-market-calendar
cd india-market-calendar
pip install -e ".[test]"
pytest
```

Bug reports and ideas welcome in Issues.

## License

MIT
