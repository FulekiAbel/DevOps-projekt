FROM python:3.11.18-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN python -m pip install --no-cache-dir --upgrade \
    pip==26.2.0 \
    setuptools==84.1.0 \
    wheel==0.46.3 \
    jaraco.context==6.1.0 \
    && pip install --no-cache-dir -r requirements.txt \
    && python -m pip uninstall --yes pip setuptools wheel jaraco.context
COPY . .
RUN python manage.py collectstatic --noinput
USER 10001
EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2"]

