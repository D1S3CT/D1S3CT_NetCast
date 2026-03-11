from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, joinedload
from database.models import Base, Channel, Issue, IssueSlotAssociation
from core.config import DB_URL
from sqlalchemy import select

# Настройка движка
engine = create_async_engine(DB_URL, echo=True, connect_args={'timeout': 10})

# Фабрика сессий
async_session = sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

async def init_db():
    print('Инициализация таблиц...')
    async with engine.begin() as conn:
        # Создаем таблицы на основе новой реляционной модели
        await conn.run_sync(Base.metadata.create_all)
    print('Таблицы созданы/проверены')

async def get_unique_channels(session: AsyncSession):
    """Получает список всех названий каналов"""
    result = await session.execute(select(Channel.name))
    return result.scalars().all()

async def get_slots_by_channel(session: AsyncSession, channel_name: str):
    """
    Получает все выпуски конкретного канала вместе с их рекламными слотами.
    Используем joinedload для эффективной загрузки связанных данных.
    """
    result = await session.execute(
        select(Issue)
        .join(Channel)
        .where(Channel.name == channel_name)
        .options(joinedload(Issue.slot_associations)) # Подгружаем слоты сразу
    )
    return result.unique().scalars().all()

async def get_slot_by_id(session: AsyncSession, association_id: int):
    """
    Получает конкретное рекламное место (ассоциацию) по ID.
    Подтягивает информацию о выпуске и канале для формирования заявки.
    """
    result = await session.execute(
        select(IssueSlotAssociation)
        .where(IssueSlotAssociation.id == association_id)
        .options(
            joinedload(IssueSlotAssociation.issue)
            .joinedload(Issue.channel)
        )
    )
    return result.scalar()