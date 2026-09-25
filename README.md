# Library Space Finder

CS 3240 project A-15. Django app deployed on Heroku with Gunicorn and Heroku Postgres.

## Structure

```
libraryspacefinder/   Django project package
  settings.py         settings, driven by the environment variables below
  urls.py             URL routes, including the placeholder home page
  wsgi.py, asgi.py    server entry points
manage.py             Django management commands
requirements.txt      pinned dependencies
Procfile              Heroku web process (gunicorn libraryspacefinder.wsgi)
.python-version       Python version used by Heroku and CI
.github/workflows/    GitHub Actions CI
```

No Django apps yet; add them with `python manage.py startapp <name>` and register them in `INSTALLED_APPS`.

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

Then open http://127.0.0.1:8000/. Locally the app uses SQLite (`db.sqlite3`) and needs no environment variables. Name the environment `venv` so `.gitignore` keeps it out of the repo.

After installing a new package, run `pip freeze > requirements.txt` and commit the change so Heroku installs it too.

## Environment variables

| Variable | Local default | Heroku |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | insecure development key | set as a config var |
| `DEBUG` | `True` | `False` |
| `DATABASE_URL` | unset, falls back to SQLite | set by Heroku Postgres |

## Deployment

Heroku installs `requirements.txt`, runs `collectstatic` (WhiteNoise serves the collected files), and starts the `Procfile` web process. After a deploy that adds migrations, run `heroku run python manage.py migrate`.

## CI

GitHub Actions runs on every push to `main` and every pull request. It installs the requirements, runs Django's system checks, fails if a model change is missing its migration, and runs the test suite against Postgres to match Heroku. Before pushing, run `python manage.py makemigrations` and commit the generated migration files along with the model change.
