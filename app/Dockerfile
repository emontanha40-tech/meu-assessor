FROM python:3.14.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=America/Sao_Paulo

WORKDIR /app
COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir --require-hashes -r requirements.lock && pip check

COPY . .

CMD ["sh", "-c", "alembic upgrade head && uvicorn assessor.main:app --host 0.0.0.0 --port 8000"]
