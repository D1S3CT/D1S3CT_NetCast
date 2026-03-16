import os
from pathlib import Path
from dotenv import load_dotenv

# Путь до корня проекта
BASE_DIR = Path(__file__).resolve().parent.parent
env_path = BASE_DIR / '.env'

# Загрузка переменных
load_dotenv(dotenv_path=env_path)

# Основные токены
BOT_TOKEN = os.getenv("BOT_TOKEN")
SPREADSHEET_ID = os.getenv("SPREADSHEET_ID")
GOOGLE_CREDS = os.getenv("GOOGLE_CREDS")

# Сборка DATABASE_URL из запчастей
DB_USER = os.getenv("DB_USER")
DB_PASS = os.getenv("DB_PASS")
DB_NAME = os.getenv("DB_NAME")
DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = os.getenv("DB_PORT", "5432")

DATABASE_URL = f"postgresql+asyncpg://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
DB_URL = DATABASE_URL

ADMIN_IDS = [int(admin_id.strip()) for admin_id in os.getenv("ADMIN_IDS", "").split(",") if admin_id.strip()]
MANAGER_URL = os.getenv("MANAGER_URL")

# Проверка критических данных
if not BOT_TOKEN:
    exit('Ошибка: BOT_TOKEN не найден в файле .env')
if not DB_USER or not DB_PASS:
    exit('Ошибка: Данные базы данных (DB_USER/DB_PASS) не найдены в .env')