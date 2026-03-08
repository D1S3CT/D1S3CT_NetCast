import asyncio
import logging
from aiogram import Bot, Dispatcher
from core.config import BOT_TOKEN
from handlers import user_start

logging.basicConfig(level=logging.INFO)

async def main():
    #1. Инициализация
    bot = Bot(token=BOT_TOKEN)

    #2. Диспетчер
    dp = Dispatcher()

    #3. Роутеры
    dp.include_router(user_start.router)

    #Удаление остаточных вебхуков
    await bot.delete_webhook(drop_pending_updates=True)

    print('Бот запущен...')

    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print('Бот остановлен')

