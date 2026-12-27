# ApplyTrack — second audit (verified by running the project)

Every change below was checked by actually running the code: `manage.py check`,
`makemigrations --check`, 39 automated tests, a 26-step browser test (Playwright), before/after
screenshots of all pages (desktop + mobile) and a production-mode smoke test with gunicorn.

## Real bugs fixed

| # | Problem | Fix |
|---|---------|-----|
| 1 | **Edit modals lost dates.** Templates printed dates as `Dec. 6, 2026` / time as `2:30 p.m.`, which `<input type="date/time">` cannot read. Editing an application blanked the date and **silently erased the deadline**; editing an interview/follow-up blanked date and time. | `data-*` attributes now use `YYYY-MM-DD` and `HH:MM`. |
| 2 | A password with leading/trailing spaces was trimmed at registration but not at login, so the account could never log in. | Password is no longer trimmed. |
| 3 | `?date_from=2026-02-31` crashed the API with a 500 error. | Impossible dates now return a clear 400. |
| 4 | Usernames could contain any characters (spaces, `<script>` …). | Django's standard username rule is applied. |
| 5 | "Password too similar to username/email" check never ran (no user was passed to the validator). | Validated together with username and email. |
| 6 | Any 403 (including a failed CSRF check) redirected to the login page, hiding the real error. | Only a missing/expired session redirects; other errors show their message. |
| 7 | Calendar listed all interviews first and all follow-ups after, although the page says "sorted by date". | One merged list sorted by date and time. |
| 8 | With `DEBUG=False` behind an HTTPS proxy (Render/Heroku) `SECURE_SSL_REDIRECT` caused an endless redirect loop. | `SECURE_PROXY_SSL_HEADER` is set (switchable with `TRUST_PROXY_SSL_HEADER`). |
| 9 | Double-clicking Save created duplicate records. | Submit button is disabled while the request runs. |
| 10 | "Add interview/follow-up" with no application showed an empty dropdown. | A clear "Add an application first." message. |
| 11 | On login/register the **ApplyTrack name was purple on a dark purple panel** (almost invisible) because a global link colour overrode it, and the logo size/font differed from the app. | Logo and name now use the same size, font, colour and shadow as the dashboard sidebar. |

## Reminders added

- Dashboard banner: overdue follow-ups, follow-ups/interviews due today, interviews tomorrow (in-app only, no email).
- Pending follow-ups with a past date no longer vanish from the Calendar; they show an "Overdue" tag (also on the Follow-ups page).
- 6 new tests cover ordering, privacy, completed/old items and the overdue tag.

## New / stronger validation

- Deadline cannot be earlier than the application date (also enforced on partial updates).
- Login and register are rate limited (20/min per IP).
- Logged-in users are redirected away from `/login/` and `/register/`.
- Invalid filter values typed into the Applications page URL fall back to "no filter" instead of showing a mismatching UI.
- `SECURE_HSTS_SECONDS` with a non-number gives a clear configuration error.

## Duplicate / reused code removed

- Interview, follow-up and application list/detail views shared identical `get_queryset` code → one mixin per model.
- `validate_application` was copied in two serializers → `OwnApplicationMixin`.
- `validate_company_name` / `validate_job_role` / `_clean` never ran (DRF already rejects blank values) → removed.
- Filter parsing existed twice (`validate_application_filters` + `filter_applications`) → single `clean_application_filters()`.
- Status/platform/type option lists were hard-coded 6 times in HTML → generated from the model choices with a small `{% for %}` loop in `applications.html` (no extra template files).
- The applications modal lived in `base.html` on every page → moved into `applications.html`.
- Three near-identical delete handlers in `app.js` → `bindDelete()`.
- `login_required(login_url='/login/')` repeated 5× → `LOGIN_URL` setting.
- Dead code removed: unused `status_counts` / `username` context values, redundant `.distinct()` and `perform_update`, always-false `auth-page` body class, 44 unused CSS rules from the old layout (screenshots confirm pages look identical).

## Left unchanged on purpose

- Migrations `0001` + `0002` (create then delete `StatusHistory`) are kept: they are harmless and rewriting them would break databases that already ran them.
- The layered "redesign" section of `style.css` was kept; merging it would risk visual changes.
- Database models were not changed, so no new migration is needed and your existing `db.sqlite3` keeps working.

## Run

```powershell
pip install -r requirements.txt
python manage.py migrate
python manage.py test
python manage.py runserver
```
