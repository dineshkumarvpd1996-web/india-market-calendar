"""Trading calendar and market hours for Indian exchanges (NSE, BSE, MCX).

All times are in Indian Standard Time (IST, UTC+05:30). IST has no daylight
saving, so a fixed offset is used and no timezone database is needed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from importlib import resources
from typing import List, Optional, Union

IST = timezone(timedelta(hours=5, minutes=30), name="IST")

EXCHANGES = ("NSE", "BSE", "MCX")

# Regular session times
_EQUITY_OPEN = time(9, 15)
_EQUITY_CLOSE = time(15, 30)
_MCX_MORNING_OPEN = time(9, 0)
_MCX_SPLIT = time(17, 0)
_MCX_CLOSE_SUMMER = time(23, 30)  # while US daylight saving is in effect
_MCX_CLOSE_WINTER = time(23, 55)  # while US daylight saving is not in effect

DateLike = Union[date, datetime, str]


class HolidayDataMissing(LookupError):
    """Raised when no holiday data is bundled for the requested year.

    Failing loudly is deliberate: silently treating an unknown year as
    "no holidays" could make a trading bot place orders on a closed market.
    """


@dataclass(frozen=True)
class Holiday:
    date: date
    name: str
    exchange: str
    morning_closed: bool = True
    evening_closed: bool = True

    @property
    def full_day(self) -> bool:
        return self.morning_closed and self.evening_closed


@dataclass(frozen=True)
class Session:
    start: datetime
    end: datetime
    name: str = "regular"

    def contains(self, dt: datetime) -> bool:
        return self.start <= dt < self.end


# --------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------

@lru_cache(maxsize=None)
def _load_year(year: int) -> dict:
    try:
        text = (
            resources.files("india_market_calendar")
            .joinpath("data", f"{year}.json")
            .read_text(encoding="utf-8")
        )
    except FileNotFoundError:
        raise HolidayDataMissing(
            f"No holiday data bundled for {year}. Upgrade the package or "
            f"contribute data/{year}.json once the exchanges publish it."
        ) from None
    return json.loads(text)


def available_years() -> List[int]:
    """Years for which holiday data is bundled."""
    folder = resources.files("india_market_calendar").joinpath("data")
    years = []
    for entry in folder.iterdir():
        stem = entry.name.rsplit(".", 1)[0]
        if entry.name.endswith(".json") and stem.isdigit():
            years.append(int(stem))
    return sorted(years)


def _check_exchange(exchange: str) -> str:
    ex = exchange.upper()
    if ex not in EXCHANGES:
        raise ValueError(f"Unknown exchange {exchange!r}. Use one of {EXCHANGES}.")
    return ex


def _to_date(d: DateLike) -> date:
    if isinstance(d, datetime):
        return _to_ist(d).date()
    if isinstance(d, date):
        return d
    return date.fromisoformat(d)


def _to_ist(dt: Optional[datetime]) -> datetime:
    if dt is None:
        return datetime.now(IST)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=IST)  # naive datetimes are treated as IST
    return dt.astimezone(IST)


def _parse_time(s: str) -> time:
    hh, mm = s.split(":")
    return time(int(hh), int(mm))


def _at(d: date, t: time) -> datetime:
    return datetime.combine(d, t, tzinfo=IST)


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------

def holidays(exchange: str, year: int) -> List[Holiday]:
    """All weekday trading holidays for an exchange in a year.

    For MCX, partial holidays are included; check ``morning_closed`` and
    ``evening_closed`` to see which session is shut.
    """
    ex = _check_exchange(exchange)
    data = _load_year(year)[ex]
    result = []
    for h in data["holidays"]:
        result.append(
            Holiday(
                date=date.fromisoformat(h["date"]),
                name=h["name"],
                exchange=ex,
                morning_closed=h.get("morning", "closed") == "closed",
                evening_closed=h.get("evening", "closed") == "closed",
            )
        )
    return result


def get_holiday(exchange: str, d: DateLike) -> Optional[Holiday]:
    """The holiday on a date, or None if the date is not a listed holiday."""
    day = _to_date(d)
    for h in holidays(exchange, day.year):
        if h.date == day:
            return h
    return None


def mcx_evening_close(d: DateLike) -> time:
    """MCX evening-session closing time for a date.

    MCX closes at 23:30 IST while US daylight saving is in effect (second
    Sunday of March to first Sunday of November) and 23:55 IST otherwise.
    The change applies from the Monday after the US clock change.
    """
    day = _to_date(d)
    dst_start = _nth_sunday(day.year, 3, 2)
    dst_end = _nth_sunday(day.year, 11, 1)
    if dst_start < day <= dst_end:
        return _MCX_CLOSE_SUMMER
    return _MCX_CLOSE_WINTER


def _nth_sunday(year: int, month: int, n: int) -> date:
    first = date(year, month, 1)
    offset = (6 - first.weekday()) % 7  # days until the first Sunday
    return first + timedelta(days=offset + 7 * (n - 1))


def sessions(exchange: str, d: DateLike) -> List[Session]:
    """Trading sessions on a date (empty list if the market is closed)."""
    ex = _check_exchange(exchange)
    day = _to_date(d)
    data = _load_year(day.year)[ex]

    # Special sessions (Muhurat trading, Budget day) can fall on weekends.
    for s in data.get("special_sessions", []):
        if date.fromisoformat(s["date"]) == day:
            return [Session(_at(day, _parse_time(s["start"])),
                            _at(day, _parse_time(s["end"])), s["name"])]

    if day.weekday() >= 5:  # Saturday / Sunday
        return []

    hol = get_holiday(ex, day)

    if ex in ("NSE", "BSE"):
        if hol is not None:
            return []
        return [Session(_at(day, _EQUITY_OPEN), _at(day, _EQUITY_CLOSE))]

    # MCX: morning 09:00-17:00, evening 17:00-23:30/23:55
    morning_open = hol is None or not hol.morning_closed
    evening_open = hol is None or not hol.evening_closed
    close = mcx_evening_close(day)
    if morning_open and evening_open:
        return [Session(_at(day, _MCX_MORNING_OPEN), _at(day, close))]
    if morning_open:
        return [Session(_at(day, _MCX_MORNING_OPEN), _at(day, _MCX_SPLIT), "morning")]
    if evening_open:
        return [Session(_at(day, _MCX_SPLIT), _at(day, close), "evening")]
    return []


def is_trading_day(exchange: str, d: DateLike = None) -> bool:
    """True if the exchange has any trading session on the date (default: today, IST)."""
    day = _to_date(d) if d is not None else datetime.now(IST).date()
    return bool(sessions(exchange, day))


def is_open(exchange: str, dt: Optional[datetime] = None) -> bool:
    """True if the exchange is open at a moment (default: now). Naive datetimes are IST."""
    now = _to_ist(dt)
    return any(s.contains(now) for s in sessions(exchange, now.date()))


def next_open(exchange: str, dt: Optional[datetime] = None, max_days: int = 30) -> datetime:
    """Start of the next session after ``dt``, or ``dt`` itself if open now."""
    now = _to_ist(dt)
    for i in range(max_days + 1):
        day = now.date() + timedelta(days=i)
        for s in sessions(exchange, day):
            if s.contains(now):
                return now
            if s.start > now:
                return s.start
    raise LookupError(f"No {exchange} session found within {max_days} days.")


def next_close(exchange: str, dt: Optional[datetime] = None, max_days: int = 30) -> datetime:
    """End of the current session, or of the next one if the market is closed."""
    now = _to_ist(dt)
    for i in range(max_days + 1):
        day = now.date() + timedelta(days=i)
        for s in sessions(exchange, day):
            if s.end > now:
                return s.end
    raise LookupError(f"No {exchange} session found within {max_days} days.")


def market_status(exchange: str, dt: Optional[datetime] = None) -> dict:
    """A summary dict, handy for logging or a bot's health check."""
    ex = _check_exchange(exchange)
    now = _to_ist(dt)
    open_now = is_open(ex, now)
    hol = None if now.weekday() >= 5 else get_holiday(ex, now)
    return {
        "exchange": ex,
        "time": now.isoformat(timespec="seconds"),
        "is_open": open_now,
        "holiday": hol.name if hol else None,
        "next_open": None if open_now else next_open(ex, now).isoformat(timespec="minutes"),
        "next_close": next_close(ex, now).isoformat(timespec="minutes"),
    }
