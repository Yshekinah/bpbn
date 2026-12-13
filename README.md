# Domainmanager for Bpbn and friends

A Django web application for running a *Vampire*-style live-action roleplaying (LARP) chronicle.
Game masters (GMs) manage their **domain** (e.g. Budapest), and players manage their **characters**:
character sheets, XP, purchases, downtime actions, boons, secrets, visions and SchreckNet messages.

## Features

**For players**
- Create characters with clan-based properties. In domains with *advanced character creation*, the
  starting points (attributes, abilities, disciplines, backgrounds, influences, secrets) are spent
  step by step on the character sheet; then the player marks the character finished
- Track earned and spent XP; level up properties (disciplines, rituals, ...) directly on the sheet
  (up to the domain's level limit) or buy them via a shopping basket that the GM approves
- Submit and edit downtime actions until the downtime ends (uploads: PDF, Word, ODT, text, JPEG, PNG);
  every character gets an action for each open downtime of its domain
- Create boons between characters and confirm or decline boons owed to you; the GM approves them too
- Read the secrets, visions and SchreckNet messages your character knows (each can be switched off
  per domain; visions and SchreckNet need a level above 0)
- The start page shows the news of every domain you have characters in and a calendar of all events,
  coloured by domain

**For game masters** (staff users; the *Admin Menu* in the navigation bar)
- Approve or reject boons and purchase requests from players of their own domain (a purchase is
  approved only if the character still has enough XP)
- Lists of players and characters and the vampire genealogy (sire tree: NPCs in every domain,
  player characters only in their own domain). Staff see the characters and players of all domains;
  the genealogy always shows the user's own domain.
  These pages are linked only in the Admin Menu; other users can open them by URL and see their own domain
- Maintain all master data (clans, properties, sects, ranks, events, news, ...) in the Django admin;
  staff users see and choose only their own domain there

## Tech stack

| Component | Version |
|-----------|---------|
| Python    | 3.12+ |
| Django    | 6.1 |
| Database  | SQLite (`db.sqlite3`, default); PostgreSQL is possible (add `psycopg[binary]`) |
| Rich text | `django-tinymce` (bundled TinyMCE 7 editor for HTML fields in the admin) |
| Rich text output | `nh3` (sanitizes HTML before it is shown) |
| Frontend  | Bootstrap 3, jQuery 3, Parsley (form validation), JIT (genealogy tree), all vendored in `static/` |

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
  admin.py                 Django admin registrations (OwnDomainAdmin limits staff to their domain)
  logic/                   Helpers: characterTools.py (XP, properties, creation), adminTools.py (domain/permission lookups)
  templatetags/customTags.py  Inclusion tags used by the templates
  templates/domainmanager/ Page templates, forms/ and customTags/ partials
  static/                  CSS, JS, fonts, images (vendored libraries)
                           img/logos/: original clan/sect/rank/age logos, not used by any page; templates
                           for the logos a GM uploads in the admin when setting up a new domain
  fixtures/dump.json       Made-up test data used by the tests and for seeding a database
  tests/                   Tests: pages, security, character creation, XP rules, views, admin, genealogy, regressions
  management/commands/importGenealogy.py  Import/delete of the genealogy from CSV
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

# Switch on debug mode for local development; without it (or a secret key) manage.py refuses
# to start, see "Configuration"
$env:DJANGO_DEBUG = "1"        # PowerShell; bash: export DJANGO_DEBUG=1

# 3. Create / update the database schema
python manage.py migrate

# 4. (Optional) Load the sample data, only into an EMPTY database (it overwrites users 1-8)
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

### Paths

The template `DIRS` in [bpbn/settings.py](bpbn/settings.py) are relative to `BASE_DIR`, so the app
runs from any checkout. The helper scripts `compile.bat` and `dump.cmd` switch to their own folder
and set `DJANGO_DEBUG=1`.

## Common tasks

| Task | Command |
|------|---------|
| Run tests | `python manage.py test domainmanager` |
| Test coverage | `coverage run manage.py test domainmanager && coverage report` |
| Create migrations after model changes | `python manage.py makemigrations && python manage.py migrate` |
| Dump app data to the fixture | `python manage.py dumpdata domainmanager -a -o domainmanager/fixtures/dump.json --indent 3` (only from a database with made-up data: the file is in git; the command leaves out the users the fixture needs) |
| Import genealogy from CSV | `python manage.py importGenealogy import --file genealogy.csv [--domain 1]` (all lines or none; `--domain`: the domain whose clans the CSV names) |
| Delete genealogy | `python manage.py importGenealogy delete` |

The genealogy CSV is `;`-separated with the columns
`ID; Name; Sire; Generation at embrace; Current generation; Clan`.

## Configuration

Secrets and the debug mode come from environment variables, never from `settings.py`:

| Variable | Meaning |
|----------|---------|
| `DJANGO_SECRET_KEY` | Required in production. Generate one with `python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"` |
| `DJANGO_DEBUG` | `1` switches debug mode on (local development only). Unset = off. |

Without `DJANGO_SECRET_KEY` and without `DJANGO_DEBUG=1`, the app refuses to start.
Locally, `DJANGO_DEBUG=1` is enough (a fixed development key is used); `manage.py test` needs neither.
With debug off, session and CSRF cookies are HTTPS-only and HSTS is sent.

## Deployment

The live instance runs on PythonAnywhere (`maunzinator.pythonanywhere.com`, see `ALLOWED_HOSTS`).

1. **New secret key:** the old `SECRET_KEY` was committed to git and is public. Generate a new one
   (command above) and set it in the WSGI file on the *Web* tab, above the Django import:
   `os.environ['DJANGO_SECRET_KEY'] = '...'`. Also add `export DJANGO_SECRET_KEY='...'` to the
   virtualenv's `bin/postactivate`, so `manage.py` works in the console. Changing the key logs all
   users out once.
2. **Static files and uploads:** with debug off, Django no longer serves them. Run
   `python manage.py collectstatic`, then add two mappings under *Static files* on the *Web* tab:
   `/static/` → `<project>/staticfiles` and `/upload/` → `<project>/domainmanager/upload`.
3. **HTTPS:** switch on *Force HTTPS* on the *Web* tab.
4. **Old PostgreSQL password:** a password for a PostgreSQL server (`52.59.228.47`) was also in git.
   If that server still exists, change the password there.

### Upgrading the PythonAnywhere instance from the Django 1.10 version

1. Back up `db.sqlite3` and `domainmanager/upload/` (git no longer tracks the database and the
   player uploads in `upload/*/action/` and `upload/*/character/`; a `git pull` removes the
   previously tracked copies from the server's working tree).
2. Pull the new code, then restore the backed-up files.
3. Create a new virtualenv with Python 3.12 or 3.13 and run `pip install -r requirements.txt`.
4. On the *Web* tab, set the Python version to the same version and point *Virtualenv* to the new one.
5. Do steps 1–3 of *Deployment* above (secret key, static files, HTTPS).
6. Run `python manage.py migrate`, then reload the web app.

## Settings worth knowing

- Language `en-gb`, time zone `Europe/Vienna`
- `LOGIN_URL = /admin/login/` – the admin login page is the login for the whole app
- Uploads go to `domainmanager/upload/` and are served under `/upload/` by Django while `DEBUG` is on,
  in production by the PythonAnywhere static file mapping. Anyone who knows a file name can download it
