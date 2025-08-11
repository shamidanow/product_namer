FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Системные зависимости (по минимуму)
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*

# Установка зависимостей
COPY requirements.txt /app/requirements.txt
RUN python -m pip install --upgrade pip && \
    pip install -r requirements.txt

# Копируем исходники
COPY . /app

# Создаём непривилегированного пользователя
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 5000

# Ожидаем, что секреты/ключи будут проброшены через переменные окружения
# OPENAI_API_KEY, FLASK_SECRET_KEY, (опционально) OPENAI_BASE_URL

# Запуск продакшн-сервера
CMD ["gunicorn", "--chdir", "/app", "agent:app", "--bind=0.0.0.0:5000", "--workers=2", "--threads=4", "--timeout=60"]


