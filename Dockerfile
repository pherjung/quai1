FROM python:3.10

ENV PYTHONUNBUFFERED 1
RUN apt-get update \
  && apt-get install -y --no-install-recommends \
    postgresql-client \
  && rm -rf /var/lib/apt/lists/*

WORKDIR /srv
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install --no-cache-dir ipython
COPY ./src/ .

EXPOSE 8000
CMD ["python", "manage.py", "collectstatic"]
cmd ["python", "manage.py", "makemigration"]
cmd ["python", "manage.py", "migrate"]
cmd ["python", "manage.py", "loaddata", "routes.json", "vehicles.json", "depots.json"]
