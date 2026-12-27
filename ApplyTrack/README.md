# ApplyTrack

A job application tracking system built with Python Django and Django REST Framework. Keep applications, interview rounds, follow-ups, preparation notes and reminders in one place.

## Contents

[Features](#features) · [Tech stack](#tech-stack) · [Project structure](#project-structure) · [Getting started](#getting-started) · [Environment variables](#environment-variables) · [Reminders](#reminders) · [API](#api-reference) · [Data models](#data-models) · [Testing](#testing) · [Deployment](#deployment-render--tidb--brevo) · [Security](#security) · [Limitations](#limitations)

## Features

**Accounts**
- Registration with email verification; the verification link signs the user in.
- Login with username or email, show/hide password, forgot password.
- Email domain check and username rules.
- A new email address is saved only after its confirmation link is opened.

**Job tracking**
- Applications with status (Interested, Applied, Assessment, Interview, Offer, Rejected, Withdrawn), search and filters.
- Resume upload (up to 5 MB) and download per application.
- Interview rounds, follow-ups, dashboard and calendar.
- Interview preparation (questions and notes) and feedback for past rounds.
- Export of applications and interviews to Excel or PDF.

**Reminders**
- Email, dashboard banner and website popups, configurable from the profile.

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.10+, Django 5, Django REST Framework |
| Frontend | Django templates, HTML, CSS, JavaScript |
| Database | SQLite (local), MySQL compatible such as TiDB (production) |
| Email | Brevo API (production), SMTP or console (local) |
| Export | openpyxl, ReportLab |
| Serving | Gunicorn, WhiteNoise |

## Project structure

```
ApplyTrack/
├── config/                 settings, root URLs, WSGI/ASGI
├── tracker/
│   ├── management/commands/send_reminders.py
│   ├── migrations/
│   ├── static/tracker/     css/ (style, auth, intro) and js/app.js
│   ├── templates/tracker/  pages: intro, login, register, account, dashboard,
│   │                       applications, interviews, followups, calendar,
│   │                       notes, export, profile
│   ├── models.py
│   ├── serializers.py      API validation
│   ├── views.py            pages, APIs, popups, export
│   ├── brevo.py            Brevo email backend
│   ├── urls.py
│   └── tests.py
├── .env.example
├── manage.py
├── Procfile
└── requirements.txt
```

## Getting started

```bash
git clone https://github.com/your-username/ApplyTrack.git
cd ApplyTrack
python -m venv venv
```

Activate it (Windows: `venv\Scripts\activate`, macOS/Linux: `source venv/bin/activate`), then:

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open http://127.0.0.1:8000/. Without email settings, verification and reset links are printed in the `runserver` terminal.

To send email reminders locally, keep this running in a second terminal:

```bash
python manage.py send_reminders --loop
```

## Environment variables

They can be set on the host, or in a `.env` file next to `manage.py` for local use. Never commit `.env`.

| Variable | Purpose |
|---|---|
| `DEBUG` | `False` in production (default `True`) |
| `SECRET_KEY` | Long random value, required when `DEBUG=False` |
| `ALLOWED_HOSTS` | Comma separated domains, without `https://` |
| `CSRF_TRUSTED_ORIGINS` | Full origins, for example `https://example.onrender.com` |
| `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE` | MySQL is used when `MYSQL_HOST` is set |
| `MYSQL_SSL_CA` | CA file path for an encrypted database connection |
| `BREVO_API_KEY`, `MAIL_FROM` | Brevo API key and verified sender |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Optional SMTP (Gmail needs an App Password) |
| `CRON_SECRET` | Secret part of the reminder URL |

## Reminders

| Channel | Behaviour |
|---|---|
| Email | Sent once per interview or follow-up, at the chosen time before it. Changing the date or time can send it again. |
| Website popup | At the chosen time, or once on the day if no time is set. Hidden after it is dismissed. |
| Dashboard banner | Interviews today and tomorrow, follow-ups due today and overdue. |

Follow-ups, and interviews without a time, count as 9:00 AM (`Asia/Kolkata`). Rejected and Withdrawn applications get no reminders.

## API reference

The API uses session authentication and CSRF protection. Every user sees only their own records.

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/register/`, `/api/login/`, `/api/logout/` | Account actions |
| GET, PATCH | `/api/profile/` | Profile and reminder settings |
| GET, POST | `/api/applications/` | List or create |
| GET, PUT, PATCH, DELETE | `/api/applications/<id>/` | One application |
| GET, POST | `/api/interviews/`, `/api/followups/` | List or create |
| GET, PUT, PATCH, DELETE | `/api/interviews/<id>/`, `/api/followups/<id>/` | One record |
| GET | `/api/popups/` | Popups due now |

Application filters: `search`, `status`, `platform`, `application_type`, `date_from`, `date_to`.

## Data models

| Model | Holds |
|---|---|
| Application | Company, role, type, platform, application date, deadline, status, location, salary, job URL, notes, resume |
| Interview | Round, date, time, mode, location, notes, preparation, feedback |
| FollowUp | Date, notes, completed flag |
| UserProfile | Email and popup reminder settings |
| ReminderLog | Emails already sent |


## Deployment (Render + TiDB + Brevo)

1. **Database:** create a TiDB Cloud Starter instance and note host, port `4000`, user and password.
2. **Email:** in Brevo, verify a sender and create an API key. If "Block unknown IP addresses" is on, Render requests may be rejected.
3. **Render web service:**
   - Build command: `pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate`
   - Start command: `gunicorn config.wsgi:application`
   - Add the environment variables above, with `DEBUG=False` and `MYSQL_SSL_CA=/etc/ssl/certs/ca-certificates.crt`.
4. **Reminders:** on a cron service such as cron-job.org, call `https://<your-domain>/cron/reminders/<CRON_SECRET>/` every 5 minutes.

## Security

- Email verification before first login, and Django password hashing.
- Login and registration are rate limited (20 requests per minute per IP).
- HTTPS redirect and secure cookies when `DEBUG=False`.
- Login errors say whether the account or the password is wrong, which reveals whether an account exists.

## Limitations

- Uploaded resumes are stored on the server disk. Hosts with a temporary disk (such as Render free) lose them on restart or redeploy.
- Free tiers of Render, TiDB, Brevo and cron services have limits that can change.
- Hindi (Devanagari) text does not render correctly in PDF export.