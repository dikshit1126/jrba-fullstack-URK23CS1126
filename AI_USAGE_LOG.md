# AI Usage Log

Add a dated entry whenever AI assistance contributes to this assessment. Review generated code, make it your own, and record your own validation results before submission.

## 14 December 2026

- **Tool:** OpenAI Codex.
- **Task:** Project setup and initial application implementation for Aadukalam Sports Arena.
- **Assistance used:** Reviewed the repository structure; drafted the Flask and SQLite app, customer registration/login, session and CSRF handling, court availability and booking APIs, booking cancellation, a staff booking view and staff account CLI command; drafted the HTML, CSS and JavaScript frontend; added a pytest suite and GitHub Actions workflow; and prepared dependency, ignore, README, and Render deployment files.
- **Human review / changes:** The project owner should review the implementation, replace the sample court prices with the arena's actual prices, and confirm the operating hours and booking rules meet the assessment brief.
- **Validation:** No automated tests or application run performed during initial implementation. The project owner later ran the app and reported a successful booking request, then ran the automated suite and reported 10 passing tests.
- **Deployment:** Not deployed. Render's persistent disk incurs a plan cost; review the current cost before creating the service.

## 14 December 2026 — booking and design enhancements

- **Tool:** OpenAI Codex.
- **Task:** Improve the booking experience and responsive presentation.
- **Assistance used:** Added one and two hour sessions with duration-aware availability and price totals; added court name search, Today/Tomorrow shortcuts, a live availability summary, and a collapsible mobile navigation; refined the visual layout and replaced sport emoji with custom inline SVG illustrations.
- **Human review:** Confirm the layout and session rules, especially that two-hour sessions are appropriate for each sport and venue.
- **Validation:** Automated tests were updated. The project owner later ran the suite and reported 10 passing tests.

## 14 December 2026 — venue data review

- **Tool:** OpenAI Codex.
- **Task:** Review local court and booking data supplied by the project owner.
- **Assistance used:** Read the owner's database screenshots to confirm the four seeded courts and hourly prices shown in the `courts` table: Football Pitch 1 (₹1,200), Badminton Courts 1 and 2 (₹300 each), and Cricket Practice Pitch (₹1,000). Updated the README inventory.
- **Privacy note:** A previous screenshot included a customer name, email, and password hash. It should not be used in project evidence; use anonymized accounts and redact personal data.
