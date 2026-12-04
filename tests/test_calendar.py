from datetime import date, datetime, time, timezone

import pytest

import india_market_calendar as imc
from india_market_calendar import IST


def ist(y, m, d, hh=0, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=IST)


# ---- holiday data ----------------------------------------------------------

def test_holiday_counts_2026():
    assert len(imc.holidays("NSE", 2026)) == 16
    assert len(imc.holidays("BSE", 2026)) == 16
    assert len(imc.holidays("MCX", 2026)) == 17


def test_all_listed_holidays_are_weekdays():
    for ex in imc.EXCHANGES:
        for h in imc.holidays(ex, 2026):
            assert h.date.weekday() < 5, (ex, h)


def test_mcx_full_day_holidays_2026():
    full = {h.date for h in imc.holidays("MCX", 2026) if h.full_day}
    assert full == {date(2026, 1, 26), date(2026, 4, 3), date(2026, 10, 2), date(2026, 12, 25)}


def test_missing_year_raises():
    with pytest.raises(imc.HolidayDataMissing):
        imc.is_trading_day("NSE", date(1999, 1, 4))


def test_unknown_exchange():
    with pytest.raises(ValueError):
        imc.is_open("NYSE", ist(2026, 12, 4, 10))


# ---- NSE / BSE -------------------------------------------------------------

@pytest.mark.parametrize("ex", ["NSE", "BSE"])
def test_equity_regular_day(ex):
    assert imc.is_open(ex, ist(2026, 12, 4, 9, 15))
    assert imc.is_open(ex, ist(2026, 12, 4, 15, 29))
    assert not imc.is_open(ex, ist(2026, 12, 4, 15, 30))
    assert not imc.is_open(ex, ist(2026, 12, 4, 9, 14))


@pytest.mark.parametrize("ex", ["NSE", "BSE"])
def test_equity_holiday_and_weekend(ex):
    assert not imc.is_trading_day(ex, date(2026, 12, 25))
    assert not imc.is_trading_day(ex, date(2026, 12, 5))  # Saturday
    assert imc.get_holiday(ex, "2026-12-25").name == "Christmas"


def test_muhurat_session_on_sunday():
    assert imc.is_open("NSE", ist(2026, 11, 8, 14, 30))
    assert not imc.is_open("NSE", ist(2026, 11, 8, 10, 0))
    assert imc.sessions("MCX", date(2026, 11, 8))[0].name.startswith("Muhurat")


# ---- MCX -------------------------------------------------------------------

def test_mcx_partial_holiday_evening_open():
    d = date(2026, 11, 24)  # Guru Nanak Jayanti: morning closed, evening open
    assert not imc.is_open("MCX", ist(2026, 11, 24, 11, 0))
    assert imc.is_open("MCX", ist(2026, 11, 24, 18, 0))
    assert imc.sessions("MCX", d)[0].name == "evening"


def test_mcx_new_year_morning_only():
    assert imc.is_open("MCX", ist(2026, 1, 1, 10, 0))
    assert not imc.is_open("MCX", ist(2026, 1, 1, 18, 0))


def test_mcx_full_holiday():
    assert not imc.is_trading_day("MCX", date(2026, 12, 25))


def test_mcx_evening_close_dst():
    assert imc.mcx_evening_close(date(2026, 7, 1)) == time(23, 30)   # US summer
    assert imc.mcx_evening_close(date(2026, 12, 4)) == time(23, 55)  # US winter
    assert imc.mcx_evening_close(date(2026, 3, 6)) == time(23, 55)   # before 8 Mar
    assert imc.mcx_evening_close(date(2026, 3, 9)) == time(23, 30)   # Monday after
    assert imc.mcx_evening_close(date(2026, 11, 2)) == time(23, 55)  # Monday after 1 Nov


def test_mcx_open_late_evening_winter():
    assert imc.is_open("MCX", ist(2026, 12, 4, 23, 50))
    assert not imc.is_open("MCX", ist(2026, 12, 4, 23, 55))


# ---- next_open / next_close / timezone handling -----------------------------

def test_next_open_skips_weekend_and_holiday():
    # Thursday 24 Dec after close -> Christmas Friday -> weekend -> Monday 28 Dec
    assert imc.next_open("NSE", ist(2026, 12, 24, 16, 0)) == ist(2026, 12, 28, 9, 15)


def test_next_open_mcx_partial_holiday():
    # Before 24 Nov morning: next MCX session starts at 17:00 that day
    assert imc.next_open("MCX", ist(2026, 11, 24, 8, 0)) == ist(2026, 11, 24, 17, 0)


def test_next_close():
    assert imc.next_close("NSE", ist(2026, 12, 4, 10, 0)) == ist(2026, 12, 4, 15, 30)


def test_utc_input_is_converted():
    utc = datetime(2026, 12, 4, 4, 0, tzinfo=timezone.utc)  # 09:30 IST
    assert imc.is_open("NSE", utc)


def test_naive_datetime_treated_as_ist():
    assert imc.is_open("NSE", datetime(2026, 12, 4, 10, 0))


def test_market_status_shape():
    s = imc.market_status("MCX", ist(2026, 12, 25, 12, 0))
    assert s["is_open"] is False
    assert s["holiday"] == "Christmas"
    assert s["next_open"].startswith("2026-12-28T09:00")


def test_available_years():
    assert 2026 in imc.available_years()


def test_cli_holidays(capsys):
    from india_market_calendar.cli import main
    assert main(["holidays", "mcx", "2026"]) == 0
    out = capsys.readouterr().out
    assert "Christmas" in out and "evening open" in out
