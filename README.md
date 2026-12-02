# ApplyTrack

A Full-Stack Job Application Management System built with python Django and Django REST Framework. Keep all your applications, interview rounds, and follow-ups organized in one place.

---

## What it does

When you're applying to multiple companies at once, it's easy to lose track of where you stand. ApplyTrack lets you:

- Add and manage job applications with status tracking (Interested → Applied → Interview → Offer etc.)
- Log interview rounds for each application with date, time, and mode
- Set follow-up reminders so you never forget to check back
- See a dashboard with counts and a status breakdown chart
- View upcoming interviews and pending follow-ups in a calendar view
- Filter and search your applications by status, platform, type, or date range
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
│   └── wsgi.py
├── tracker/
│   ├── migrations/
│   ├── static/tracker/
│   │   ├── css/style.css
│   │   └── js/app.js
│   ├── templates/tracker/
│   │   ├── base.html
│   │   ├── main_shell.html
│   │   ├── dashboard.html
│   │   ├── applications.html
│   │   ├── interviews.html
│   │   ├── followups.html
│   │   ├── calendar.html
│   │   ├── login.html
│   │   └── register.html
│   ├── models.py
│   ├── serializers.py
│   ├── views.py
│   └── urls.py
├── manage.py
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

---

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
| GET | `/api/applications/<id>/history/` | Status change history for an application |

**Filter parameters for GET `/api/applications/`:**
`search`, `status`, `platform`, `application_type`, `date_from`, `date_to`

### Interviews & Follow-ups

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET, POST | `/api/interviews/` | List all or add an interview |
| GET, PATCH, DELETE | `/api/interviews/<id>/` | Get, update, or delete one interview |
| GET, POST | `/api/followups/` | List all or add a follow-up |
| GET, PATCH, DELETE | `/api/followups/<id>/` | Get, update, or delete one follow-up |

### Dashboard

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/dashboard/` | Summary counts, status breakdown, upcoming interviews, pending follow-ups |

---

## Data models

**Application** — company, role, type, platform, date, status, notes, deadline, salary  
**Interview** — linked to an application, round name, date, time, mode (online/offline), location  
**FollowUp** — linked to an application, date, notes, completed flag  
**StatusHistory** — auto-created whenever an application's status changes

---

## Notes

- This project uses SQLite which is fine for local use. For production, switch to PostgreSQL.
- The `SECRET_KEY` in `settings.py` is for development only. Change it before deploying.
- Set `DEBUG = False` and update `ALLOWED_HOSTS` before any public deployment.
- The Calendar page shows a list of upcoming events sorted by date, not a month-grid calendar.
