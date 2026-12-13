@echo off
REM Create and apply migrations for the local development database (db.sqlite3 next to this file).
cd /d "%~dp0"
set DJANGO_DEBUG=1
python manage.py makemigrations
python manage.py migrate
pause
