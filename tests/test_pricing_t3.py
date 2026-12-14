"""Regression for Ticket T3: peak pricing starts at 18:00."""

import pricing


def test_hour_starting_at_18_gets_peak_price():
    # 2026-12-14 is a weekday, so no weekend surcharge applies.
    assert pricing.hourly_rate(1200, "2026-12-14", 18) == 1500
