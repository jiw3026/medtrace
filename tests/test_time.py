from datetime import date, datetime, timedelta, timezone

import pytest

from medtrace.timeutil import TimeParseError, parse_timestamp, resolve_timezone, to_iso


@pytest.mark.parametrize("s,iso", [
    ("2026-01-01T12:00:00Z", "2026-01-01T12:00:00Z"),
    ("2026-01-01T12:00Z", "2026-01-01T12:00:00Z"),
    ("2026-01-01 12:00:00+00:00", "2026-01-01T12:00:00Z"),
    ("2026-01-01T21:00:00+09:00", "2026-01-01T12:00:00Z"),
    ("2026-01-01T21:00:00+0900", "2026-01-01T12:00:00Z"),
    ("2026-01-01T07:00:00-05:00", "2026-01-01T12:00:00Z"),
    ("2026-01-01T12:00:00.123456789Z", "2026-01-01T12:00:00.123456Z"),
    ("2026-01-01T12:00:00,5Z", "2026-01-01T12:00:00.500000Z"),
])
def test_parse_iso(s, iso):
    assert to_iso(parse_timestamp(s)) == iso


@pytest.mark.parametrize("missing", [None, "", "  ", "NaT", "nan", float("nan")])
def test_missing(missing):
    assert parse_timestamp(missing) is None


@pytest.mark.parametrize("bad,code", [
    ("2026-01-01T12:00:00", "naive_timestamp"),
    ("2026-01-01", "date_only"),
    ("2026-13-01T00:00:00Z", "invalid_timestamp"),
    ("2026-02-30T00:00:00Z", "invalid_timestamp"),
    ("2026-01-01T25:00:00Z", "invalid_timestamp"),
    ("01/02/2026 10:00", "invalid_timestamp"),
    ("yesterday", "invalid_timestamp"),
    ("2026-01-01T12:00:00+25:00", "invalid_timestamp"),
    (1767268800, "ambiguous_numeric_timestamp"),
    (True, "invalid_timestamp"),
    (date(2026, 1, 1), "date_only"),
    (datetime(2026, 1, 1, 12), "naive_timestamp"),
    ([1, 2], "invalid_timestamp"),
])
def test_invalid(bad, code):
    with pytest.raises(TimeParseError) as e:
        parse_timestamp(bad)
    assert e.value.code == code


def test_assume_timezone():
    tz = resolve_timezone("+09:00")
    assert to_iso(parse_timestamp("2026-01-01T21:00:00", tz)) == "2026-01-01T12:00:00Z"
    assert to_iso(parse_timestamp("2026-01-01T12:00:00", resolve_timezone("UTC"))) == "2026-01-01T12:00:00Z"
    # explicit offsets win over assumed timezone
    assert to_iso(parse_timestamp("2026-01-01T12:00:00Z", tz)) == "2026-01-01T12:00:00Z"


def test_aware_datetime():
    dt = datetime(2026, 1, 1, 21, tzinfo=timezone(timedelta(hours=9)))
    assert to_iso(parse_timestamp(dt)) == "2026-01-01T12:00:00Z"


def test_resolve_timezone_errors():
    with pytest.raises(TimeParseError):
        resolve_timezone("Not/AZone")
    with pytest.raises(TimeParseError):
        resolve_timezone("+30:00")
    assert resolve_timezone(None) is None


def test_iana_timezone():
    try:
        tz = resolve_timezone("Asia/Seoul")
    except TimeParseError:
        pytest.skip("tz database not available")
    assert to_iso(parse_timestamp("2026-01-01T21:00:00", tz)) == "2026-01-01T12:00:00Z"


def test_unknown_zone_message_mentions_tzdata():
    with pytest.raises(TimeParseError, match="tzdata"):
        resolve_timezone("Not/AZone")
