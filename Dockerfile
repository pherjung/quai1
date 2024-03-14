FROM python:3.10

ENV PYTHONUNBUFFERED 1
RUN apt-get update \
  && apt-get install -y --no-install-recommends \
    postgresql-client locales \
  && rm -rf /var/lib/apt/lists/*
RUN sed -i 's/# fr_CH.UTF/fr_CH.UTF/g' /etc/locale.gen
RUN sed -i 's/# de_CH.UTF/de_CH.UTF/g' /etc/locale.gen
RUN sed -i 's/# it_CH.UTF/it_CH.UTF/g' /etc/locale.gen
RUN locale-gen

WORKDIR /srv
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install --no-cache-dir ipython
COPY ./src/ .
RUN chmod +x ./startup.sh
