from aiogram import Router, types, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext

from keyboards.client_kb import get_start_keyboard
from keyboards.inline import (
    get_channels_keyboard,
    get_channel_detail_keyboard,
    get_slots_keyboard,
    get_slot_options_keyboard,
    get_after_order_keyboard
)
from database.db import async_session, get_unique_channels, get_slots_by_channel, get_slot_by_id
from database.models import AdOrder
from api.sync import export_order_to_sheets

router = Router()


class OrderSlot(StatesGroup):
    waiting_for_name = State()
    waiting_for_company = State()
    waiting_for_contact = State()
    waiting_for_comment = State()


# --- СТАРТ ---
@router.message(CommandStart())
async def cmd_start(message: Message):
    welcome_text = (
        "**Добро пожаловать в рекламную сеть подкастов!**\n\n"
        "Выберите действие ниже, чтобы продолжить:"
    )
    await message.answer(text=welcome_text, reply_markup=get_start_keyboard(), parse_mode="Markdown")


# --- ВЫБОР КАНАЛА ---
@router.callback_query(F.data == "chose_channel")
async def show_channels(callback: CallbackQuery):
    async with async_session() as session:
        channels = await get_unique_channels(session)
    await callback.answer()
    await callback.message.edit_text("Выберите интересующий вас канал:", reply_markup=get_channels_keyboard(channels))


# --- ОПИСАНИЕ КАНАЛА ---
@router.callback_query(F.data.startswith("channel_"))
async def process_channel_selection(callback: CallbackQuery):
    channel_name = callback.data.split("_")[1]
    if channel_name == "Подкаст":
        text = "🎙 **Подкаст Даниила Смирнова**\n🔗 [YouTube](https://www.youtube.com/@realdaniilsmirnov)\n\nНаш основной канал..."
    elif channel_name == "Натан":
        text = "**Авторский научпоп проект**\n🔗 [YouTube](https://www.youtube.com/@realsmirnoff)\n\nНаш авторский проект..."
    else:
        text = f"**Канал: {channel_name}**"

    await callback.message.edit_text(text=text, reply_markup=get_channel_detail_keyboard(channel_name),
                                     parse_mode="Markdown")


# --- СПИСОК ВЫПУСКОВ (ВЫНЕСЕНО ИЗ ФУНКЦИИ) ---
@router.callback_query(F.data.startswith("show_slots_"))
async def show_all_slots(callback: CallbackQuery):
    channel_name = callback.data.split("_")[2]
    async with async_session() as session:
        slots = await get_slots_by_channel(session, channel_name)

    await callback.answer()
    await callback.message.edit_text(
        f"Доступные даты для канала **{channel_name}**:",
        reply_markup=get_slots_keyboard(slots, channel_name),
        parse_mode="Markdown"
    )


# --- ДЕТАЛИ ВЫПУСКА + ВЫБОР СЛОТА (Занято/Свободно) ---
@router.callback_query(F.data.startswith("slot_info_"))
async def process_slot_info(callback: CallbackQuery):
    slot_id = int(callback.data.split("_")[2])
    async with async_session() as session:
        slot = await get_slot_by_id(session, slot_id)

    text = (
        f"🎙 **{slot.guest_name}**\n"
        f"Плановая дата: {slot.date_info}\n\n"
        "Ниже представлены доступные рекламные позиции:"
    )
    await callback.answer()
    # Используем клавиатуру со статусами Занято/Свободно
    await callback.message.edit_text(text=text, reply_markup=get_slot_options_keyboard(slot), parse_mode="Markdown")


# --- FSM: БРОНИРОВАНИЕ ---
@router.callback_query(F.data.startswith("book_"))
async def start_booking(callback: CallbackQuery, state: FSMContext):
    _, slot_type, slot_id = callback.data.split("_")
    await state.update_data(slot_id=slot_id, slot_type=slot_type)
    await state.set_state(OrderSlot.waiting_for_name)
    await callback.message.answer("Введите ваше Имя:")
    await callback.answer()


@router.message(OrderSlot.waiting_for_name)
async def process_name(message: Message, state: FSMContext):
    await state.update_data(user_name=message.text)
    await state.set_state(OrderSlot.waiting_for_company)
    await message.answer("Укажите вашу Компанию:")


@router.message(OrderSlot.waiting_for_company)
async def process_company(message: Message, state: FSMContext):
    await state.update_data(company=message.text)
    await state.set_state(OrderSlot.waiting_for_contact)
    await message.answer("Ваш контакт (Телефон или Telegram):")


@router.message(OrderSlot.waiting_for_contact)
async def process_contact(message: Message, state: FSMContext):
    await state.update_data(contact=message.text)
    await state.set_state(OrderSlot.waiting_for_comment)
    await message.answer("Добавьте комментарий (или напишите 'Нет'):")


@router.message(OrderSlot.waiting_for_comment)
async def process_final(message: Message, state: FSMContext):
    user_data = await state.get_data()
    comment = message.text if message.text.lower() != "нет" else "-"

    async with async_session() as session:
        slot = await get_slot_by_id(session, int(user_data['slot_id']))
        new_order = AdOrder(
            slot_id=slot.id,
            channel_name=slot.channel_name,
            guest_name=slot.guest_name,
            slot_type=user_data['slot_type'],
            user_name=user_data['user_name'],
            company=user_data['company'],
            contact=user_data['contact'],
            comment=comment
        )
        session.add(new_order)
        await session.commit()

    # Отправляем в Google Таблицу
    await export_order_to_sheets(new_order)

    # Сбрасываем состояние FSM
    await state.clear()

    # Отправляем сообщение с кнопкой возврата
    await message.answer(
        "✅ **Заявка принята!**\n\n"
        "Данные успешно переданы менеджеру. Мы свяжемся с вами для подтверждения бронирования.",
        reply_markup=get_after_order_keyboard(),  # Наша новая кнопка
        parse_mode="Markdown"
    )