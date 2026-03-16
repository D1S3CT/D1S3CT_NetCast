# 🎙️ NetCast Telegram Bot

Система автоматизации рекламных размещений для сети подкастов. Проект синхронизирует данные из Google Таблиц с базой данных PostgreSQL и предоставляет пользователям удобный интерфейс в Telegram для бронирования слотов.

## 🛠 Технологии

- **Python 3.11** / **Aiogram 3.x**
- **PostgreSQL 15** (в Docker)
- **SQLAlchemy 2.0** (ORM)
- **Docker & Docker Compose**

---

## 🚀 Быстрый старт (через Docker)

Самый быстрый способ запустить проект — использовать Docker. Вам не нужно устанавливать Python или базу данных локально.

### 1. Подготовка файлов

Убедитесь, что в корне проекта созданы следующие файлы:

- `.env` — настройки бота и базы (см. ниже).
- `google_creds.json` — сервисный ключ Google API.

### 2. Запуск

Выполните команду в терминале:

Bash

`docker-compose up -d --build`

*Бот автоматически создаст таблицы в базе данных и запустит процесс синхронизации.*

### 3. Просмотр логов

Если нужно проверить работу бота или увидеть ошибки:

Bash

`docker-compose logs -f bot`

---

## 📂 Конфигурация (.env)

Для корректной работы системы (как в Docker, так и при локальном запуске) создайте файл .env в корне проекта. Ниже приведен пример с фиктивными данными:

Фрагмент кода

```
# --- Telegram Bot ---
# Получить у @BotFather
BOT_TOKEN=1234567890:ABCdefGHIjklMNOpqrsTUVwxyZ_12345

# --- Database (PostgreSQL) ---
# Эти данные используются Docker для создания базы и ботом для подключения.
# Не используйте 'localhost' для DB_HOST внутри Docker, используйте 'db'.
DB_USER=admin
DB_PASS=my_secure_password_2026
DB_NAME=netcast_bot
DB_HOST=db
DB_PORT=5432

# --- Google API ---
# ID берется из URL вашей таблицы: docs.google.com/spreadsheets/d/[ID_ТАБЛИЦЫ]/edit
SPREADSHEET_ID=1m78mDMmKHh2AZXijI9_tq4HukC17Fvc-i8RO82lkZuo

# Путь к JSON-файлу с ключами (относительно корня проекта)
GOOGLE_CREDS=core/service_account.json

#Админы являются ID аккаунта в телеграм, можно добавить новый или заменить в любой момент
ADMIN_IDS=123456789,987654321
```

---

## 📊 Структура проекта

- `api/sync.py` — логика импорта данных из Google Sheets в БД.
- `database/models.py` — реляционные модели (Channels -> Issues -> Slots).
- `handlers/user_start.py` — логика взаимодействия с пользователем и FSM.
- `keyboards/` — интерактивные меню с проверкой занятости слотов.

---

## 🛡 Настройка Google Sheets API

1. Консоль разработчика: Зайдите на Google Cloud Console.
2. Проект: Создайте проект "NetCast Sync".
3. Активация API: В разделе "APIs & Services" > "Library" включите Google Sheets API и Google Drive API.

4. Сервисный аккаунт:
   - Перейдите в "Credentials" > "Create Credentials" > "Service Account".
   - После создания нажмите на него, выберите вкладку Keys -> Add Key -> Create new key (JSON).
5. Файл ключа: Сохраните его как core/service_account.json (проверьте, чтобы имя совпадало с .env).
6. Доступ к таблице: Скопируйте client_email из JSON-файла и добавьте его в настройках "Поделиться" вашей Google Таблицы с правами "Редактор".

---

## 👥 Командная работа

- **База данных**: Хранится в Docker Volume `postgres_data`, поэтому данные не пропадут при перезагрузке контейнеров.
- **Обновление кода**: После внесения изменений в Python-файлы используйте `docker-compose up -d --build` для пересборки образа.