from aiogram import Router, types, F
from aiogram.types import Message, CallbackQuery
from core.config import ADMIN_IDS
from keyboards.admin_inline import get_admin_main_keyboard, get_pagination_keyboard
from aiogram.fsm.context import FSMContext
from database.db import async_session
from database.models import Channel, Issue, IssueSlotAssociation
from states.admin_states import AdminEdit, AdminPrices
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import InlineKeyboardMarkup
from handlers.user_start import cmd_start

router = Router()

# Фильтр проверяет, входит ли ID отправителя в список ADMIN_IDS
@router.message(F.from_user.id.in_(ADMIN_IDS), F.text == "/admin")
async def cmd_admin_panel(message: Message):
    # Добавляем клавиатуру, которую мы импортировали из admin_inline
    await message.answer(
        "🛠 **Панель администратора**\n\nВыберите раздел для работы:",
        reply_markup=get_admin_main_keyboard()
    )

# Хендлер для всех остальных, кто напишет /admin
@router.message(F.text == "/admin")
async def cmd_admin_denied(message: Message):
    await message.answer("⚠️ Ошибка доступа. Вы не являетесь администратором.")


LEADS_PER_PAGE = 5  # Сколько заявок на одной странице


@router.callback_query(F.data.startswith("leads_page_"))
@router.callback_query(F.data == "admin_view_leads")
async def view_leads_paginated(callback: types.CallbackQuery):
    # Определяем страницу
    if callback.data == "admin_view_leads":
        page = 1
    else:
        page = int(callback.data.split("_")[2])

    async with async_session() as session:
        from sqlalchemy import func, select

        # 1. Считаем общее количество для пагинации
        count_stmt = select(func.count()).select_from(IssueSlotAssociation).where(
            IssueSlotAssociation.user_name.is_not(None))
        total_count = (await session.execute(count_stmt)).scalar()
        total_pages = (total_count + LEADS_PER_PAGE - 1) // LEADS_PER_PAGE

        # 2. Получаем срез данных (Limit и Offset)
        offset_val = (page - 1) * LEADS_PER_PAGE
        stmt = (
            select(IssueSlotAssociation, Issue, Channel)
            .join(Issue, IssueSlotAssociation.issue_id == Issue.id)
            .join(Channel, Issue.channel_id == Channel.id)
            .where(IssueSlotAssociation.user_name.is_not(None))
            .order_by(Issue.planned_date.desc())
            .limit(LEADS_PER_PAGE)
            .offset(offset_val)
        )
        result = await session.execute(stmt)
        leads = result.all()

    if not leads:
        return await callback.answer("Заявок нет", show_alert=True)

    response = f"🗄 **Список заявок (Стр. {page}/{total_pages}):**\n\n"
    for assoc, issue, channel in leads:
        response += (
            f"👤 {assoc.user_name} (@{assoc.contact})\n"
            f"📺 {channel.name} | 📅 {issue.planned_date}\n"
            f"📦 Слот: {assoc.slot_type}\n"
            f"-------------------\n"
        )

    await callback.message.edit_text(
        response,
        reply_markup=get_pagination_keyboard(page, total_pages)
    )


@router.callback_query(F.data == "admin_edit_texts")
async def choose_channel_to_edit(callback: types.CallbackQuery):
    async with async_session() as session:
        from database.models import Channel
        from sqlalchemy import select

        channels = (await session.execute(select(Channel))).scalars().all()

    builder = InlineKeyboardBuilder()
    for ch in channels:
        builder.button(text=ch.name, callback_data=f"edit_desc_{ch.id}")
    builder.adjust(1)

    await callback.message.edit_text("Выберите канал для редактирования описания:", reply_markup=builder.as_markup())


@router.callback_query(F.data.startswith("edit_desc_"))
async def start_edit_description(callback: types.CallbackQuery, state: FSMContext):
    channel_id = int(callback.data.split("_")[2])
    await state.update_data(edit_channel_id=channel_id)

    await callback.message.answer("Введите новое описание для этого канала:")
    await state.set_state(AdminEdit.waiting_for_new_description)


@router.message(AdminEdit.waiting_for_new_description)
async def save_new_description(message: types.Message, state: FSMContext):
    data = await state.get_data()
    channel_id = data['edit_channel_id']
    new_text = message.text

    async with async_session() as session:
        from database.models import Channel
        channel = await session.get(Channel, channel_id)
        channel.description = new_text  # Предполагаем, что поле есть в модели
        await session.commit()

    await message.answer(f"✅ Описание канала {channel.name} обновлено!", reply_markup=get_admin_main_keyboard())
    await state.clear()

