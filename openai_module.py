from __future__ import annotations

import json
import logging
from typing import Dict, List

import requests
from bs4 import BeautifulSoup  # type: ignore[import-untyped]
from tenacity import RetryError, retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from openai_template import get_openai_response


class ExtractionError(Exception):
    pass


@retry(
    reraise=True,
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=6),
    retry=retry_if_exception_type((requests.RequestException,)),
)
def _download_html(url: str) -> str:
    response = requests.get(url, timeout=20)
    response.raise_for_status()
    return response.text


def extract_description_from_url(url: str) -> str:
    html = _download_html(url)

    soup = BeautifulSoup(html, "html.parser")

    # Пробуем типовые селекторы, где чаще всего находится описание
    candidates = []
    # Мета-описание страницы
    meta_desc = soup.find("meta", attrs={"name": "description"}) or soup.find(
        "meta", attrs={"property": "og:description"}
    )
    if meta_desc and meta_desc.get("content"):
        candidates.append(meta_desc.get("content", ""))

    # Основные блоки контента
    article = soup.find("article")
    if article:
        candidates.append(article.get_text(" ", strip=True))
    main = soup.find("main")
    if main:
        candidates.append(main.get_text(" ", strip=True))

    # Запасной вариант: собрать весь текст из абзацев
    paragraphs = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
    text_concat = " ".join(paragraphs)
    if text_concat:
        candidates.append(text_concat)

    description = max(candidates, key=len, default="").strip()
    if not description:
        raise ExtractionError("Не удалось извлечь описание со страницы")

    # Ограничиваем размер текста, чтобы запрос к модели оставался компактным
    return description[:3000]


@retry(
    reraise=True,
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    retry=retry_if_exception_type(Exception),
)
def _call_llm(prompt: str) -> str:
    return get_openai_response(prompt)


def generate_product_names(description: str) -> List[Dict[str, str]]:
    user_message = (
        "Описание продукта: \n" + description + "\n\n" +
        "Сформируй JSON-массив из 5 объектов { 'name': string, 'reason': string }."
    )

    try:
        raw = _call_llm(user_message)
    except RetryError as exc:  # type: ignore[no-redef]
        logging.exception("LLM call failed after retries: %s", exc)
        raise

    # Пытаемся надёжно распарсить JSON-ответ
    cleaned = raw.strip()
    # Убираем Markdown-ограждения, если модель их добавила (```json ... ``` или просто ``` ... ```)
    if cleaned.startswith("```") and cleaned.endswith("```"):
        # Удаляем первую и последнюю строки с ограждениями
        lines = cleaned.splitlines()
        if len(lines) >= 2:
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        # Пробуем найти первый символ [ и последний ] и распарсить подмассив
        start = cleaned.find("[")
        end = cleaned.rfind("]")
        if start != -1 and end != -1 and end > start:
            data = json.loads(cleaned[start : end + 1])
        else:
            raise

    if not isinstance(data, list):
        raise ValueError("Ожидается JSON-массив с вариантами названий")

    result: List[Dict[str, str]] = []
    for item in data[:5]:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name", "")).strip()
        reason = str(item.get("reason", "")).strip()
        if name:
            result.append({"name": name, "reason": reason})

    # Гарантируем ровно 5 вариантов (дополняем при нехватке)
    while len(result) < 5:
        result.append({"name": f"Вариант {len(result)+1}", "reason": "Резервное заполнение из-за ошибок парсинга."})

    return result[:5]


