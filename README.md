# quai1
Exchange easily days (shift or leaves) between colleagues.

## How-to
Download the project:
```
git clone https://github.com/pherjung/quai1
```
Generate two passwords for PostgreSQL and Django and save them in the files `pgsql_passsword` and `django_password`.
They should be saved on the same root as the docker-compose file.

Start the project:
```
docker-compose -f docker-compose.yml --env-file .env.dev up
```

On a production environment use `.env` file.

On the dev environment and once docker is up, open your favourite browser (Firefox of course) and access https://localhost to display the site.

To connect to the `django` container and execute the shell, execute following command:
```
docker container exec -it django python manage.py shell
```
