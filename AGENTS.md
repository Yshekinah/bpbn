# AGENTS.md

Guidance for AI coding agents (and humans) working on this repository.
Read this before making changes. Keep it up to date as the refactoring progresses.

## Project overview

**bpbn / Domainmanager** is a Django web app for running several *domains* (cities/game groups)
of a **World of Darkness: Vampire** LARP chronicle. Its core is a **character generator**
(clan-based creation with XP rules), extended by add-ons:

- XP tracking (earned / spent) and level-ups via a GM-approved shopping basket
- Boons between characters (two-sided acceptance + GM approval)
- Downtime actions with image uploads
- Secrets, visions and SchreckNet messages per character/domain
- Genealogy (sire tree) with a CSV import command
- News, players list, GM admin views

The code was written around 2016–2018 and was not maintained until the refactoring started in
December 2026. Goal 1 (dependencies) and the code part of goal 2 (security) are done.

## Refactoring goals (in priority order)

1. **Update dependencies**: Python 3.4/3.5 + Django 1.10 → current Python + newest Django (done: Python 3.12+, Django 6.1).
2. **Fix security problems**: see *Security* below (code fixes done; server-side steps open).
3. **Add new features**: only after 1 and 2 are done and covered by tests.

Work in small, reviewable steps. Each step should leave the app runnable and the tests passing.

## Current state

| Item | Value |
|------|-------|
| Python | 3.12+ (required by Django 6.1); originally 3.4 / 3.5 |
| Django | 6.1 (upgraded from 1.10.3) |
| Other deps | django-model-utils 5 (only imported by old migrations), django-tinymce 5 (bundled TinyMCE 7), django-lineage 0.2, Pillow, coverage (see `requirements.txt`) |
| DB | SQLite `db.sqlite3`, ignored by git (older copies are still in git history) |
| Frontend | Server-rendered Django templates, Bootstrap 3, jQuery 3.1, Parsley, JIT (genealogy tree) vendored in `domainmanager/static/`; TinyMCE 7 comes from django-tinymce |
| Hosting | PythonAnywhere (`maunzinator.pythonanywhere.com`); still runs the old Django 1.10 code until it is redeployed (steps in `README.md`, *Upgrading the PythonAnywhere instance*) |
| Tests | `tests/test_pages.py` (smoke test: main pages render), `test_security.py` (security regressions), `test_characterization.py` (character creation, XP, shopping, boons as they behave today), `test_xp_rules.py` (XP, level limits and purchases enforced on the server), `test_admin.py` (admin pages and their domain filter for a GM), `test_regressions.py` (bugs from the December 2026 audit, routes), `test_views.py` (views no other file reaches), `test_models.py` (stored choice values), `test_genealogy.py`, `test_settings.py`. `python manage.py check` is clean |

## Repository layout

```
bpbn/                         Django project: settings.py, urls.py, wsgi.py
domainmanager/                The only app
  models.py        (~680 loc) All models: Person, Domain, Character, Clan, Property, CharacterProperty,
                              CharacterCreation, CharacterShopping, Boon, Xpearned/Xpspent, Action,
                              Downtime, Secret, Vision, SchreckNet, News, Genealogy, ...
  views.py         (~620 loc) Function-based views, player area + GM "ADMINAREA" section
  urls.py                     path() routes, namespace "domainmanager", mounted at /domainmanager/
  admin.py         (~630 loc) Django admin config (GMs maintain master data here); OwnDomainAdmin limits staff to their domain
  forms.py                    ModelForms
  logic/characterTools.py     Character creation, XP calculation, property helpers
  logic/adminTools.py         Domain lookup, ownership check
  templatetags/customTags.py  Inclusion tags (loaded as "customTags/<name>.html")
  templates/domainmanager/    Pages, forms/, customTags/
  static/                     CSS/JS/fonts/images (vendored libraries)
                              static/img/logos/: unused by pages on purpose: original logos a GM uploads in the admin
                              for a new domain (uploads are per domain, only Budapest has master data). Keep them
  fixtures/dump.json          2016 test data used by tests (adjusted to current models, placeholder users;
                              has no CharacterCreation rows, tests create them)
  tests/                      see *Tests* in the table above
  management/commands/importGenealogy.py
  migrations/                 0001–0170, do not edit (see below)
  upload/                     MEDIA_ROOT; master-data logos are tracked, player uploads (action/, character/) are not
compile.bat, dump.cmd         Windows helpers (migrate / dump the fixture); they run from their own folder
```

## Domain concepts

- **Person**: 1:1 with Django `User`; belongs to a **Domain**. Each user needs a Person to use the app.
- **Domain**: a game location, with a `gm` and a `substitute` (both Persons) and feature toggles
  (`schrecknetmessages`, `visions`).
- **Character**: owned by a player (`player` → Person, whose primary key is the User id) in a Domain;
  has a **Clan**.
