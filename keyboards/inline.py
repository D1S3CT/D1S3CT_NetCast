from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import InlineKeyboardMarkup
from core.config import MANAGER_URL


def get_channels_keyboard(channels: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for channel_name in channels:
        # channel_name — это строка (name) из таблицы channels
        builder.button(text=f"{channel_name}", callback_data=f"channel_{channel_name}")

    builder.adjust(1)
    return builder.as_markup()


def get_channel_detail_keyboard(channel_name: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    # Переход к списку выпусков (Issues) данного канала
    builder.button(text="📅 Посмотреть свободные даты", callback_data=f"show_slots_{channel_name}")

    # Прямая связь
    builder.button(text="💬 Связаться с менеджером",
                   url=MANAGER_URL)  # Заменил на фиктивный юзернейм для примера

    builder.button(text="⬅️ Назад к списку каналов", callback_data="chose_channel")

    builder.adjust(1)
    return builder.as_markup()


def get_slots_keyboard(issues, channel_name: str):
    """Отображает список выпусков (Issue)"""
    builder = InlineKeyboardBuilder()

    for issue in issues:
        # Используем новые поля: planned_date и title
        builder.button(
            text=f"{issue.planned_date} | {issue.title}",
            callback_data=f"slot_info_{issue.id}"
        )

    builder.button(text="⬅️ Назад", callback_data=f"channel_{channel_name}")
    builder.adjust(1)
    return builder.as_markup()


def get_slot_options_keyboard(issue, channel_name: str):
    """Отображает конкретные рекламные места (IssueSlotAssociation) внутри выпуска"""
    builder = InlineKeyboardBuilder()

    sorted_slots = sorted(issue.slot_associations, key=lambda x: x.slot_type)

    for assoc in issue.slot_associations:
        # Определяем статус
        if not assoc.is_available:
            status_text = "❌ Занято"
            callback_data = "noop"  # Кнопка не нажимается
        else:
            # Проверяем цену
            price_val = f"{assoc.price} руб." if assoc.price else "Цена по запросу"
            status_text = f"✅ Свободно — {price_val}"
            callback_data = f"book_{assoc.slot_type}_{assoc.id}"

        builder.button(text=f"{assoc.slot_type}: {status_text}", callback_data=callback_data)

    # Используем переданную строку, а не связь из БД
    builder.button(text="⬅️ К списку дат", callback_data=f"show_slots_{channel_name}")
    builder.adjust(1)
    return builder.as_markup()


def get_after_order_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🏠 На главную (выбор каналов)", callback_data="chose_channel")
    return builder.as_markup()