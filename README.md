# Запустить все сервисы
docker-compose up -d --build

# Применить миграции
docker-compose exec web uv run python manage.py migrate

# Создать суперпользователя
docker-compose exec web uv run python manage.py createsuperuser

# Синхронизировать мероприятия
docker-compose exec web uv run python manage.py sync_events --all

# Запуск всех тестов
docker-compose exec web uv run python manage.py test