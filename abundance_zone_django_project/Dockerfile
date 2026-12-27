FROM python:3.13-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
	PYTHONUNBUFFERED=1 \
	PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
	&& apt-get install -y --no-install-recommends \
		libffi8 \
		libgdk-pixbuf-2.0-0 \
		libharfbuzz-subset0 \
		libpango-1.0-0 \
		libpq5 \
		shared-mime-info \
	&& rm -rf /var/lib/apt/lists/*

COPY requirements/production.txt requirements/base.txt ./requirements/
RUN python -m pip install --upgrade pip \
	&& python -m pip install -r requirements/production.txt

FROM runtime AS test

COPY requirements/development.txt ./requirements/
RUN python -m pip install -r requirements/development.txt
COPY . .
CMD ["pytest", "-q"]

FROM runtime AS production

COPY . .
RUN python manage.py collectstatic --noinput \
	&& groupadd --system --gid 10001 app \
	&& useradd --system --uid 10001 --gid app --home-dir /app app \
	&& mkdir -p /app/media \
	&& chown -R app:app /app/staticfiles /app/media

USER 10001:10001
EXPOSE 8000

CMD ["sh", "-c", "exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers ${WEB_CONCURRENCY:-3} --timeout 60 --access-logfile - --error-logfile -"]
