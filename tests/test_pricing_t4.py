"""Regression for Ticket T4: the 21:00 one-hour slot ends at closing."""

import pricing


def test_nine_pm_one_hour_slot_is_allowed():
    assert pricing.check_slot(21, 1) is None


def test_booking_ending_after_22_is_rejected():
    assert pricing.check_slot(21, 2) == "Arena closes at 22:00"
