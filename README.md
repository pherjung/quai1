# quai1
Bourse d'échange de journées de travail

## How to install
Requirements:
```
* python3
* pip
* postgresql
* docker
* docker-compose
```

Download project:
```
git clone https://github.com/pherjung/quai1
```

### Set up virtual environment:
```
python3 -m venv env
source env/bin/activate
```

### Install dependencies
```
pip install -r requirements.txt
```

### Migrate Database
```
docker-compose -f db.yml up
cd src
python3 manage.py makemigrations
python3 manage.py migrate
```

### Create all depots
```
python3 manage.py loaddata depots.json
```

### Run server
```
python3 manage.py runserver
```
