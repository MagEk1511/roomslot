FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ROOMSLOT_DB=/data/roomslot.sqlite3

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --system roomslot \
    && useradd --system --gid roomslot roomslot \
    && install -d -o roomslot -g roomslot /data

COPY roomslot ./roomslot
USER roomslot
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "roomslot.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
