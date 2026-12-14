# JRBA Full-Stack Sports Arena

Live app: https://aadukalam-sports-arena.onrender.com/<br>
Repository: https://github.com/dikshit1126/jrba-fullstack-urk23cs1126

A Flask and SQLite court-booking app for Aadukalam Sports Arena. It includes seeded arena data, JSON APIs, password-hashed accounts, owner-protected bookings, server-calculated quotes, and a responsive browser page.

## Run locally

Use Python 3.10+, and Node.js 20+ for the JavaScript tests.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. On first run the app creates `arena.db`, loads `schema.sql` and `seed.sql`, then hashes the four sample account passwords. Sample accounts are `arun@example.com` / `Arun@2026` and `nandhini@aadukalam.in` / `Staff@2026` (staff).

## Environment variables

| Variable | Local default | Render value |
| --- | --- | --- |
| `APP_ENV` | `development` | `production` |
| `SECRET_KEY` | `dev-only-secret` | Generate a unique secret in Render; never commit it |
| `DATABASE_PATH` | `arena.db` | `arena.db` |

Copy `.env.example` to `.env` only if you use a local environment loader. The app reads environment variables directly. Production refuses to start with the development secret. The free Render filesystem is ephemeral; the sample database is recreated from the SQL files after a restart or redeploy, as expected by this assessment. Confirm the live health endpoint reports `env: production` after setting `APP_ENV=production` in Render.

## API endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Status and environment |
| GET | `/api/courts` | Active courts; optional case-insensitive `sport` filter |
| GET | `/api/courts/<id>` | One active court |
| GET | `/api/courts/<id>/slots?date=YYYY-MM-DD` | Availability for all 16 hours |
| GET | `/api/quote?court_id=1&date=YYYY-MM-DD&start_hour=18&hours=2` | Public price breakdown |
| POST | `/api/auth/register` | Register and sign in a customer |
| POST | `/api/auth/login` | Start a session |
| POST | `/api/auth/logout` | Clear the session |
| GET | `/api/auth/me` | Current signed-in user |
| POST | `/api/bookings` | Book a slot; amount is calculated on the server |
| GET | `/api/bookings/mine` | Current user's bookings |
| POST | `/api/bookings/<id>/cancel` | Cancel an owned booking or staff booking |
| GET | `/api/admin/bookings?date=YYYY-MM-DD` | Staff-only bookings for a date |

## Automated checks

```bash
python -m pytest -v
node --test tests/quote.test.js
```

GitHub Actions runs both suites on each push and pull request. `queries.sql` contains the five assessment SQL queries, and `BUGS.md` records the six quote regressions and their proving tests.
