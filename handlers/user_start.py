from aiogram import Router, types
from aiogram.filters import CommandStart
from keyboards.client_kb import get_start_keyboard

router = Router()

@router.message(CommandStart())
async def cmd_start(message: types.Message):

    welcome_text = (
        "**Добро пожаловать в рекламную сеть подкастов!**\n\n"
        "Я помогу вам выбрать подходящий канал для интеграции, "
        "ознакомиться с охватами и забронировать слот.\n\n"
        "Выберите действие ниже, чтобы продолжить"
    )

    await message.answer(
        text=welcome_text,
        reply_markup=get_start_keyboard(),
        parse_mode="Markdown",
    )