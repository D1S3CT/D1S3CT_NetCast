from aiogram import types
from aiogram.utils.keyboard import InlineKeyboardBuilder

def get_admin_main_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="📋 Список всех заявок", callback_data="admin_view_leads")
    builder.button(text="✍️ Изменить описание каналов", callback_data="admin_edit_texts")
    builder.button(text="📺 Управление каналами", callback_data="admin_manage_channels")
    builder.button(text="📊 Аналитика (скоро)", callback_data="admin_analytics")
    builder.button(text="⬅️ Назад в меню", callback_data="back_to_start")
    builder.adjust(1)
    return builder.as_markup()


def get_pagination_keyboard(current_page: int, total_pages: int):
    builder = InlineKeyboardBuilder()

    # Кнопки навигации
    if current_page > 1:
        builder.button(text="⬅️", callback_data=f"leads_page_{current_page - 1}")
    else:
        builder.button(text=" ", callback_data="noop")  # Пустая кнопка для симметрии

    builder.button(text=f"{current_page}/{total_pages}", callback_data="noop")

    if current_page < total_pages:
        builder.button(text="➡️", callback_data=f"leads_page_{current_page + 1}")
    else:
        builder.button(text=" ", callback_data="noop")

    builder.button(text="⬅️ В меню админа", callback_data="back_to_admin_main")
    builder.adjust(3, 1)
    return builder.as_markup()

def get_admin_slot_edit_keyboard(issue):
    builder = InlineKeyboardBuilder()

    for assoc in issue.slot_associations:
        price_tag = f"[{assoc.price} р.]" if assoc.price else "[По запросу]"

        # ИСПРАВЛЕНИЕ: Проверяем флаг доступности, а не наличие имени клиента
        status = "🟢" if assoc.is_available else "🔴"

        builder.button(
            text=f"{status} {assoc.slot_type} {price_tag}",
            callback_data=f"admin_set_price_{assoc.id}"
        )

    builder.button(text="👁 Посмотреть как клиент", callback_data="view_as_client")
    builder.button(text="⬅️ Назад", callback_data=f"show_slots_{issue.channel.name}")
    builder.adjust(1)
    return builder.as_markup()


def get_admin_channels_keyboard(channels):
    builder = InlineKeyboardBuilder()

    # Сортируем
    sorted_channels = sorted(channels, key=lambda x: (x.sort_index or 0))

    for ch in sorted_channels:
        status_icon = "🟢" if ch.is_active else "⚪"

        # 1. Кнопка канала
        builder.button(text=f"{status_icon} {ch.name}", callback_data=f"admin_ch_manage_{ch.id}")
        # 2. Стрелочки
        builder.button(text="🔼", callback_data=f"ch_up_{ch.id}")
        builder.button(text="🔽", callback_data=f"ch_down_{ch.id}")

    # Важно: сначала выстраиваем ряды по 3 кнопки (Канал + 2 стрелки)
    builder.adjust(3)

    # А потом добавляем кнопку Назад отдельным рядом
    builder.row(types.InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_admin_main"))

    return builder.as_markup()