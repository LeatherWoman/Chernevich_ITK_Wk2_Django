FROM python:3.11-slim

WORKDIR /app

# Установка системных зависимостей
RUN apt-get update && apt-get install -y \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Установка uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Копируем файлы зависимостей
COPY pyproject.toml uv.lock ./

# Устанавливаем зависимости в виртуальное окружение
RUN uv sync --frozen

# Копируем исходный код
COPY . .

# Проверяем где находится Python в venv и используем uv run
CMD ["sh", "-c", "uv run python manage.py wait_for_db && uv run python manage.py migrate && uv run python manage.py runserver 0.0.0.0:8000"]