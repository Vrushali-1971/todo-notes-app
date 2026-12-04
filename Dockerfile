# Stage 1: Build stage
FROM python:3.12-slim AS builder

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# Stage 2: Runtime stage

FROM python:3.12-slim

WORKDIR /app

COPY --from=builder /install /usr/local

RUN adduser --disabled-password devopsuser

COPY --chown=devopsuser:devopsuser . .

USER devopsuser

EXPOSE 5000

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "app:app"]
