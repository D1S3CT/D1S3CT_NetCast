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