#!/usr/bin/bash -x
echo "static"
python manage.py collectstatic
echo "make"
python manage.py makemigration
echo "migrate"
python manage.py migrate
python manage.py loaddata routes.json vehicles.json depots.json
