from datetime import date

from publicdata.trade_window import months_window


def test_months_window_excludes_this_month_and_spans_24_months():
    from_ym, to_ym = months_window(date(2026, 12, 6), 24)
    assert to_ym == "2026-11"
    assert from_ym == "2024-12"


def test_months_window_year_boundary():
    from_ym, to_ym = months_window(date(2026, 1, 15), 24)
    assert to_ym == "2025-12"
    assert from_ym == "2024-01"


def test_months_window_12_months():
    from_ym, to_ym = months_window(date(2026, 12, 6), 12)
    assert to_ym == "2026-11"
    assert from_ym == "2025-12"
