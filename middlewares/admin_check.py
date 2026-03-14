from typing import Any, Awaitable, Callable, Dict
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message, CallbackQuery
from core.config import ADMIN_IDS


class AdminMiddleware(BaseMiddleware):
    async def __call__(
            self,
            handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
            event: TelegramObject,
            data: Dict[str, Any]
    ) -> Any:
        user = data.get("event_from_user")

        # Проверяем, есть ли ID пользователя в списке админов
        is_admin = user.id in ADMIN_IDS if user else False

        # Передаем статус админа дальше в хендлеры
        data["is_admin"] = is_admin

        return await handler(event, data)