from aiogram import Router, types, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.utils.keyboard import InlineKeyboardBuilder

from keyboards.client_kb import get_start_keyboard
from keyboards.inline import (
    get_channels_keyboard,
    get_channel_detail_keyboard,
    get_slots_keyboard,
    get_slot_options_keyboard,
    get_after_order_keyboard
)
from database.db import async_session, get_unique_channels, get_slots_by_channel, get_slot_by_id
from api.sync import export_order_to_sheets

from states.user_states import OrderSlot

router = Router()

# --- СТАРТ (без изменений) ---
@router.message(CommandStart())
async def cmd_start(message: Message):
    welcome_text = (
        "**Добро пожаловать в рекламную сеть подкастов!**\n\n"
        "Выберите действие ниже, чтобы продолжить:"
    )
    await message.answer(text=welcome_text, reply_markup=get_start_keyboard(), parse_mode="Markdown")


# --- ВЫБОР КАНАЛА ---
@router.callback_query(F.data == "chose_channel")
async def show_channels(callback: CallbackQuery, builder=None):
    async with async_session() as session:
        from sqlalchemy import select
        from database.models import Channel

        stmt = (
            select(Channel)
            .where(Channel.is_active.is_not(False))
            .order_by(Channel.sort_index.asc())
        )
        result = await session.execute(stmt)
        channels = result.scalars().all()

        # ЛОГ ДЛЯ ТЕБЯ (посмотришь в консоль докера)
        print(f"DEBUG: Найдено активных каналов: {len(channels)}")

        channel_names = [ch.name for ch in channels]

    if not channels:
        # Создаем клавиатуру с одной кнопкой возврата в ГЛАВНОЕ МЕНЮ
        builder = InlineKeyboardBuilder()
        builder.button(text="⬅️ В главное меню", callback_data="back_to_main")

        # Используем try-except на случай, если пользователь нажмет кнопку дважды
        try:
            return await callback.message.edit_text(
                "😔 К сожалению, сейчас нет доступных каналов для бронирования.",
                reply_markup=builder.as_markup()
            )
        except Exception:
            return await callback.answer()

    await callback.message.edit_text(
        "Выберите интересующий вас канал:",
        reply_markup=get_channels_keyboard(channel_names)
    )

@router.callback_query(F.data == "back_to_main")
async def process_back_to_main(callback: CallbackQuery):
    welcome_text = (
        "**Добро пожаловать в рекламную сеть подкастов!**\n\n"
        "Выберите действие ниже, чтобы продолжить:"
    )
    await callback.message.edit_text(
        text=welcome_text,
        reply_markup=get_start_keyboard(),
        parse_mode="Markdown"
    )


# --- ОПИСАНИЕ КАНАЛА (без изменений) ---
@router.callback_query(F.data.startswith("channel_"))
async def process_channel_selection(callback: CallbackQuery):
    channel_name = callback.data.split("_")[1]

    async with async_session() as session:
        from sqlalchemy import select
        from database.models import Channel

        # Ищем канал в БД по имени
        stmt = select(Channel).where(Channel.name == channel_name)
        result = await session.execute(stmt)
        channel_obj = result.scalar_one_or_none()

    if not channel_obj or not channel_obj.is_active:
        return await callback.answer("⚠️ Этот канал временно недоступен для бронирования.", show_alert=True)

    # --- ЛОГИКА ВЫБОРА ТЕКСТА ---
    if channel_obj and channel_obj.description:
        text = channel_obj.description
    else:
        if channel_name == "Подкаст":
            text = ("🎙 **Подкаст Даниила Смирнова**\n🔗 [YouTube](https://www.youtube.com/@realdaniilsmirnov)\n\n"
                    "наш основной канал, где мы общаемся с учеными, политиками, предпринимателями, общественными деятелями, и другими людьми, меняющими настоящее.")
        elif channel_name == "Натан":
            text = ("**Авторский научпоп проект**\n🔗 [YouTube](https://www.youtube.com/@realsmirnoff)\n\n"
                    "наш авторский проект, в рамках которого мы простым языком рассказываем о фундаментальных экономических, политических, общественных явлениях и людях, меняющих настоящее.")
        else:
            text = f"**Канал: {channel_name}**"

    await callback.message.edit_text(
        text=text,
        reply_markup=get_channel_detail_keyboard(channel_name),
        parse_mode="Markdown"
    )


