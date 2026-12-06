# ApplyTrack

A Full-Stack Job Application Management System built with python Django and Django REST Framework. Keep all your applications, interview rounds, and follow-ups organized in one place.

---

## What it does

When you're applying to multiple companies at once, it's easy to lose track of where you stand. ApplyTrack lets you:

- Add and manage job applications with status tracking (Interested → Applied → Interview → Offer etc.)
- Log interview rounds for each application with date, time, and mode
- Set follow-up reminders so you never forget to check back
- See a dashboard with summary counts, your recent applications and upcoming interviews
- View upcoming interviews and pending follow-ups in a calendar view (missed follow-ups stay visible, marked "Overdue")
- Filter and search your applications by status, platform, type, or date range
- See in-app reminders on the dashboard for overdue follow-ups and for interviews and follow-ups due today or tomorrow
- Every user's data is private — no one else can see your applications

---

## Tech stack

- **Backend** — Python, Django 5, Django REST Framework
- **Frontend** — HTML, CSS, JavaScript
- **Database** — SQLite 


---

## Project structure

```
ApplyTrack/
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── tracker/
│   ├── migrations/
│   ├── static/tracker/
│   │   ├── css/
│   │   │   ├── style.css      (shared application and authentication styles)
│   │   │   └── auth.css       (login & register styles)
│   │   └── js/app.js
│   ├── templates/tracker/
│   │   ├── base.html          (layout for the logged-in pages)
│   │   ├── auth_base.html     (layout for login & register)
│   │   ├── dashboard.html
│   │   ├── applications.html
│   │   ├── interviews.html
│   │   ├── followups.html
│   │   ├── calendar.html
│   │   ├── login.html
│   │   └── register.html
│   ├── admin.py
│   ├── models.py
│   ├── serializers.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
├── manage.py
├── Procfile
└── requirements.txt
```

---

## Getting started

**Requirements:** Python 3.10+

**1. Clone the repo and go into the project folder**

```bash
git clone https://github.com/your-username/ApplyTrack.git
cd ApplyTrack
```

**2. Create and activate a virtual environment**

Windows:
```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
```

Mac/Linux:
```bash
python3 -m venv venv
source venv/bin/activate
```

**3. Install dependencies**

```bash
pip install -r requirements.txt
```

**4. Run migrations and start the server**

```bash
python manage.py migrate
python manage.py runserver
```

**5. Open in browser**

Go to `http://127.0.0.1:8000/` and register a new account.

**6. (Optional) Run the tests**

```bash
python manage.py test
```

---

## Reminders

Reminders are **in-app only**: ApplyTrack does not send emails, push notifications or SMS. They appear when you open the app.

| Where | What you see |
|-------|--------------|
| Dashboard banner | Overdue follow-ups (red), follow-ups and interviews due today (amber), interviews tomorrow (purple). The banner is hidden when there is nothing to remind you about. |
| Calendar | Upcoming interviews and every pending follow-up. A pending follow-up whose date has passed stays on the list with an **Overdue** tag. |
| Follow-ups page | Pending follow-ups with a past date get an **Overdue** tag. |

Completing a follow-up removes it from the banner and the calendar. Only the logged-in user's own records are ever used. Dates use the `TIME_ZONE` setting (`Asia/Kolkata`).

Email or phone reminders would need an email service and a scheduled job (for example cron) running every day; they are not included.

## API reference

All API endpoints are under `/api/`. The frontend uses these internally via `fetch`.

### Auth

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/register/` | Create a new account |
| POST | `/api/login/` | Log in |
| POST | `/api/logout/` | Log out |

### Applications

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET, POST | `/api/applications/` | List all or create a new application |
| GET, PATCH, DELETE | `/api/applications/<id>/` | Get, update, or delete one application |

**Filter parameters for GET `/api/applications/`:**
`search`, `status`, `platform`, `application_type`, `date_from`, `date_to`

### Interviews & Follow-ups

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET, POST | `/api/interviews/` | List all or add an interview |
| GET, PATCH, DELETE | `/api/interviews/<id>/` | Get, update, or delete one interview |
| GET, POST | `/api/followups/` | List all or add a follow-up |
| GET, PATCH, DELETE | `/api/followups/<id>/` | Get, update, or delete one follow-up |

---

## Data models

**Application** — company, role, type, platform, date, status, notes, deadline (must not be before the application date), salary  
**Interview** — linked to an application, round name, date, time, mode (online/offline), location  
**FollowUp** — linked to an application, date, notes, completed flag

---

## Notes

- This project uses SQLite which is fine for local use. For production, switch to PostgreSQL.
- `settings.py` reads `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` from environment variables.
- Local development defaults to `DEBUG=True` and a development-only key. Never use that key in production.
- For deployment, set a unique `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS` to your domain, and `CSRF_TRUSTED_ORIGINS` to your HTTPS origin(s). Production startup intentionally fails if the development key is still in use.
- Static files are served with WhiteNoise. Before deploying run `python manage.py collectstatic --noinput` (the included `Procfile` starts the app with gunicorn).
- The Calendar page shows one list of upcoming interviews and pending follow-ups (including overdue ones) sorted by date and time, not a month-grid calendar.
- Login and register are rate limited to 20 requests per minute per IP (`DEFAULT_THROTTLE_RATES` in `settings.py`).
- `TRUST_PROXY_SSL_HEADER` (default `True` when `DEBUG=False`) makes Django trust the `X-Forwarded-Proto` header sent by hosts such as Render or Heroku. Set it to `False` if the app is exposed directly to the internet without a proxy.

## Deploying

Set these environment variables on your host: `DEBUG=False`, `SECRET_KEY` (long random value), `ALLOWED_HOSTS` (your domain) and `CSRF_TRUSTED_ORIGINS` (`https://your-domain`).

- **Heroku-style hosts** read the `Procfile`: it runs `migrate` on every release and then starts gunicorn.
- **Render and similar hosts** ignore the `Procfile`. Use build command `pip install -r requirements.txt && python manage.py collectstatic --noinput` and start command `python manage.py migrate --noinput && gunicorn config.wsgi:application`.
- **Important:** SQLite is a single file on the server's disk. Many free hosts wipe that disk on every restart or redeploy, which deletes all users and applications. For real use, attach a persistent disk or switch to PostgreSQL.
- Optional: `python manage.py createsuperuser` to use `/admin/`.

## Audit and clean setup

The distributable ZIP intentionally does not include `db.sqlite3` or any existing user records. The database is created locally by `python manage.py migrate`.

For the source review, see [AUDIT_FIXES.md](AUDIT_FIXES.md). The audit ZIP includes an expanded automated test suite. Run `python manage.py check` and `python manage.py test` after installing the dependencies.

`.env.example` documents the environment variables used for deployment; Django does not automatically load that file. Set those values in your shell or hosting provider's environment settings.
