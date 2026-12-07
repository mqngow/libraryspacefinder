# Library Space Finder

CS 3240 project A-15. Django app deployed on Heroku with Gunicorn and Heroku Postgres.

Live site: https://uva-library-space-finder-a15-2607b44d349b.herokuapp.com

## Structure

```
libraryspacefinder/   Django project package
  settings.py         settings, driven by the environment variables below
  urls.py             URL routes
  wsgi.py, asgi.py    server entry points
accounts/             profile page, karma rewards, and auth/role tests
announcements/        announcements administrators post for every visitor
messaging/            direct messages, group threads, and spam reports
spaces/               library spaces, live LibCal availability, closures, and condition reports
studygroups/          course-based study groups, sessions, partners, and invitations
static/               shared CSS and JavaScript assets
templates/            shared base layout, home page, and allauth templates
scripts/              smoke_test.py, run against a running site
manage.py             Django management commands
requirements.txt      pinned dependencies
Procfile              Heroku release (migrate) and web (gunicorn) processes
.python-version       Python version used by Heroku and CI
.github/workflows/    GitHub Actions CI and the live smoke test
```

Add new apps with `python manage.py startapp <name>` and register them in `INSTALLED_APPS`.

## Local setup

Requires Python 3.12 or newer (Django 6.1). Heroku and CI run the version in `.python-version`.

```
git clone https://github.com/uva-cs3240-f26/project-a-15.git
cd project-a-15
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Then open http://127.0.0.1:8000/. Locally the app uses SQLite (`db.sqlite3`) and runs without any environment variables; signing in with Google needs the two Google variables below. Name the environment `venv` so `.gitignore` keeps it out of the repo.

After installing a new package, run `pip freeze > requirements.txt` and commit the change so Heroku installs it too.

## Environment variables

| Variable | Local default | Heroku |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | insecure development key | set as a config var |
| `DEBUG` | `True` | `False` |
| `DATABASE_URL` | unset, falls back to SQLite | set by Heroku Postgres |
| `GOOGLE_CLIENT_ID` | unset, Google login cannot complete | set as a config var |
| `GOOGLE_CLIENT_SECRET` | unset, Google login cannot complete | set as a config var |

## Amazon S3 storage

Uploaded images (profile pictures and condition report photos) are saved locally under `media/` during development and stored privately on Amazon S3 (region `us-east-2`) in production via `django-storages` and `boto3`. Files are served using temporary SigV4 signed URLs so buckets stay private. Static CSS and JavaScript files in `static/` continue to be served by WhiteNoise.

Setting `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_STORAGE_BUCKET_NAME`, and `AWS_S3_REGION_NAME` enables S3 automatically; on Heroku, missing any of these raises a startup error so uploads never fall back to ephemeral dyno storage. Never commit AWS keys to the repository.

## Tests

```
python manage.py test
```

The suite lives in `accounts/tests/`, `announcements/tests/`, `libraryspacefinder/tests/`, `messaging/tests/`, `spaces/tests/`, and `studygroups/tests/`. It covers Google login and logout, profiles and karma rewards, role permissions, spaces and live availability scraping, closures, condition reports, messaging and moderation reports, study groups and sessions, announcements, and S3 storage configuration. The sign-in tests run the real login flow and mock only Google's token response.

## Announcements

Administrators post announcements from `/admin/` under Announcements. Published ones appear at the top of the home page, the login page and the spaces pages, for signed-in and logged-out visitors alike. Untick Published to take one down.

## Deployment

Heroku installs `requirements.txt`, runs `collectstatic` (WhiteNoise serves the collected files), runs the `Procfile` release command (`python manage.py migrate`), and starts the web process. Migrations apply on every deploy.

After a deploy, smoke test the live site:

```
python scripts/smoke_test.py https://uva-library-space-finder-a15-2607b44d349b.herokuapp.com
```

It checks that the home, login and admin pages load, the profile requires login, static files are served, debug pages are off, and the Google login redirect carries the configured client ID and an https callback URL.

## CI

GitHub Actions runs two jobs on every push to `main` and every pull request. `test` installs the requirements, runs Django's system checks, fails if a model change is missing its migration, and runs the test suite against Postgres to match Heroku. `deploy-check` repeats what a Heroku deploy does under production settings (`check --deploy`, which fails on any warning, `collectstatic`, the release migration, then gunicorn) and runs the smoke test against the booted app. With `DEBUG` off the app redirects http to https and sends cookies over https only; the gunicorn step sets `DJANGO_ALLOW_HTTP=1` so the smoke test can reach it over plain http. Before pushing, run `python manage.py makemigrations` and commit the generated migration files along with the model change.

A second workflow, Live smoke test, runs the same smoke test against the live site each time Heroku reports a successful deploy. It can also be started by hand from the Actions tab.
