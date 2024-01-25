# quai1
Exchange easily days (shift or leaves) between colleagues.

## How-to
Download the project:
```
git clone https://github.com/pherjung/quai1
```
Generate passwords to get a working service and store them in separate files:
  * For PostgreSQL: `pgsql_password`;
  * For Django: `django_password`;
  * To send mail: `mail_password`.

They should be saved on the same root as the docker-compose file.
Save email addresses in the file /src/login/fixtures/mails.json.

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

## How-To access dev website from another machine
If you need to test the website on another machine, disable all stuff related to caddy in the docker-compose.yml file and add after the section `networks` for the container `django`:
```
ports
  - '8000:8000'
```

Set the IP Adress to `ALLOWED_HOSTS` in the file `.env.dev` and in the `settings.py` file comment everything related to SSL and Cookies.
