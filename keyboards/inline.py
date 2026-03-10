from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import InlineKeyboardMarkup

def get_channels_keyboard(channels: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for channel in channels:
        builder.button(text=f"{channel}", callback_data=f"channel_{channel}")

    builder.adjust(1)
    return builder.as_markup()


def get_channel_detail_keyboard(channel_name: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    # Кнопка для перехода к слотам
    builder.button(text="Посмотреть свободные даты", callback_data=f"show_slots_{channel_name}")

    # Кнопка для связи с менеджером (URL-кнопка)
    builder.button(text="Связаться с менеджером", url="https://t.me/+79534388409")

    # Кнопка возврата к списку всех каналов
    builder.button(text="Назад к списку каналов", callback_data="chose_channel")

    builder.adjust(1)
    return builder.as_markup()

def get_slots_keyboard(slots: list, channel_name: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for slot in slots:
        # Текст кнопки: Дата | Название
        builder.button(
            text=f"{slot.date_info} | {slot.guest_name}",
            callback_data=f"slot_info_{slot.id}"
        )
    builder.button(text="Назад к описанию", callback_data=f"channel_{channel_name}")
    builder.adjust(1)
    return builder.as_markup()

def get_slot_detail_keyboard(channel_name: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="Выбрать слот (в разработке)", callback_data="none")
    builder.button(text="Назад к списку дат", callback_data=f"show_slots_{channel_name}")
    builder.adjust(1)
    return builder.as_markup()


def get_slot_options_keyboard(slot) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    # Список для проверки: (Текст, Значение из БД, суффикс для callback)
    options = [
        ("Пре-ролл", slot.is_preroll_busy, "preroll"),
        ("Слот 1", slot.is_slot_1_busy, "slot1"),
        ("Слот 2", slot.is_slot_2_busy, "slot2"),
    ]

    for label, is_busy, callback_part in options:
        if is_busy:
            # Если занято: кнопка с уведомлением, callback_data="none" (никуда не ведет)
            builder.button(text=f"{label}: Занято", callback_data="none")
        else:
            # Если свободно: активная кнопка для бронирования
            builder.button(text=f"{label}: Свободно", callback_data=f"book_{callback_part}_{slot.id}")

    builder.button(text="Назад к выпускам", callback_data=f"show_slots_{slot.channel_name}")
    builder.adjust(1)
    return builder.as_markup()

def get_after_order_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="Вернуться к выбору каналов", callback_data="chose_channel")
    return builder.as_markup()