from aiogram.utils.keyboard import InlineKeyboardBuilder

def get_admin_main_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="📋 Список всех заявок", callback_data="admin_view_leads")
    builder.button(text="✍️ Изменить описание каналов", callback_data="admin_edit_texts")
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


def get_admin_channels_keyboard(channels):
    builder = InlineKeyboardBuilder()
    # Список системных имен из ТЗ
    protected_names = ["Натан", "Соло", "Подкаст"]

    for ch in channels:
        status = "🔒" if ch.name in protected_names else "✏️"
        builder.button(text=f"{status} {ch.name}", callback_data=f"admin_ch_manage_{ch.id}")

    builder.button(text="➕ Добавить новый канал", callback_data="admin_ch_add")
    builder.button(text="⬅️ Назад", callback_data="back_to_admin_main")
    builder.adjust(1)
    return builder.as_markup()


def get_admin_slot_edit_keyboard(issue):
    builder = InlineKeyboardBuilder()

    for assoc in issue.slot_associations:
        # Показываем текущую цену или "По запросу"
        price_tag = f"[{assoc.price} р.]" if assoc.price else "[По запросу]"

        # Если слот занят, помечаем его, но даем админу нажать (или блокируем)
        status = "🔴" if assoc.user_name else "🟢"

        builder.button(
            text=f"{status} {assoc.slot_type} {price_tag}",
            callback_data=f"admin_set_price_{assoc.id}"
        )

    builder.button(text="👁 Посмотреть как клиент", callback_data="view_as_client")
    builder.button(text="⬅️ Назад к выпускам", callback_data=f"show_slots_{issue.channel.name}")
    builder.adjust(1)
    return builder.as_markup()