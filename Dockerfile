FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

RUN useradd --create-home --uid 10001 pulseorder
WORKDIR /app
COPY app/server.py /app/server.py

USER 10001:10001
EXPOSE 8080
CMD ["python3", "/app/server.py"]
