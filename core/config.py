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
DB_URL = os.getenv("DATABASE_URL")

# Настройки Google
SPREADSHEET_ID = os.getenv("SPREADSHEET_ID")
GOOGLE_CREDS = os.getenv("GOOGLE_CREDS")

#Проверка
if not BOT_TOKEN:
    exit('Ошибка, BOT_TOKEN не найден в файле .env')