- **Property / PropertyType / ClanProperty / CharacterProperty**: attributes, abilities, disciplines,
  rituals, etc. with values; clans define which properties are in-clan or initial.
- **CharacterCreation**: tracks the in-progress creation state ("advanced level up", quick edit,
  finish flag).
- **CharacterShopping**: purchase requests (XP spend) awaiting GM approval.
- **Genealogy**: the sire tree. Entries **without a character are NPCs, shown in every domain**; an entry linked
  to a player character (added by a GM in the admin) shows only in that character's domain. `Genealogy.domain` is ignored.
- **Boon**: favour owed between a *master* and a *slave* character; approved by both sides via
  hashed links, then by the GM.
- Status fields use nested `models.IntegerChoices` classes named `STATUS` (e.g. `Boon.STATUS.waiting`);
  templates show the text with `get_<field>_display`. Keep the stored integers stable (`ChoicesTest` pins them).
  `django-model-utils` stays installed because migrations 0063–0092 import `model_utils.fields.StatusField`.

## Running locally

```bash
python -m venv venv && venv\Scripts\activate   # Python 3.12+
pip install -r requirements.txt
python manage.py migrate
python manage.py loaddata dump.json      # optional sample data, only into an EMPTY database
python manage.py createsuperuser
DJANGO_DEBUG=1 python manage.py runserver   # http://127.0.0.1:8000/domainmanager/ (PowerShell: $env:DJANGO_DEBUG="1")
python manage.py test domainmanager
coverage run manage.py test domainmanager && coverage report
```

`dump.json` contains users with ids 1–8; loading it into a database with real users overwrites them.
To work with real data, copy a backup of the live database to `db.sqlite3` and run `migrate` on the copy.
`*.sqlite3` files are ignored by git and must never be committed.

**Gotcha:** inclusion tags load templates as `customTags/<name>.html`, which resolves only through
the `BASE_DIR`-relative `TEMPLATES['DIRS']` in `bpbn/settings.py`.

**Migrations on a fresh database:** `0025_auto_20160525_2157` was changed (with approval) so that all
migrations run on an empty SQLite database with current Django. Existing databases are unaffected.

## Security

Fixed in the code (December 2026, each with a regression test in `domainmanager/tests/`):
`SECRET_KEY`/`DEBUG` from the environment, secure cookies + HSTS, ownership checks on all player
views (404 otherwise), GM approvals limited to the GM's domain, POST + CSRF for every state-changing
action (`postTo()` / `data-post` in `base.html`), validated hashes and answers, purchases decided
only once, approval hashes from `secrets`, rich text shown only through the `sanitize` filter (nh3),
no `{% autoescape off %}`, patched jQuery/Bootstrap/Underscore, no third-party script hosts.
Downtime uploads accept only document/image types (no HTML/SVG). A domain's GM/substitute and the events
and properties that XP history points to are `PROTECT`ed against deletion.

**Rules for new code**
- Views on a character: `@hasCharacter` or `checkOwnsCharacter()`; GM actions: `getObjectInGmDomain()`.
- Admin classes: subclass `OwnDomainAdmin` and set `domain_lookup` / `domain_choices` / `staff_choices`, so staff
  see and choose only their own domain.
- Anything that changes data: `@require_POST`; trigger it with `postTo(url)` or `<a ... data-post>`.
- TinyMCE/HTML fields: render with `|sanitize`, never `|safe` or `autoescape off`. Values inside
  inline JavaScript: `|escapejs`.
- New `FileField`s for player uploads: a `FileExtensionValidator` allow-list. Links that history or a whole
  domain depends on: `on_delete=PROTECT`, not `CASCADE`.
- Game rules (XP cost, level limits, what may be bought) are checked in the view on POST, not only in the template
  that hides a button. Anything that charges XP changes the value only if it is still the one read
  (`filter(pk=..., value=old).update(...)` inside `transaction.atomic()`), so a double-click charges once.

**Still open**
- **Rotate the leaked secrets on the server:** the old `SECRET_KEY` and a PostgreSQL password
  (`52.59.228.47`) are in git history. Production needs a new `DJANGO_SECRET_KEY` (see `README.md`).
- Git **history** still contains personal data: `db.sqlite3`, `backup.sqlite3`, `db - Kopie.sqlite3`,
  `export.sql`, `accounts.xlsx` and player uploads. Only a history rewrite (e.g. `git filter-repo` +
  force-push) removes them. Ask before doing this.
- GM pages require `is_staff` + same domain, not `Domain.gm`/`substitute`: the live data has staff
  users who are neither. Decide whether staff = GM.
- Player uploads (`upload/*/action/`, `upload/*/character/`) are public under `/upload/` to anyone
  who knows the file name.

## Conventions for the refactoring

- **One concern per change.** Don't mix dependency upgrades, security fixes and features in one commit/PR.
- **Tests first** for behaviour you touch: there are almost no tests, so add characterization tests
  (especially for `logic/characterTools.py` XP rules and character creation) before refactoring them.
