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
    # 1. Сначала «лечим» существующие каналы, если у них NULL в новых полях
    await session.execute(
        update(Channel).where(Channel.is_active == None).values(is_active=True, sort_index=0)
    )
    await session.commit()

    gc = gspread.service_account(filename=GOOGLE_CREDS)
    sh = gc.open_by_key(SPREADSHEET_ID)

    target_sheets = ["Подкаст", "Натан", "Соло"]

    for sheet_name in target_sheets:
        try:
            worksheet = sh.worksheet(sheet_name)

            # --- ГИБКОЕ ЧТЕНИЕ (РЕШАЕТ ПРОБЛЕМУ ДУБЛИКАТОВ) ---
            all_values = worksheet.get_all_values()
            if not all_values:
                continue

            headers = [str(h).strip().lower() for h in all_values[0]]
            rows_data = []
            for row in all_values[1:]:
                # zip создаст словарь, даже если в headers есть одинаковые имена
                rows_data.append(dict(zip(headers, row)))
            # --------------------------------------------------

            channel = await get_or_create_channel(session, sheet_name)

            for row_dict in rows_data:
                title = row_dict.get('выпуск', '').strip()
                date_str = row_dict.get('плановая дата', '').strip()

                if not title or not date_str:
                    continue

                guarantee = clean_price(row_dict.get('гарант', 0))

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

                # Маппинг слотов
                if sheet_name == "Подкаст":
                    slots_map = [
                        ("Пре-ролл", "кто пре-ролл", "пре-ролл"),
                        ("1 слот", "кто 1", "1 слот"),
                        ("2 слот", "кто 2", "2 слот")
                    ]
                else:
                    slots_map = [
                        ("1 слот", "кто 1", "1 слот"),
                        ("2 слот", "кто 2", "2 слот")
                    ]

                for s_type, who_key, price_key in slots_map:
                    who_val = str(row_dict.get(who_key, "")).strip()
                    price_val = row_dict.get(price_key, 0)

                    invalid_values = ["", "0", "-", "none", "null", "false", "свободно", "пусто"]
                    is_busy_excel = who_val.lower() not in invalid_values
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
                        if not assoc.user_name:
                            assoc.is_available = not is_busy_excel
                        else:
                            assoc.is_available = False

                        if excel_price > 0:
                            assoc.price = excel_price

            print(f"✅ Лист '{sheet_name}' синхронизирован.")
        except Exception as e:
            print(f"❌ Ошибка в '{sheet_name}': {e}")

    await session.commit()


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