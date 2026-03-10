import gspread
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database.models import PodcastSlot
from core.config import SPREADSHEET_ID, GOOGLE_CREDS
import datetime

async def sync_sheets_to_db(session: AsyncSession):
    gc = gspread.service_account(filename=GOOGLE_CREDS)
    sh = gc.open_by_key(SPREADSHEET_ID)

    def clean_price(val):
        if not val: return 0
        try:
            return int(''.join(filter(str.isdigit, str(val))))
        except:
            return 0

    target_sheets = ["Подкаст", "Натан", "Соло"]

    for sheet_name in target_sheets:
        try:
            worksheet = sh.worksheet(sheet_name)
            data = worksheet.get_all_values()
            if not data: continue

            headers = data[0]
            rows_data = data[1:]

            for row_list in rows_data:
                row_dict = {}
                for i, header in enumerate(headers):
                    val = row_list[i] if i < len(row_list) else ""
                    key = header
                    count = 1
                    while key in row_dict:
                        key = f"{header}.{count}"
                        count += 1
                    row_dict[key] = val

                guest_name = str(row_dict.get('выпуск', '')).strip()
                date_info = str(row_dict.get('плановая дата', '')).strip()

                if not guest_name or not date_info:
                    continue

                # Определение цен и занятости (твоя логика)
                if sheet_name == "Подкаст":
                    preroll_busy = bool(row_dict.get('кто', '').strip())
                    slot1_busy = bool(row_dict.get('кто.1', '').strip())
                    slot2_busy = bool(row_dict.get('кто.2', '').strip())
                    price_p = row_dict.get('Пре-ролл', 0)
                    price_s1 = row_dict.get('1 слот', 0)
                    price_s2 = row_dict.get('2 слот', 0)
                else:
                    preroll_busy = False
                    slot1_busy = bool(row_dict.get('кто', '').strip())
                    slot2_busy = bool(row_dict.get('кто.1', '').strip())
                    price_p = 0
                    price_s1 = row_dict.get('1 слот', 0)
                    price_s2 = row_dict.get('2 слот', 0)

                # --- ЛОГИКА UPSERT (Обновление без удаления) ---
                # Ищем, есть ли уже такой выпуск в базе
                stmt = select(PodcastSlot).where(
                    PodcastSlot.channel_name == sheet_name,
                    PodcastSlot.guest_name == guest_name,
                    PodcastSlot.date_info == date_info
                )
                result = await session.execute(stmt)
                existing_slot = result.scalar_one_or_none()

                if existing_slot:
                    # Если нашли — обновляем только меняющиеся данные
                    existing_slot.price_preroll = clean_price(price_p)
                    existing_slot.price_slot_1 = clean_price(price_s1)
                    existing_slot.price_slot_2 = clean_price(price_s2)
                    existing_slot.is_preroll_busy = preroll_busy
                    existing_slot.is_slot_1_busy = slot1_busy
                    existing_slot.is_slot_2_busy = slot2_busy
                else:
                    # Если не нашли — создаем новый
                    new_slot = PodcastSlot(
                        channel_name=sheet_name,
                        guest_name=guest_name,
                        date_info=date_info,
                        price_preroll=clean_price(price_p),
                        price_slot_1=clean_price(price_s1),
                        price_slot_2=clean_price(price_s2),
                        is_preroll_busy=preroll_busy,
                        is_slot_1_busy=slot1_busy,
                        is_slot_2_busy=slot2_busy
                    )
                    session.add(new_slot)

            print(f"Обработан лист: {sheet_name}")

        except Exception as e:
            print(f"Ошибка при обработке листа {sheet_name}: {e}")

    await session.commit()
    print(f'--- Синхронизация завершена успешно! ---')

async def export_order_to_sheets(order):
    # Код экспорта остается без изменений
    gc = gspread.service_account(filename=GOOGLE_CREDS)
    sh = gc.open_by_key(SPREADSHEET_ID)
    try:
        worksheet = sh.worksheet("Заявки")
    except gspread.exceptions.WorksheetNotFound:
        worksheet = sh.add_worksheet(title="Заявки", rows=100, cols=10)
        worksheet.append_row(["Дата заказа", "Канал", "Выпуск", "Тип слота", "Имя", "Компания", "Контакт", "Комментарий"])

    worksheet.append_row([
        str(datetime.datetime.now().strftime("%Y-%m-%d %H:%M")),
        order.channel_name,
        order.guest_name,
        order.slot_type,
        order.user_name,
        order.company,
        order.contact,
        order.comment
    ])