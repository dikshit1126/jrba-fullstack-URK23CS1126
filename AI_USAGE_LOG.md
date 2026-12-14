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

## 14 December 2026 — JRBA assessment implementation

- **Tool:** OpenAI Codex.
- **Task:** Implement the supplied JRBA assessment brief and debug the six quote tickets.
- **Assistance used:** Extracted the supplied starter files from the PDF; aligned the app with its SQLite schema and API contracts; corrected quote URL fields, total-field naming, 18:00 peak boundary, 22:00 closing boundary, GST rounding and Indian-time date formatting; added Python integration/API tests, Node tests, SQL files, and GitHub Actions configuration.
- **Human review:** The project owner should review each code change, rewrite the BUGS.md explanations in their own words, fill the report scaffold, add genuine screenshots and complete the AI-log reflection.
- **Validation:** Locally, `python -m pytest -v` passed 31 tests and `node --test tests/quote.test.js` passed 4 tests. The latest GitHub Actions run passed: https://github.com/dikshit1126/jrba-fullstack-urk23cs1126/actions/runs/49353701983. The live homepage, courts and quote requests returned HTTP 200; `/api/health` currently reports `env: development`, so production mode still needs to be set in Render. Mobile browser testing is still outstanding.
- **AI correction:** An earlier suggestion to use hosted PostgreSQL did not follow the PDF's SQLite-only and free-hosting requirements. The app configuration was changed back to SQLite after checking the brief.
