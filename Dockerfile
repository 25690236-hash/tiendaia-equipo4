FROM python:3.12-slim

ARG SERVICIO
WORKDIR /app

COPY ${SERVICIO}/requirements.txt .
RUN pip install --no-cache-dir --default-timeout=120 --retries 10 -r requirements.txt

COPY comun/ ./
COPY ${SERVICIO}/ ./

RUN useradd --create-home app && mkdir -p /modelos /data && chown app /modelos /data

USER app
EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]