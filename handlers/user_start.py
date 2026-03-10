from aiogram import Router, types, F
from aiogram.filters import CommandStart
from keyboards.client_kb import get_start_keyboard
from keyboards.inline import get_channels_keyboard
from database.db import async_session, get_unique_channels
from keyboards.inline import get_channel_detail_keyboard, get_slot_detail_keyboard, get_slots_keyboard
from aiogram.types import CallbackQuery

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

    await callback.answer()

    await callback.message.edit_text(
        "Выберите интересующий вас канал:",
        reply_markup=get_channels_keyboard(channels)
    )


@router.callback_query(F.data.startswith("channel_"))
async def process_channel_selection(callback: CallbackQuery):
    channel_name = callback.data.split("_")[1]

    if channel_name == "Подкаст":
        text = (
            " **Подкаст Даниила Смирнова**\n"
            "🔗 [youtube.com/@realdaniilsmirnov](https://www.youtube.com/@realdaniilsmirnov)\n\n"
            "Наш основной канал, где мы общаемся с учеными, политиками, предпринимателями, "
            "общественными деятелями и другими людьми, меняющими настоящее.\n\n"
            f"**Метрики:**\n"
        )
    elif channel_name == "Натан":
        text = (
            " **Авторский научпоп проект (Смирнов)**\n"
            "🔗 [youtube.com/@realsmirnoff](https://www.youtube.com/@realsmirnoff)\n\n"
            "Наш авторский проект, в рамках которого мы простым языком рассказываем о "
            "фундаментальных экономических, политических, общественных явлениях и людях, "
            "меняющих настоящее.\n\n"
            f"**Метрики:**\n"
        )
    else:
        text = f" **Канал: {channel_name}**\n\nИнформации по данному каналу пока нет."

    await callback.message.edit_text(
        text=text,
        reply_markup=get_channel_detail_keyboard(channel_name),
        parse_mode="Markdown",
        disable_web_page_preview=False
    )

    # 1. Список всех выпусков (кнопки)
    @router.callback_query(F.data.startswith("show_slots_"))
    async def show_all_slots(callback: CallbackQuery):
        channel_name = callback.data.split("_")[2]

        async with async_session() as session:
            from database.db import get_slots_by_channel
            slots = await get_slots_by_channel(session, channel_name)

        if not slots:
            await callback.answer("Слотов пока нет.")
            return

        await callback.answer()
        await callback.message.edit_text(
            f"Доступные даты для канала **{channel_name}**:",
            reply_markup=get_slots_keyboard(slots, channel_name),
            parse_mode="Markdown"
        )

    # 2. Карточка конкретного выпуска
    @router.callback_query(F.data.startswith("slot_info_"))
    async def process_slot_info(callback: CallbackQuery):
        slot_id = int(callback.data.split("_")[2])

        async with async_session() as session:
            from database.db import get_slot_by_id
            slot = await get_slot_by_id(session, slot_id)

        if not slot:
            await callback.answer("Ошибка: выпуск не найден.")
            return

        text = (
            f"**Информация о выпуске**\n\n"
            f"**Гость/Тема:** {slot.guest_name}\n"
            f"**Плановая дата:** {slot.date_info}\n"
            f"**Канал:** {slot.channel_name}\n\n"
            "Выберите этот выпуск, чтобы обсудить размещение с менеджером."
        )

        await callback.answer()
        await callback.message.edit_text(
            text=text,
            reply_markup=get_slot_detail_keyboard(slot.channel_name),
            parse_mode="Markdown"
        )

