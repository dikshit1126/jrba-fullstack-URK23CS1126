"""Regression for Ticket T5: GST rounds .5 rupees up."""

import pricing


def test_cricket_net_monday_quote_rounds_gst_half_up():
    result = pricing.quote(300, "2026-12-14", 19, 1)
    assert result == {
        "lines": [{"hour": 19, "rate": 375}],
        "subtotal": 375,
        "gst": 68,
        "total": 443,
    }
