import gspread
import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database.models import Channel, Issue, IssueSlotAssociation
from core.config import SPREADSHEET_ID, GOOGLE_CREDS


async def get_or_create_channel(session: AsyncSession, name: str):
    res = await session.execute(select(Channel).where(Channel.name == name))
    channel = res.scalar_one_or_none()
    if not channel:
        channel = Channel(name=name)
        session.add(channel)
        await session.flush()
    return channel


def clean_price(val):
    if not val: return 0
    try:
        return int(''.join(filter(str.isdigit, str(val))))
    except:
        return 0


async def sync_sheets_to_db(session: AsyncSession):
    gc = gspread.service_account(filename=GOOGLE_CREDS)
    sh = gc.open_by_key(SPREADSHEET_ID)

    target_sheets = ["Подкаст", "Натан", "Соло"]

    for sheet_name in target_sheets:
        try:
            worksheet = sh.worksheet(sheet_name)
            data = worksheet.get_all_values()
            if not data: continue

            headers = data[0]
            rows_data = data[1:]
            channel = await get_or_create_channel(session, sheet_name)

            for row_list in rows_data:
                row_dict = {headers[i]: row_list[i] for i in range(min(len(headers), len(row_list)))}

                title = str(row_dict.get('выпуск', '')).strip()
                date_str = str(row_dict.get('плановая дата', '')).strip()
                guarantee = clean_price(row_dict.get('гарант', 0))

                if not title or not date_str:
                    continue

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

                # Настройка слотов
                if sheet_name == "Подкаст":
                    # У подкаста могут быть дубли имен колонок, gspread их иногда читает как 'кто', 'кто.1'
                    slots_data = [
                        ("Пре-ролл", row_dict.get('кто'), row_dict.get('Пре-ролл')),
                        ("1 слот", row_dict.get('кто.1'), row_dict.get('1 слот')),
                        ("2 слот", row_dict.get('кто.2'), row_dict.get('2 слот'))
                    ]
                else:
                    slots_data = [
                        ("1 слот", row_dict.get('кто'), row_dict.get('1 слот')),
                        ("2 слот", row_dict.get('кто.1'), row_dict.get('2 слот'))
                    ]

                for s_type, who_val, price_val in slots_data:
                    assoc_res = await session.execute(
                        select(IssueSlotAssociation).where(
                            IssueSlotAssociation.issue_id == issue.id,
                            IssueSlotAssociation.slot_type == s_type
                        )
                    )
                    assoc = assoc_res.scalar_one_or_none()

                    is_busy_excel = bool(str(who_val).strip())
                    excel_price = clean_price(price_val)

                    if not assoc:
                        session.add(IssueSlotAssociation(
                            issue_id=issue.id,
                            slot_type=s_type,
                            is_available=not is_busy_excel,
                            price=excel_price if excel_price > 0 else None
                        ))
                    else:
                        # УМНОЕ СЛИЯНИЕ
                        if not assoc.user_name:  # Если в боте нет ручной брони
                            assoc.is_available = not is_busy_excel

                        if excel_price > 0:  # Если в Excel есть цена — она главная
                            assoc.price = excel_price
                        # Если в Excel 0, а в БД уже есть цена от админа — не трогаем её

            print(f"Обработан лист: {sheet_name}")
        except Exception as e:
            print(f"Ошибка листа {sheet_name}: {e}")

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
        order.issue.channel.name if order.issue else "-",
        order.issue.title if order.issue else "-",
        order.slot_type,
        order.user_name,
        order.company,
        order.contact,
        order.comment
    ])