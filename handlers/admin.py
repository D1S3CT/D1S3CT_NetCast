from aiogram import Router, F
from aiogram.types import Message
from core.config import ADMIN_IDS

router = Router()

# Фильтр проверяет, входит ли ID отправителя в список ADMIN_IDS
@router.message(F.from_user.id.in_(ADMIN_IDS), F.text == "/admin")
async def cmd_admin_panel(message: Message):
    await message.answer("🔑 Доступ разрешен. Добро пожаловать в админ-панель!")

# Хендлер для всех остальных, кто напишет /admin
@router.message(F.text == "/admin")
async def cmd_admin_denied(message: Message):
    await message.answer("⚠️ Ошибка доступа. Вы не являетесь администратором.")

# Тест проверки
# @router.message(F.text == "/admin")
# async def cmd_admin_debug(message: Message):
#     user_id = message.from_user.id
#     is_in_list = user_id in ADMIN_IDS
#
#     await message.answer(
#         f"Твой ID: `{user_id}`\n"
#         f"Список админов: `{ADMIN_IDS}`\n"
#         f"Результат проверки: **{'Нашел!' if is_in_list else 'Не нашел'}**",
#         parse_mode="Markdown"
#     )