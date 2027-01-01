FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/

# Required env components (provide via compose env_file / environment; never bake secrets in):
#   DATABASE_URL              e.g. postgresql+psycopg://photoindex:<pw>@db:5432/photoindex
#   REDIS_URL                 e.g. redis://redis:6379/0
#   NEXTCLOUD_URL             e.g. https://cloud.example.com (strict HTTPS verified)
#   NEXTCLOUD_USER            Nextcloud username
#   NEXTCLOUD_APP_PASSWORD    dedicated READ-ONLY Nextcloud app password
#   PHOTOINDEX_APP_KEY_PATH   path of K1 app key on the private config volume (default below)
#   PHOTOINDEX_TICKET_TTL     unlock ticket TTL seconds (default 30)
#   PHOTOINDEX_UNLOCK_RPM     unlock rate limit per minute (default 5)
ENV PYTHONPATH=/app/src \
    PHOTOINDEX_APP_KEY_PATH=/run/photoindex/app.key \
    PHOTOINDEX_TICKET_TTL=30 \
    PHOTOINDEX_UNLOCK_RPM=5

EXPOSE 8000
CMD ["uvicorn", "photoindex.app.main:app", "--host", "127.0.0.1", "--port", "8000"]
