# Domainmanager for Bpbn and friends

A Django web application for running a *Vampire*-style live-action roleplaying (LARP) chronicle.
Game masters (GMs) manage their **domain** (e.g. Budapest), and players manage their **characters**:
character sheets, XP, purchases, downtime actions, boons, secrets, visions and SchreckNet messages.

## Features

**For players**
- Create characters (guided character creation with clan-based properties) and view character sheets
- Track earned and spent XP; level up properties (disciplines, rituals, ...) via a shopping basket
- Submit and edit downtime actions (with image uploads)
- Create boons between characters and confirm or decline boons owed to you
- Read the secrets, visions and SchreckNet messages your character knows
- Browse the domain's characters, players and the vampire genealogy (sire tree)

**For game masters** (`/domainmanager/adminboons`, `/domainmanager/adminbasket`)
- Approve or reject boons and purchase requests from players
- Maintain all master data (clans, properties, sects, ranks, events, news, ...) in the Django admin

## Tech stack

| Component | Version |
|-----------|---------|
| Python    | 3.12+ |
| Django    | 6.1 |
| Database  | SQLite (`db.sqlite3`, default); PostgreSQL is possible (add `psycopg[binary]`) |
| Rich text | `django-tinymce` (bundled TinyMCE 7 editor for HTML fields in the admin) |
| Frontend  | Bootstrap, jQuery, Parsley (form validation), JIT/GoJS (genealogy tree) |

See [requirements.txt](requirements.txt) for the full list.

> **Note:** Django 6.1 requires **Python 3.12 or newer**. Older interpreters cannot install
> the pinned packages.

## Project layout

```
bpbn/                      Django project (settings, root URLs, WSGI)
domainmanager/             The application
  models.py                Data model (Person, Domain, Character, Clan, Property, Boon, Xp*, ...)
  views.py                 All views (player area + GM admin area)
  urls.py                  URL routes, mounted under /domainmanager/
  forms.py                 Model forms for character creation, boons, actions, shopping
  admin.py                 Django admin registrations
  logic/                   Helpers: characterTools.py (XP, properties, creation), adminTools.py (domain/permission lookups)
  templatetags/customTags.py  Inclusion tags used by the templates
  templates/domainmanager/ Page templates, forms/ and customTags/ partials
  static/                  CSS, JS, fonts, images (vendored libraries)
  fixtures/dump.json       Data dump used by the tests and for seeding a database
  management/commands/importGenealogy.py  Import/cleanup of the genealogy from CSV
  upload/                  MEDIA_ROOT for user uploads
compile.bat / dump.cmd     Windows helper scripts (migrate / dump fixtures)
```

## Getting started

```bash
# 1. Create and activate a virtualenv with Python 3.12+
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux/macOS

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create / update the database schema
python manage.py migrate

# 4. (Optional) Load the sample data
python manage.py loaddata dump.json

# 5. Create an admin account
python manage.py createsuperuser

# 6. Run the development server
python manage.py runserver
```

Then open:
- http://127.0.0.1:8000/domainmanager/ – the application
- http://127.0.0.1:8000/admin/ – the Django admin (also used as the login page)

A user needs a **Person** record (created in the admin) linked to their Django user and a
**Domain** before they can use the application. The GM views require the Django **staff** flag
(`is_staff`) and show data for the domain of the logged-in user's Person.

### ⚠️ Hard-coded paths

The template `DIRS` in [bpbn/settings.py](bpbn/settings.py) are relative to `BASE_DIR`, so the app
runs from any checkout. `compile.bat`, `dump.cmd` and `importGenealogy.py` still contain hard-coded
`D:\Stuff\...` paths.

## Common tasks

| Task | Command |
|------|---------|
| Run tests | `python manage.py test domainmanager` |
| Test coverage | `coverage run manage.py test domainmanager && coverage report` |
| Create migrations after model changes | `python manage.py makemigrations && python manage.py migrate` |
| Dump app data to the fixture | `python manage.py dumpdata domainmanager -a -o domainmanager/fixtures/dump.json --indent 3` |
| Import genealogy from CSV | `python manage.py importGenealogy import` |
| Clean up / delete genealogy | `python manage.py importGenealogy cleanup` / `... delete` |

The genealogy CSV is `;`-separated with the columns
`ID; Name; Sire; Generation at embrace; Current generation; Clan`.

## Deployment

The live instance runs on PythonAnywhere (`maunzinator.pythonanywhere.com`, see `ALLOWED_HOSTS`).
Before deploying anywhere public:

- set `DEBUG = False`
- move `SECRET_KEY` (and any database credentials) out of `settings.py`, e.g. into environment variables
- configure `STATIC_ROOT` and run `python manage.py collectstatic`
- add your host to `ALLOWED_HOSTS`

### Upgrading the PythonAnywhere instance from the Django 1.10 version

1. Back up `db.sqlite3` and `domainmanager/upload/` (git no longer tracks the database and the
   player uploads in `upload/*/action/` and `upload/*/character/`; a `git pull` removes the
   previously tracked copies from the server's working tree).
2. Pull the new code, then restore the backed-up files.
3. Create a new virtualenv with Python 3.12 or 3.13 and run `pip install -r requirements.txt`.
4. On the *Web* tab, set the Python version to the same version and point *Virtualenv* to the new one.
5. Run `python manage.py migrate` and `python manage.py collectstatic` (if `STATIC_ROOT` is set),
   then reload the web app.

## Settings worth knowing

- Language `en-gb`, time zone `Europe/Vienna`, date input format `dd.mm.yyyy`
- `LOGIN_URL = /admin/login/` – the admin login page is the login for the whole app
- Uploads go to `domainmanager/upload/` and are served under `/upload/` while `DEBUG` is on
