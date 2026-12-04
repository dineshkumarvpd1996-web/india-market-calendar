"""Is the Indian market open? Trading holidays and hours for NSE, BSE and MCX."""

from .calendar import (
    EXCHANGES,
    IST,
    Holiday,
    HolidayDataMissing,
    Session,
    available_years,
    get_holiday,
    holidays,
    is_open,
    is_trading_day,
    market_status,
    mcx_evening_close,
    next_close,
    next_open,
    sessions,
)

__version__ = "0.1.0"

__all__ = [
    "EXCHANGES",
    "IST",
    "Holiday",
    "HolidayDataMissing",
    "Session",
    "available_years",
    "get_holiday",
    "holidays",
    "is_open",
    "is_trading_day",
    "market_status",
    "mcx_evening_close",
    "next_close",
    "next_open",
    "sessions",
]
