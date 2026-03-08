import gspread
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import delete
from database.models import PodcastSlot
from core.config import SPREADSHEET_ID, GOOGLE_CREDS


async def sync_sheets_to_db(session: AsyncSession):
    # Авторизация
    gc = gspread.service_account(filename=GOOGLE_CREDS)
    sh = gc.open_by_key(SPREADSHEET_ID)

    # Очистка старых данных перед новой синхронизацией
    await session.execute(delete(PodcastSlot))

    target_sheets = ["Подкаст", "Натан", "Соло"]

    for sheet_name in target_sheets:
        try:
            worksheet = sh.worksheet(sheet_name)
            # Забираем все данные как список списков (игнорируем дубликаты в заголовках)
            data = worksheet.get_all_values()

            if not data:
                continue

            headers = data[0]  # Первая строка - заголовки
            rows_data = data[1:]  # Данные

            for row_list in rows_data:
                # Создаем временный словарь для удобства обращения по имени колонки
                # Если в headers есть дубликаты, zip возьмет последнее встреченное значение
                row = dict(zip(headers, row_list))

                # Условие: если нет названия выпуска или даты — пропускаем
                if not row.get('выпуск') or not row.get('плановая дата'):
                    continue

                # Логика определения занятости и цен
                if sheet_name == "Подкаст":
                    # В "Подкасте" используем get, так как ключи могут иметь индексы .1, .2
                    preroll_busy = bool(row.get('кто'))
                    slot1_busy = bool(row.get('кто.1'))
                    slot2_busy = bool(row.get('кто.2'))

                    price_p = row.get('Пре-ролл', 0)
                    price_s1 = row.get('1 слот', 0)
                    price_s2 = row.get('2 слот', 0)
                else:
                    # В "Натан" и "Соло"
                    preroll_busy = False
                    slot1_busy = bool(row.get('кто'))
                    slot2_busy = bool(row.get('кто.1'))

                    price_p = 0
                    price_s1 = row.get('1 слот', 0)
                    price_s2 = row.get('2 слот', 0)

                # Функция для безопасного превращения в число (убираем пробелы, валюту и т.д.)
                def clean_price(val):
                    if not val: return 0
                    try:
                        # Убираем всё лишнее, кроме цифр
                        return int(''.join(filter(str.isdigit, str(val))))
                    except:
                        return 0

                slot = PodcastSlot(
                    channel_name=sheet_name,
                    guest_name=str(row.get('выпуск', 'Неизвестно')),
                    date_info=str(row.get('плановая дата', '')),
                    price_preroll=clean_price(price_p),
                    price_slot_1=clean_price(price_s1),
                    price_slot_2=clean_price(price_s2),
                    is_preroll_busy=preroll_busy,
                    is_slot_1_busy=slot1_busy,
                    is_slot_2_busy=slot2_busy
                )
                session.add(slot)

            print(f"Обработан лист: {sheet_name}")

        except Exception as e:
            print(f"Ошибка при обработке листа {sheet_name}: {e}")

    await session.commit()
    print(f'--- Синхронизация завершена успешно! ---')