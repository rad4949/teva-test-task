FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MPLCONFIGDIR=/tmp/matplotlib

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY dec_report/ dec_report/
COPY main.py .

# Звіт зберігається в /app/output — змонтуйте сюди папку хоста
VOLUME ["/app/output"]

ENTRYPOINT ["python", "main.py"]
