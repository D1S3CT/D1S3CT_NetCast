from aiogram import Router, types, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from sqlalchemy.orm import joinedload

from core.config import ADMIN_IDS
from keyboards.admin_inline import get_admin_main_keyboard, get_pagination_keyboard, get_admin_channels_keyboard
from aiogram.fsm.context import FSMContext
from database.db import async_session
from database.models import Channel, Issue, IssueSlotAssociation
from states.admin_states import AdminEdit, AdminPrices
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import InlineKeyboardMarkup
from handlers.user_start import cmd_start

router = Router()


@router.message(Command("db_check"))
async def check_db_debug(message: Message):
    async with async_session() as session:
        from sqlalchemy import func, select
        from database.models import Channel, Issue

        ch_count = (await session.execute(select(func.count()).select_from(Channel))).scalar()
        iss_count = (await session.execute(select(func.count()).select_from(Issue))).scalar()

        await message.answer(
            f"📊 **Состояние БД:**\n"
            f"Каналов: {ch_count}\n"
            f"Выпусков: {iss_count}"
        )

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

    builder.row(types.InlineKeyboardButton(
        text="⬅️ В меню админа",
        callback_data="back_to_admin_main"
    ))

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


@router.callback_query(F.data == "admin_manage_channels")
async def manage_channels(callback: CallbackQuery):
    async with async_session() as session:
        from sqlalchemy import select
        from database.models import Channel

        stmt = select(Channel).order_by(Channel.sort_index)
        result = await session.execute(stmt)
        channels = result.scalars().all()

    # Если список пуст, выводим отладочное сообщение
    if not channels:
        return await callback.answer("В базе 0 каналов. Проверь синхронизацию.", show_alert=True)

    from keyboards.admin_inline import get_admin_channels_keyboard
    await callback.message.edit_text(
        "📺 **Управление каналами**\n\n"
        "🟢 — Активен | ⚪ — Скрыт\n"
        "🔼/🔽 — Порядок вывода",
        reply_markup=get_admin_channels_keyboard(channels)
    )

@router.callback_query(F.data.startswith("admin_ch_manage_"))
async def admin_channel_card(callback: CallbackQuery):
    channel_id = int(callback.data.split("_")[3])

    async with async_session() as session:
        channel = await session.get(Channel, channel_id)

    status = "✅ Активен" if channel.is_active else "🚫 Скрыт"
    toggle_text = "🙈 Скрыть" if channel.is_active else "👁 Показать"

    builder = InlineKeyboardBuilder()
    builder.button(text=toggle_text, callback_data=f"toggle_ch_{channel.id}")
    builder.button(text="⬅️ К списку каналов", callback_data="admin_manage_channels")
    builder.adjust(1)

    await callback.message.edit_text(
        f"📺 **Управление каналом: {channel.name}**\n\nСтатус: {status}",
        reply_markup=builder.as_markup()
    )


@router.callback_query(F.data.startswith("toggle_ch_"))
async def process_toggle_channel(callback: CallbackQuery):
    channel_id = int(callback.data.split("_")[2])
    async with async_session() as session:
        channel = await session.get(Channel, channel_id)
        channel.is_active = not channel.is_active
        await session.commit()
        await callback.answer(f"Статус изменен!")

    await admin_channel_card(callback)  # Обновляем карточку


@router.callback_query(F.data.startswith(("ch_up_", "ch_down_")))
async def process_channel_reorder(callback: CallbackQuery):
    data_parts = callback.data.split("_")
    action = data_parts[1]  # up или down
    ch_id = int(data_parts[2])

    async with async_session() as session:
        from sqlalchemy import select
        # Получаем все каналы, отсортированные по текущему индексу
        res = await session.execute(select(Channel).order_by(Channel.sort_index))
        all_channels = list(res.scalars().all())

        # 1. ПРОВЕРКА И ПЕРЕИНДЕКСАЦИЯ (если индексы битые или одинаковые)
        for i, c in enumerate(all_channels):
            c.sort_index = i

        # Находим текущий канал в этом списке
        current_idx = next((i for i, c in enumerate(all_channels) if c.id == ch_id), None)

        if current_idx is None:
            return await callback.answer("Канал не найден")

        target_idx = None
        if action == "up" and current_idx > 0:
            target_idx = current_idx - 1
        elif action == "down" and current_idx < len(all_channels) - 1:
            target_idx = current_idx + 1

        if target_idx is not None:
            # Меняем местами sort_index текущего и целевого каналов
            all_channels[current_idx].sort_index, all_channels[target_idx].sort_index = \
                all_channels[target_idx].sort_index, all_channels[current_idx].sort_index

            await session.commit()
            await callback.answer("Порядок изменен")
        else:
            await callback.answer("Дальше нельзя ⛔")

    # Обновляем меню управления каналами
    await manage_channels(callback)


@router.callback_query(F.data == "view_as_client")
async def view_as_client_mode(callback: CallbackQuery, state: FSMContext):
    # Устанавливаем флаг, который мы проверяем в user_start.py
    await state.update_data(force_client_view=True)

    # Чтобы админ сразу увидел список каналов как обычный юзер,
    # вызываем хендлер выбора каналов из клиентского файла
    from handlers.user_start import show_channels

    await callback.answer("Включен режим предпросмотра")
    await show_channels(callback)


from sqlalchemy import func


@router.callback_query(F.data == "admin_analytics")
async def show_analytics(callback: CallbackQuery):
    async with async_session() as session:
        from database.models import Channel, Issue, IssueSlotAssociation
        from sqlalchemy import select

        # 1. Общее количество заявок
        total_leads_stmt = select(func.count()).select_from(IssueSlotAssociation).where(
            IssueSlotAssociation.user_name.is_not(None))
        total_leads = (await session.execute(total_leads_stmt)).scalar() or 0

        # 2. Аналитика по каналам (Конверсия)
        # Получаем все каналы и их слоты
        channels_stmt = select(Channel).options(
            joinedload(Channel.issues).joinedload(Issue.slot_associations)
        )

        # Но лучше выведем красивый список:
        res = await session.execute(select(Channel))
        channels = res.scalars().all()

        analytics_text = f"📊 **Аналитика сети**\n\n"
        analytics_text += f"Всего успешных заявок: `{total_leads}`\n"
        analytics_text += "────────────────────\n"

        # Считаем популярность типов слотов
        slot_popularity = {}

        analytics_text += "📈 **Конверсия каналов:**\n"
        for ch in channels:
            total_slots = 0
            booked_slots = 0

            # Собираем данные по выпускам этого канала
            stmt = select(IssueSlotAssociation).join(Issue).where(Issue.channel_id == ch.id)
            slots = (await session.execute(stmt)).scalars().all()

            for s in slots:
                total_slots += 1
                if not s.is_available:  # Слот занят
                    booked_slots += 1
                    slot_popularity[s.slot_type] = slot_popularity.get(s.slot_type, 0) + 1

            perc = (booked_slots / total_slots * 100) if total_slots > 0 else 0
            analytics_text += f"• {ch.name}: `{perc:.1f}%` ({booked_slots}/{total_slots})\n"

        analytics_text += "────────────────────\n"
        analytics_text += "🔝 **Популярность позиций:**\n"
        # Сортируем слоты по популярности
        sorted_slots = sorted(slot_popularity.items(), key=lambda item: item[1], reverse=True)
        for s_type, count in sorted_slots:
            analytics_text += f"• {s_type}: `{count}` раз\n"

    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="back_to_admin_main")

    await callback.message.edit_text(analytics_text, reply_markup=builder.as_markup(), parse_mode="Markdown")