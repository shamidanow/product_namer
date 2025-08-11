from openai import OpenAI
import os

def load_env(env_path=".env"):
    """Загружает переменные окружения из файла .env"""
    if not os.path.exists(env_path):
        return
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)

load_env()
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
OPENAI_BASE_URL = os.environ.get("OPENAI_BASE_URL", "https://api.proxyapi.ru/openai/v1")

openai_client = OpenAI(
    api_key=OPENAI_API_KEY,
    base_url=OPENAI_BASE_URL,
)

def get_openai_response(
    user_message: str,
    system_prompt: str = (
        "Ты креативный маркетолог и помощник бэкенд-сервиса. "
        "Твоя задача — по краткому описанию продукта предлагать 5 вариантов названия. "
        "Отвечай строго в формате JSON без префиксов и пояснений. "
        "Схема ответа: это JSON-массив из ровно 5 объектов, каждый объект имеет поля 'name' и 'reason' (оба — строки). "
        "Пиши по-русски. Не добавляй других полей, не используй markdown, не добавляй комментарии."
    ),
) -> str:
    """Отправляет запрос к OpenAI API и получает ответ.

    Аргументы:
        user_message (str): Основной запрос/контент для обработки
        system_prompt (str): Системный промпт, определяющий роль и задачу модели.
            По умолчанию — промпт для генерации 5 названий в JSON-формате.

    Возвращает:
        str: Ответ модели или сообщение об ошибке
    """
    try:
        if not user_message:
            raise ValueError("Сообщение пользователя не может быть пустым")
            
        response = openai_client.chat.completions.create(
            model="gpt-4",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            temperature=0.7,
        )
        content = response.choices[0].message.content
        return content if content is not None else "Извините, не удалось получить ответ."
    except Exception as e:
        return f"Извините, произошла ошибка при обработке запроса: {str(e)}"