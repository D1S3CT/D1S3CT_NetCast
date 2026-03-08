import os
from pathlib import Path
from dotenv import load_dotenv

#Путь до корня проекта
BASE_DIR = Path(__file__).resolve().parent.parent
env_path = BASE_DIR / '.env'

#Загрузка переменных из проекта
load_dotenv(dotenv_path=env_path)

#Вытаскиваю токен
BOT_TOKEN = os.getenv("BOT_TOKEN")
DB_URL = os.getenv("DB_URL")

# Настройки Google
SPREADSHEET_ID = "1m78mDMmKHh2AZXijI9_tq4HukC17Fvc-i8RO82lkZuo"
GOOGLE_CREDS = "service_account.json"

#Проверка
if not BOT_TOKEN:
    exit('Ошибка, BOT_TOKEN не найден в файле .env')