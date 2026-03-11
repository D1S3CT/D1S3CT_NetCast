import gspread
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database.models import Channel, Issue, IssueSlotAssociation
from core.config import SPREADSHEET_ID, GOOGLE_CREDS
import datetime


async def get_or_create_channel(session: AsyncSession, name: str):
    """Вспомогательная функция для получения или создания канала"""
    res = await session.execute(select(Channel).where(Channel.name == name))
    channel = res.scalar_one_or_none()
    if not channel:
        channel = Channel(name=name)
        session.add(channel)
        await session.flush()  # Получаем ID до коммита
    return channel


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

            # 1. Получаем объект канала
            channel = await get_or_create_channel(session, sheet_name)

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

                title = str(row_dict.get('выпуск', '')).strip()
                date_str = str(row_dict.get('плановая дата', '')).strip()
                guarantee = clean_price(row_dict.get('гарант', 0))

                if not title or not date_str:
                    continue

                # 2. Логика UPSERT для Выпуска (Issue)
                # Благодаря UniqueConstraint('title', 'channel_id') мы точно находим нужный выпуск
                res = await session.execute(
                    select(Issue).where(Issue.title == title, Issue.channel_id == channel.id)
                )
                issue = res.scalar_one_or_none()

                if not issue:
                    issue = Issue(
                        title=title,
                        planned_date=date_str,
                        view_guarantee=guarantee,
                        channel_id=channel.id
                    )
                    session.add(issue)
                    await session.flush()
                else:
                    issue.planned_date = date_str
                    issue.view_guarantee = guarantee

                # 3. Синхронизация слотов в ассоциациях (IssueSlotAssociation)
                # Определяем, какие колонки "кто" за какой слот отвечают
                if sheet_name == "Подкаст":
                    slots_data = [
                        ("Пре-ролл", row_dict.get('кто'), row_dict.get('Пре-ролл', 0)),
                        ("1 слот", row_dict.get('кто.1'), row_dict.get('1 слот', 0)),
                        ("2 слот", row_dict.get('кто.2'), row_dict.get('2 слот', 0))
                    ]
                else:
                    slots_data = [
                        ("1 слот", row_dict.get('кто'), row_dict.get('1 слот', 0)),
                        ("2 слот", row_dict.get('кто.1'), row_dict.get('2 слот', 0))
                    ]

                for s_type, who_val, price_val in slots_data:
                    # Ищем существующую связь слота для этого выпуска
                    assoc_res = await session.execute(
                        select(IssueSlotAssociation).where(
                            IssueSlotAssociation.issue_id == issue.id,
                            IssueSlotAssociation.slot_type == s_type
                        )
                    )
                    assoc = assoc_res.scalar_one_or_none()

                    is_busy = bool(str(who_val).strip())
                    final_price = clean_price(price_val)

                    if not assoc:
                        assoc = IssueSlotAssociation(
                            issue_id=issue.id,
                            slot_type=s_type,
                            is_available=not is_busy,
                            price=final_price
                        )
                        session.add(assoc)
                    else:
                        # Обновляем статус только если нет зафиксированного покупателя из бота
                        # (Чтобы автоматика не затерла данные о ручной брони из ТГ)
                        if not assoc.user_name:
                            assoc.is_available = not is_busy
                        assoc.price = final_price

            print(f"Обработан лист: {sheet_name}")

        except Exception as e:
            print(f"Ошибка при обработке листа {sheet_name}: {e}")

    await session.commit()
    print(f'--- Синхронизация завершена успешно! ---')


async def export_order_to_sheets(order):
    """Экспорт остается почти таким же, но принимает объект новой модели заказа"""
    gc = gspread.service_account(filename=GOOGLE_CREDS)
    sh = gc.open_by_key(SPREADSHEET_ID)
    try:
        worksheet = sh.worksheet("Заявки")
    except gspread.exceptions.WorksheetNotFound:
        worksheet = sh.add_worksheet(title="Заявки", rows=100, cols=10)
        worksheet.append_row(
            ["Дата заказа", "Канал", "Выпуск", "Тип слота", "Имя", "Компания", "Контакт", "Комментарий"])

    worksheet.append_row([
        str(datetime.datetime.now().strftime("%Y-%m-%d %H:%M")),
        order.issue.channel.name if order.issue else "Неизвестно",
        order.issue.title if order.issue else "Неизвестно",
        order.slot_type,
        order.user_name,
        order.company,
        order.contact,
        order.comment
    ])