import os
from dotenv import load_dotenv

# Загружаем переменные из .env файла
# Файл должен быть в кодировке UTF-8
load_dotenv()

# API Token для Chutes
CHUTES_API_TOKEN = os.getenv('CHUTES_API_TOKEN', '')

# Telegram Bot Token
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '')

# URL для Chutes API (можно переопределить через переменную окружения)
CHUTES_API_URL = os.getenv('CHUTES_API_URL', 'https://api.chutes.ai/v1/chat/completions')

