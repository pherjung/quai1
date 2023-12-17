#!/usr/bin/bash -x
echo "static"
python manage.py collectstatic -c
echo "make"
python manage.py makemigrations
echo "migrate"
python manage.py migrate
python manage.py loaddata routes.json vehicles.json depots.json
$COMMAND