@router.callback_query(F.data == "back_to_start")
async def process_back_to_start(callback: types.CallbackQuery, state: FSMContext):
    # Сбрасываем состояния, если админ был в процессе редактирования
    await state.clear()

    # Имитируем сообщение, чтобы вызвать стартовую логику
    await cmd_start(callback.message)

    # Убираем часы загрузки на кнопке
    await callback.answer()

@router.callback_query(F.data == "noop")
async def noop_handler(callback: types.CallbackQuery):
    await callback.answer()

@router.callback_query(F.data == "back_to_admin_main")
async def back_to_admin(callback: types.CallbackQuery):
    await callback.message.edit_text(
        "🛠 **Панель администратора**",
        reply_markup=get_admin_main_keyboard()
    )


@router.callback_query(F.data.startswith("admin_set_price_"))
async def process_admin_price_click(callback: CallbackQuery, state: FSMContext):
    # Извлекаем ID ассоциации (в твоем случае это 49)
    assoc_id = int(callback.data.split("_")[3])

    # Сохраняем ID в состояние, чтобы знать, какую запись обновлять
    await state.update_data(edit_assoc_id=assoc_id)

    await callback.message.answer(
        "💰 **Установка цены**\n\n"
        "Введите новую стоимость (только цифры) или напишите 'Нет', чтобы оставить 'Цену по запросу':"
    )
    # Переключаем админа в режим ожидания ввода текста
    await state.set_state(AdminPrices.entering_price)
    await callback.answer()


@router.message(AdminPrices.entering_price)
async def save_new_price(message: Message, state: FSMContext):
    data = await state.get_data()
    assoc_id = data['edit_assoc_id']
    text = message.text.strip().lower()

    async with async_session() as session:
        from database.models import IssueSlotAssociation
        # Находим нужный слот в базе
        assoc = await session.get(IssueSlotAssociation, assoc_id)

        if text == "нет":
            assoc.price = None
            res_text = "✅ Цена сброшена (будет 'По запросу')"
        elif text.isdigit():
            assoc.price = int(text)
            res_text = f"✅ Новая цена установлена: {text} руб."
        else:
            return await message.answer("⚠️ Пожалуйста, введите число или слово 'Нет'")

        await session.commit()

    await message.answer(res_text, reply_markup=get_admin_main_keyboard())
    await state.clear()


# В начало файла admin.py
PROTECTED_CHANNELS = ["Натан", "Соло", "Подкаст"]


@router.callback_query(F.data == "admin_manage_channels")
async def manage_channels(callback: CallbackQuery):
    async with async_session() as session:
        from database.models import Channel
        from sqlalchemy import select
        channels = (await session.execute(select(Channel))).scalars().all()

    builder = InlineKeyboardBuilder()
    for ch in channels:
        # Если канал в списке защищенных, добавляем замок
        prefix = "🔒" if ch.name in PROTECTED_CHANNELS else "🗑"
        callback_data = "noop" if ch.name in PROTECTED_CHANNELS else f"delete_ch_{ch.id}"
        builder.button(text=f"{prefix} {ch.name}", callback_data=callback_data)

    builder.button(text="➕ Добавить канал (не из Excel)", callback_data="add_manual_channel")
    builder.button(text="⬅️ Назад", callback_data="back_to_admin_main")
    builder.adjust(1)

    await callback.message.edit_text(
        "📺 **Управление каналами**\n\n"
        "Системные каналы (из Excel) защищены от удаления.\n"
        "Остальные можно удалять или добавлять вручную.",
        reply_markup=builder.as_markup()
    )


@router.callback_query(F.data.startswith("delete_ch_"))
async def delete_channel_confirm(callback: CallbackQuery):
    channel_id = int(callback.data.split("_")[2])
    async with async_session() as session:
        channel = await session.get(Channel, channel_id)
        if channel.name in PROTECTED_CHANNELS:
            return await callback.answer("❌ Этот канал нельзя удалить!", show_alert=True)

        await session.delete(channel)
        await session.commit()

    await callback.answer("✅ Канал удален")
    await manage_channels(callback)

@router.callback_query(F.data == "view_as_client")
async def view_as_client(callback: CallbackQuery, state: FSMContext):
    # Устанавливаем в FSM специальный флаг
    await state.update_data(force_client_view=True)
    await callback.answer("🕶 Режим клиента включен. Теперь вы видите кнопки бронирования.")
    # Перенаправляем на выбор канала
    from handlers.user_start import show_channels
    await show_channels(callback)