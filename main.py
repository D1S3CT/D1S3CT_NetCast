import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from core.config import BOT_TOKEN
from database.db import init_db, async_session
from handlers import user_start
from handlers.admin import router as admin_router
from api.sync import sync_sheets_to_db
from middlewares.admin_check import AdminMiddleware

logging.basicConfig(level=logging.INFO)

async def main():

    # Инициализация БД
    print('Проверка БД...')
    await init_db()

    # Инициализация Бота
    bot = Bot(token=BOT_TOKEN)

    # Диспетчер с хранилищем состояний
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)
    dp.update.outer_middleware(AdminMiddleware())

    # Роутеры
    dp.include_router(admin_router)
    dp.include_router(user_start.router)

    # Создаем фоновую задачу для синхронизации, чтобы она не блокировала работу бота
    async def periodic_sync():
        while True:
            print('--- Запуск плановой синхронизации ---')
            async with async_session() as session:
                try:
                    await sync_sheets_to_db(session)
                    print('--- Синхронизация завершена успешно ---')
                except Exception as e:
                    print(f'❌ Ошибка в цикле синхронизации: {e}')

            # Ждем 10 минут перед следующим обновлением
            # Это полностью решит проблему с ошибкой 429
            await asyncio.sleep(600)

            # Запускаем фоновую задачу

    asyncio.create_task(periodic_sync())

    # Запуск polling (основной цикл бота)
    await dp.start_polling(bot)

    # Удаление остаточных вебхуков
    await bot.delete_webhook(drop_pending_updates=True)

    print('--- Бот запущен ---')

    try:
        await dp.start_polling(bot)
    finally:
        # Важно закрывать сессию бота корректно
        await bot.session.close()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print('Бот остановлен')