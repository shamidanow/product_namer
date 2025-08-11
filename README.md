### Продукт-Неймер (Flask)

Минимальное веб‑приложение на Flask без JS/AJAX. Принимает URL статьи, извлекает описание, просит LLM предложить 5 названий и показывает результат. Есть аутентификация на SQLite, регистрация отключена (используется учётная запись по умолчанию из .env).

#### Быстрый старт
1) Python 3.10+.
2) Установите зависимости:
```
pip install -r requirements.txt
```
3) Создайте `.env` по образцу `envExample` и заполните ключи.
4) Запуск:
```
python agent.py
```

#### Docker
Сборка и запуск локально:
```
docker build -t product-namer:local .
docker run --rm -p 5000:5000 \
  -e OPENAI_API_KEY=... \
  -e FLASK_SECRET_KEY=... \
  -e DEFAULT_USER_EMAIL=admin@example.com \
  -e DEFAULT_USER_PASSWORD=strong_password \
  product-namer:local
```

Публикация в Docker Hub:
```
docker build -t your-dockerhub-username/product-namer:latest .
docker login
docker push your-dockerhub-username/product-namer:latest
```

Docker Compose:
```
docker compose up --build
```

#### Переменные окружения
- `OPENAI_API_KEY` — ключ к OpenAI API
- `OPENAI_BASE_URL` — базовый URL API (по умолчанию `https://api.proxyapi.ru/openai/v1`)
- `FLASK_SECRET_KEY` — секрет Flask (обязательно в проде)
- `DEFAULT_USER_EMAIL` — email пользователя по умолчанию (опционально, для авто‑создания)
- `DEFAULT_USER_PASSWORD` — пароль пользователя по умолчанию (опционально, для авто‑создания)

#### Использование
- Откройте `http://127.0.0.1:5000/`
- Войдите, используя учётные данные из `.env` (`DEFAULT_USER_EMAIL` / `DEFAULT_USER_PASSWORD`)
- Вставьте URL статьи и получите 5 вариантов


