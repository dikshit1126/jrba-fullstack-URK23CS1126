# Quote feature bug log

AI-assisted factual draft. Review each diagnosis and rewrite it in your own words before submission, as required by the assessment.

| # | Ticket | Side | Cause in the code | Fix | Test that proves it |
| --- | --- | --- | --- | --- | --- |
| 1 | T1 – quote always showed validation failure | Client/API contract | `buildQuoteUrl` sent `start`, while `/api/quote` requires `start_hour`. | Send the required `start_hour` parameter. | `tests/quote.test.js`: quote URL contract test. |
| 2 | T2 – total displayed ₹NaN | Client/API contract | `quoteSummary` read `total_amount`, but the API response field is `total`. | Format `quote.total`. | `tests/quote.test.js`: quote summary total-field test. |
| 3 | T3 – 18:00 weekday rate was not peak | Server | `is_peak` used `hour > PEAK_FROM`, excluding the boundary hour 18. | Treat `hour == 18` as peak with `>=`. | `tests/test_pricing_t3.py`: 18:00 hourly rate. |
| 4 | T4 – 21:00 one-hour booking was rejected | Server | `check_slot` rejected bookings when `start_hour + hours == CLOSE_HOUR`. | Reject only when the booking ends after 22:00. | `tests/test_pricing_t4.py`: 21:00 one-hour slot passes; a two-hour slot fails. |
| 5 | T5 – ₹67.50 GST was reported as ₹67 | Server | `int()` truncated the GST instead of rounding half up. | Use integer arithmetic to round `.5` upward. | `tests/test_pricing_t5.py`: Cricket Net weekday quote is ₹375 + ₹68 = ₹443. |
| 6 | T6 – date input showed yesterday after midnight in India | Client | `toISOString()` formats the UTC calendar date, not the India calendar date. | Format the date in `Asia/Kolkata` using `Intl.DateTimeFormat`. | `tests/quote.test.js`: UTC timestamp crossing IST midnight. |
