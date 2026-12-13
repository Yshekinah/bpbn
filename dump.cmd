@echo off
REM Write the app data of db.sqlite3 into the test fixture, which is tracked by git.
REM Only run this on a database with made-up data: never on a copy of the live database.
REM The fixture also needs placeholder users for its persons; dumpdata domainmanager leaves them out.
cd /d "%~dp0"
set DJANGO_DEBUG=1
python manage.py dumpdata domainmanager -a -o domainmanager\fixtures\dump.json --indent 3