# --- СПИСОК ВЫПУСКОВ (теперь работает с моделью Issue) ---
@router.callback_query(F.data.startswith("show_slots_"))
async def show_all_slots(callback: CallbackQuery):
    channel_name = callback.data.split("_")[2]

    async with async_session() as session:
        from sqlalchemy import select
        from database.models import Issue, Channel

        # Ищем канал, чтобы получить его ID
        ch_stmt = select(Channel).where(Channel.name == channel_name)
        channel_res = await session.execute(ch_stmt)
        channel_obj = channel_res.scalar_one_or_none()

        if not channel_obj:
            return await callback.answer("Канал не найден")

        # Получаем выпуски, отсортированные по дате
        issue_stmt = (
            select(Issue)
            .where(Issue.channel_id == channel_obj.id)
            .order_by(Issue.planned_date.asc())  # Сортировка по дате
        )
        issue_res = await session.execute(issue_stmt)
        issues = issue_res.scalars().all()

    await callback.answer()
    await callback.message.edit_text(
        f"Доступные даты для канала **{channel_name}**:",
        reply_markup=get_slots_keyboard(issues, channel_name),
        parse_mode="Markdown"
    )


# --- ДЕТАЛИ ВЫПУСКА ---

@router.callback_query(F.data.startswith("slot_info_"))
async def process_slot_info(callback: CallbackQuery, state: FSMContext, is_admin: bool = False):
    issue_id = int(callback.data.split("_")[2])

    async with async_session() as session:
        from sqlalchemy.orm import joinedload
        from database.models import Issue
        from sqlalchemy import select

        # Загружаем выпуск со всеми связями
        result = await session.execute(
            select(Issue)
            .where(Issue.id == issue_id)
            .options(
                joinedload(Issue.slot_associations),
                joinedload(Issue.channel)
            )
        )
        issue = result.unique().scalar_one_or_none()

    if not issue:
        return await callback.answer("⚠️ Выпуск не найден или был удален.", show_alert=True)

    channel_name = issue.channel.name

    # ПРОВЕРКА: Не включен ли принудительный режим клиента у админа?
    fsm_data = await state.get_data()
    is_client_view = fsm_data.get("force_client_view", False)

    # Логика разделения интерфейса
    if is_admin and not is_client_view:
        # --- РЕЖИМ АДМИНИСТРАТОРА ---
        text = (
            f"⚙️ **Редактор цен: {issue.title}**\n"
            f"Канал: {channel_name}\n\n"
            "Нажмите на слот, чтобы изменить его стоимость:"
        )
        from keyboards.admin_inline import get_admin_slot_edit_keyboard
        reply_markup = get_admin_slot_edit_keyboard(issue)
    else:
        # --- РЕЖИМ КЛИЕНТА (или просмотр админом) ---
        text = (
            f"🎙 **{issue.title}**\n"
            f"📅 Дата: {issue.planned_date}\n"
            f"📈 Гарант: {issue.view_guarantee}\n\n"
            "Доступные рекламные позиции:"
        )
        # Здесь мы используем твою обычную клавиатуру для заказов
        reply_markup = get_slot_options_keyboard(issue, channel_name)

    await callback.answer()

    try:
        await callback.message.edit_text(
            text=text,
            reply_markup=reply_markup,
            parse_mode="Markdown"
        )
    except Exception as e:
        # Если сообщение не изменилось (например, нажали ту же кнопку), игнорируем ошибку
        pass


# --- FSM: БРОНИРОВАНИЕ (Принимает ID ассоциации) ---
@router.callback_query(F.data.startswith("book_"))
async def start_booking(callback: CallbackQuery, state: FSMContext):
    # callback.data вида "book_1 слот_42" где 42 - ID в issue_slot
    _, slot_type, assoc_id = callback.data.split("_")
    await state.update_data(assoc_id=assoc_id, slot_type=slot_type)
    await state.set_state(OrderSlot.waiting_for_name)
    await callback.message.answer("Введите ваше Имя:")
    await callback.answer()


# Хендлеры process_name, process_company, process_contact остаются без изменений...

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


# --- ФИНАЛ: ЗАПИСЬ В РЕЛЯЦИОННУЮ ТАБЛИЦУ ---
@router.message(OrderSlot.waiting_for_comment)
async def process_final(message: Message, state: FSMContext):
    user_data = await state.get_data()
    comment = message.text if message.text.lower() != "нет" else "-"

    async with async_session() as session:
        # Получаем запись конкретного слота
        assoc = await get_slot_by_id(session, int(user_data['assoc_id']))

        if assoc:
            # Обновляем существующую запись данными клиента
            assoc.user_name = user_data['user_name']
            assoc.company = user_data['company']
            assoc.contact = user_data['contact']
            assoc.comment = comment
            assoc.is_available = False  # Слот теперь занят

            await session.commit()

            # Отправляем в Google Таблицу (передаем объект ассоциации)
            await export_order_to_sheets(assoc)

    await state.clear()

    await message.answer(
        "✅ **Заявка принята!**\n\n"
        "Данные успешно переданы менеджеру. Мы свяжемся с вами для подтверждения бронирования.",
        reply_markup=get_after_order_keyboard(),
        parse_mode="Markdown"
    )