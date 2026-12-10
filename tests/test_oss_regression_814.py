from datetime import timedelta

from boltons.timeutils import parse_timedelta


def test_parse_timedelta_compact_components():
    assert parse_timedelta('1h30m15s') == timedelta(hours=1, minutes=30, seconds=15)
