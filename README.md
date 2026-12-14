# Aadukalam Sports Arena

A court booking web app built with Python, Flask, SQLite, HTML, CSS, and vanilla JavaScript.

## Run locally

Python 3.10 or newer is recommended.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m flask --app app run --debug
```

Open <http://127.0.0.1:5000>. The first run creates `aadukalam.db` and adds these courts at the rates confirmed in the local database:

| Court | Sport | Rate |
| --- | --- | ---: |
| Football Pitch 1 | Football | ₹1,200/hour |
| Badminton Court 1 | Badminton | ₹300/hour |
| Badminton Court 2 | Badminton | ₹300/hour |
| Cricket Practice Pitch | Cricket | ₹1,000/hour |

Change the seed values in `init_db()` in `app.py` if the arena updates its inventory or rates. The database only seeds courts when the courts table is empty; existing databases keep their saved records.

To create a staff account locally, run:

```bash
python -m flask --app app create-staff
```

Registration always creates a customer account. Create staff accounts with this command so a public registration request cannot grant staff access.

For a deployed service, run the same command in the service's shell after deployment so the staff account is created in the persistent database.

## Automated checks

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
```

GitHub Actions runs this suite on pushes and pull requests.

## API overview

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Deployment health check |
| GET | `/api/session` | Current user and CSRF token |
| POST | `/api/auth/register` | Create a customer account |
| POST | `/api/auth/login` | Start a session |
| POST | `/api/auth/logout` | End a session |
| GET | `/api/courts` | List active courts; optional `sport` filter |
| GET | `/api/availability?date=YYYY-MM-DD` | Courts and slots; optional `sport` and `duration_hours` filters |
| POST | `/api/bookings` | Book a one or two hour session (authenticated customer) |
| GET | `/api/bookings` | Customer's bookings, or all bookings for staff |
| DELETE | `/api/bookings/<id>` | Cancel a booking the user owns |
| GET | `/api/staff/bookings` | Staff-only list of all bookings |

API write requests require the `X-CSRF-Token` returned by `/api/session`, login, or registration. Customers can book one or two consecutive hours between 07:00 and 22:00 Chennai time. Availability checks cover the full selected duration, and the booking endpoint uses a write transaction to prevent overlapping confirmed reservations for the same court.

## Deploy to Render

The included `render.yaml` configures a Python web service, Gunicorn, a generated secret key, and a persistent disk for SQLite. Render's default filesystem is ephemeral, so the disk is needed to retain accounts and bookings across deploys. A persistent disk requires a paid Render web service; check the current plan and cost before deploying. The disk is mounted at `/var/data`, and `DATABASE_PATH` points the app there.

Connect the GitHub repository in Render and deploy the Blueprint from `render.yaml`. The health check is `/api/health`.

## Assessment notes

- The `flask-template/` directory is the starter sample from the repository and is not used by the app. The application entry point is the root `app.py`.
- Keep the AI assistance record in [AI_USAGE_LOG.md](AI_USAGE_LOG.md), and add to it as the project progresses.
- Do not commit `.env`, virtual environments, or local SQLite database files.
