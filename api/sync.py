import asyncio

import gspread
import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, update
from database.models import Channel, Issue, IssueSlotAssociation
from core.config import SPREADSHEET_ID, GOOGLE_CREDS


async def get_or_create_channel(session: AsyncSession, name: str):
    res = await session.execute(select(Channel).where(Channel.name == name))
    channel = res.scalar_one_or_none()

    if not channel:
        max_idx_res = await session.execute(select(func.max(Channel.sort_index)))
        max_val = max_idx_res.scalar()
        max_idx = max_val if max_val is not None else 0

        channel = Channel(
            name=name,
            is_active=True,
            sort_index=max_idx + 1
        )
        session.add(channel)
        await session.flush()
    else:
        if channel.is_active is None:
            channel.is_active = True
        if channel.sort_index is None:
            channel.sort_index = 0

    return channel


def clean_price(val):
    if not val: return 0
    try:
        return int(''.join(filter(str.isdigit, str(val))))
    except:
        return 0


async def sync_sheets_to_db(session: AsyncSession):
    # 1. Лечим каналы
    await session.execute(
        update(Channel).where(Channel.is_active == None).values(is_active=True, sort_index=0)
    )
    await session.commit()

    gc = gspread.service_account(filename=GOOGLE_CREDS)
    sh = gc.open_by_key(SPREADSHEET_ID)
    target_sheets = ["Подкаст", "Натан", "Соло"]

    for sheet_name in target_sheets:
        try:
            await asyncio.sleep(2)
            worksheet = sh.worksheet(sheet_name)
            all_values = worksheet.get_all_values()

            if not all_values or len(all_values) < 2:
                continue

            # --- УМНАЯ ОБРАБОТКА ЗАГОЛОВКОВ (Решает проблему с одинаковыми "кто") ---
            raw_headers = [str(h).strip().lower() for h in all_values[0]]
            headers = []
            header_counts = {}
            for h in raw_headers:
                if h in header_counts:
                    header_counts[h] += 1
                    headers.append(f"{h}_{header_counts[h]}")
                else:
                    header_counts[h] = 0
                    headers.append(h)
            # -----------------------------------------------------------------------

            channel = await get_or_create_channel(session, sheet_name)

            rows_data = []
            for row in all_values[1:]:
                rows_data.append(dict(zip(headers, row)))

            print(f"DEBUG [{sheet_name}]: Начинаю обход {len(rows_data)} строк")

            for i, row_dict in enumerate(rows_data):
                clean_row = {str(k).strip().lower(): str(v).strip() for k, v in row_dict.items()}

                title = clean_row.get('выпуск', '')
                date_str = clean_row.get('плановая дата', '')

                if not title or not date_str:
                    continue

                guarantee = clean_price(clean_row.get('гарант', 0))

                res = await session.execute(
                    select(Issue).where(Issue.title == title, Issue.channel_id == channel.id)
                )
                issue = res.scalar_one_or_none()

                if not issue:
                    issue = Issue(title=title, planned_date=date_str, view_guarantee=guarantee, channel_id=channel.id)
                    session.add(issue)
                    await session.flush()
                else:
                    issue.planned_date = date_str
                    issue.view_guarantee = guarantee

                # --- МАППИНГ ПОД НОВЫЕ ЗАГОЛОВКИ ---
                # 'кто' - первая колонка в таблице
                # 'кто_1' - вторая колонка в таблице (бывшая "кто")
                if sheet_name == "Подкаст":
                    slots_map = [
                        ("Пре-ролл", "кто", "пре-ролл"),
                        ("1 слот", "кто_1", "1 слот"),
                        ("2 слот", "кто_2", "2 слот") # Если есть третья "кто"
                    ]
                else:
                    slots_map = [
                        ("1 слот", "кто", "1 слот"),
                        ("2 слот", "кто_1", "2 слот")
                    ]

                for s_type, who_key, price_key in slots_map:
                    # Извлекаем значение из 'кто' или 'кто_1'
                    who_val = clean_row.get(who_key, "").strip()
                    price_val = clean_row.get(price_key, 0)

                    # Если в колонке 'кто' написано имя — слот ЗАНЯТ
                    empty_markers = ["", "0", "-", "none", "null", "false", "свободно", "пусто", "свободен"]
                    is_busy_excel = who_val.lower() not in empty_markers
                    excel_price = clean_price(price_val)

                    assoc_res = await session.execute(
                        select(IssueSlotAssociation).where(
                            IssueSlotAssociation.issue_id == issue.id,
                            IssueSlotAssociation.slot_type == s_type
                        )
                    )
                    assoc = assoc_res.scalar_one_or_none()

                    if not assoc:
                        session.add(IssueSlotAssociation(
                            issue_id=issue.id,
                            slot_type=s_type,
                            is_available=not is_busy_excel,
                            price=excel_price if excel_price > 0 else None
                        ))
                    else:
                        # Приоритет брони из бота (если user_name заполнен — всегда красный)
                        if assoc.user_name and len(assoc.user_name.strip()) > 0:
                            assoc.is_available = False
                        else:
                            # Иначе слушаем таблицу
                            assoc.is_available = not is_busy_excel

                        if excel_price > 0:
                            assoc.price = excel_price

            await session.commit()
            print(f"✅ Лист '{sheet_name}' синхронизирован.")

        except Exception as e:
            await session.rollback()
            print(f"❌ Ошибка в '{sheet_name}': {e}")


async def export_order_to_sheets(order):
    gc = gspread.service_account(filename=GOOGLE_CREDS)
    sh = gc.open_by_key(SPREADSHEET_ID)
    try:
        worksheet = sh.worksheet("Заявки")
    except gspread.exceptions.WorksheetNotFound:
        worksheet = sh.add_worksheet(title="Заявки", rows=100, cols=10)
        worksheet.append_row(
            ["Дата заказа", "Канал", "Выпуск", "Тип слота", "Имя", "Компания", "Контакт", "Комментарий"])

    worksheet.append_row([
        datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        order.issue.channel.name if order.issue and order.issue.channel else "-",
        order.issue.title if order.issue else "-",
        order.slot_type,
        order.user_name,
        order.company,
        order.contact,
        order.comment
    ])