- **Future Django upgrades:** run `migrate` on a copy of the live database and the tests, and fix
  deprecation warnings (`python -Wd manage.py test`) before raising the pinned version.
- **Migrations:** never edit applied migrations (the one approved exception is `0025`, see above).
  If squashing or resetting is considered, ask first; production data on PythonAnywhere must survive.
  Test new migrations on a copy of the live database and on an empty one (`manage.py test` does the latter).
- **Git workflow:** the main branch is `master`. Work on a short-lived branch, commit one concern per
  commit, and fast-forward `master` to it after the user's OK; push only when asked.
- **Data compatibility:** keep integer choice values and table names stable unless a migration
  explicitly converts the data.
- Keep the app server-rendered unless a change in architecture is explicitly agreed.
- Don't commit secrets, `db.sqlite3`, uploads or IDE files; extend `.gitignore` instead.
- Don't add new hard-coded absolute paths; use `BASE_DIR` / settings / command arguments.
- Code and comments in English (a few existing comments are German).
- Ask before destructive operations (deleting data, rewriting git history, removing features).

## Agent tooling and related projects

Tools, rule sets and projects used by agents during this refactoring. Add one entry per project:
what it is, where it lives, and how it is used here.

| Project | Location | Purpose / how it is used in bpbn |
|---------|----------|----------------------------------|
| ponytail | https://github.com/DietrichGebert/ponytail (MIT) | Agent rule set / plugin: "write less code". Before writing new code, check whether existing code, the Python stdlib or **Django built-ins** already solve it. Never cut validation, error handling or security; add a small test for non-trivial logic. Useful commands: `/ponytail-review` (current diff), `/ponytail-audit` (whole repo), `/ponytail-debt` (collects `shortcut:` comments). |

**Installing ponytail** (per developer machine, not committed to this repo):

- Claude Code: `/plugin marketplace add DietrichGebert/ponytail`, then `/plugin install ponytail@ponytail`
- Codex: `codex plugin marketplace add DietrichGebert/ponytail`, then `codex plugin add ponytail@ponytail`
- Other agents: install `skills/ponytail/SKILL.md` as a skill. Ponytail also ships its own `AGENTS.md`;
  do **not** overwrite this file with it. If needed, paste its rules into a section of this file instead.
- Only install from `DietrichGebert/ponytail` on GitHub or `@dietrichgebert/ponytail` on npm.

**How ponytail fits the refactoring rules above:** security fixes and tests from this file always
take precedence over "less code". Prefer Django features (`path()`, `LoginRequiredMixin`/decorators,
`get_object_or_404`, model `choices`/`TextChoices`/`IntegerChoices`, forms validation) over custom
helpers and third-party packages.

## Roadmap / progress

Track the refactoring here (check off as done).

- [x] Make template paths and helper scripts location-independent
- [x] Untrack `db.sqlite3`, `.pyc`, `.idea/`, uploads; extend `.gitignore`
- [ ] Decide whether to rewrite git history to remove personal data (see *Security*)
- [ ] Redeploy PythonAnywhere with Python 3.12+ (back up `db.sqlite3` and `upload/` first)
- [x] Move secrets/DEBUG to environment variables (rotating the key on the server is still open)
- [x] Check `fixtures/dump.json` for personal data (December 2026: none; users are placeholders without names,
      e-mail or passwords, persons only have nicknames like `a_budapest` and 2016 dates, the rest is test text)
- [x] Characterization tests for character creation, XP, boons, shopping (`tests/test_characterization.py`)
- [ ] Decide on odd behaviour the characterization tests pin down: without advanced creation `finished`
      is never saved as True; a boon's master can resolve it before slave/GM accepted
- [x] Upgrade Python + Django (Python 3.12+, Django 6.1)
- [x] Update remaining dependencies (model-utils, tinymce, Pillow; unused grappelli, pytz, psycopg2, virtualenv removed)
- [x] Fix IDOR/access-control issues
- [x] Convert state-changing GETs to POST
- [x] Sanitize rich text, remove `autoescape off`
- [x] Update vendored frontend libraries with known CVEs; unused ones (`jit-yc.js`, `excanvas.js`, unused JIT CSS) deleted
- [x] `players` view crashes for non-staff users (`User.objects.filter(domain=...)`: User has no domain)
- [x] Routes: `re_path()` → `path()` (the unanchored patterns, e.g. `characterbasket/...`, are fixed)
- [x] Genealogy from the database (`views.genealogyTree` via `json_script`); the 2016 snapshot, `genealogy2`/`genealogy_bak`,
      GoJS, lodash/list-to-tree and the `cleanup` export are deleted
- [ ] `Genealogy.domain` is unused now (the domain comes from the character); drop it with a migration?
- [ ] New features: _TBD_
