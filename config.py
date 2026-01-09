"""
Конфигурация бота.
Загружает переменные окружения и настройки из файлов.
"""
import os
import json
from pathlib import Path
from dotenv import load_dotenv

# Загружаем переменные окружения из .env
load_dotenv()

# Путь к файлу с промптами
PROMPTS_FILE = Path(__file__).parent / "prompts.json"

# Загружаем промпты из JSON
def load_prompts():
    """Загружает промпты из prompts.json."""
    try:
        with open(PROMPTS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise FileNotFoundError(f"Файл {PROMPTS_FILE} не найден!")
    except json.JSONDecodeError:
        raise ValueError(f"Ошибка парсинга JSON в файле {PROMPTS_FILE}")

# Конфигурация OpenAI
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_BASE_URL = "https://api.proxyapi.ru/openai/v1"
OPENAI_MODEL = "gpt-4.1"

# Конфигурация Telegram
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# Настройки памяти
MAX_MESSAGES_IN_MEMORY = 5  # Количество последних сообщений для контекста

# Проверка наличия обязательных переменных
if not OPENAI_API_KEY:
    raise ValueError("OPENAI_API_KEY не установлен в .env файле!")
if not TELEGRAM_BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN не установлен в .env файле!")
