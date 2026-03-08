from aiogram import Router, types, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery

from keyboards.client_kb import get_start_keyboard
from keyboards.inline import get_channels_keyboard  # Импортируем новую клавиатуру
from database.db import async_session, get_unique_channels  # Импортируем работу с БД

router = Router()


@router.message(CommandStart())
async def cmd_start(message: types.Message):
    welcome_text = (
        "**Добро пожаловать в рекламную сеть подкастов!**\n\n"
        "Я помогу вам выбрать подходящий канал для интеграции, "
        "ознакомиться с охватами и забронировать слот.\n\n"
        "Выберите действие ниже, чтобы продолжить:"
    )

    await message.answer(
        text=welcome_text,
        reply_markup=get_start_keyboard(),
        parse_mode="Markdown",
    )


@router.callback_query(F.data == "chose_channel")
async def show_channels(callback: types.CallbackQuery):
    async with async_session() as session:
        channels = await get_unique_channels(session)

    if not channels:
        await callback.answer("К сожалению, список каналов пуст.")
        return

    # Отвечаем на колбэк, чтобы убрать индикатор загрузки
    await callback.answer()

    # Редактируем текущее сообщение, заменяя его на список каналов
    await callback.message.edit_text(
        "Выберите интересующий вас канал:",
        reply_markup=get_channels_keyboard(channels)
    )

# Хендлер для обработки клика по Inline-кнопке канала
@router.callback_query(F.data.startswith("channel_"))
async def process_channel_selection(callback: CallbackQuery):
    # Достаем название канала из callback_data (например, из "channel_Подкаст" достаем "Подкаст")
    channel_name = callback.data.split("_")[1]

    # Отвечаем на callback, чтобы убрать "часики" в Telegram
    await callback.answer()

    # Меняем текст сообщения на выбор слотов (логику слотов напишем следующим шагом)
    await callback.message.edit_text(
        f"Вы выбрали канал: **{channel_name}**\n\n"
        "Сейчас я подтяну актуальные слоты и цены из таблицы...",
        parse_mode="Markdown"
    )