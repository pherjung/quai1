#!/usr/bin/bash
echo "static"
python manage.py collectstatic --noinput
echo "make migrations"
python manage.py makemigrations --noinput
echo "migrate"
python manage.py migrate
echo "load"
python manage.py loaddata routes.json vehicles.json depots.json
echo "start"
python manage.py runserver 0.0.0.0:8000
