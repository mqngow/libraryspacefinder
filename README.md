# Library Space Finder

CS 3240 project A-15. Django app deployed on Heroku with Gunicorn and Heroku Postgres.

Live site: https://uva-library-space-finder-a15-2607b44d349b.herokuapp.com

## Structure

```
libraryspacefinder/   Django project package
  settings.py         settings, driven by the environment variables below
  urls.py             URL routes
  wsgi.py, asgi.py    server entry points
accounts/             profile page, plus the tests for login, logout, profile and roles
templates/            project-wide templates (home page)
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

## Amazon S3 Storage (Sprint 4)

Library Space Finder uses **Amazon S3** to store uploaded images and documents permanently instead of relying on Heroku's temporary filesystem.

### Configuration

- **S3 Region:** `us-east-2` (Ohio)
- **Storage:** `django-storages` and `boto3`
- **IAM:** Dedicated user with limited upload, read, and delete permissions
- **Security:** Private bucket with signed URLs for file retrieval

### Required Heroku Config Vars

| Variable | Purpose |
|---|---|
| `AWS_ACCESS_KEY_ID` | AWS authentication |
| `AWS_SECRET_ACCESS_KEY` | AWS authentication |
| `AWS_STORAGE_BUCKET_NAME` | S3 bucket name |
| `AWS_S3_REGION_NAME` | AWS region |

### Storage Behavior

- **Local development:** Files stored locally.
- **Heroku production:** Uploaded files stored in S3 under `media/`.
- **Static files:** WhiteNoise continues serving CSS and JavaScript.
- **GitHub Actions:** Uses simplified static storage during CI tests.

### Testing

S3 integration was successfully tested through the Heroku Django shell:

- Upload (`PutObject`) — Passed
- Retrieve (`GetObject`) — Passed
- Delete (`DeleteObject`) — Passed

The CI configuration was also updated, and all 60 Django tests passed locally. GitHub Actions checks and Heroku deployment succeeded.

**Security:** AWS credentials are stored in Heroku Config Vars and must never be committed to GitHub. Student-facing upload features require separate file validation and authorization checks.

## Tests

```
python manage.py test
```

The suite lives in `accounts/tests/` and covers Google login and logout, the profile page, role display and admin permissions. It needs no Google credentials: the sign-in tests run the real login flow and fake only Google's token response.

## Deployment

Heroku installs `requirements.txt`, runs `collectstatic` (WhiteNoise serves the collected files), runs the `Procfile` release command (`python manage.py migrate`), and starts the web process. Migrations apply on every deploy.

After a deploy, smoke test the live site:

```
python scripts/smoke_test.py https://uva-library-space-finder-a15-2607b44d349b.herokuapp.com
```

It checks that the home, login and admin pages load, the profile requires login, static files are served, and the Google login redirect carries the configured client ID and an https callback URL.

## CI

GitHub Actions runs two jobs on every push to `main` and every pull request. `test` installs the requirements, runs Django's system checks, fails if a model change is missing its migration, and runs the test suite against Postgres to match Heroku. `deploy-check` repeats what a Heroku deploy does under production settings (`check --deploy`, `collectstatic`, the release migration, then gunicorn) and runs the smoke test against the booted app. Before pushing, run `python manage.py makemigrations` and commit the generated migration files along with the model change.

A second workflow, Live smoke test, runs the same smoke test against the live site each time Heroku reports a successful deploy. It can also be started by hand from the Actions tab.
