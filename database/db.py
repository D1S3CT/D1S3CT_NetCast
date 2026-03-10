from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from database.base import Base
from core.config import DB_URL
from sqlalchemy import select
from database.models import PodcastSlot

engine = create_async_engine(DB_URL, echo=True, connect_args={'timeout': 10})


async_session = sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

async def init_db():
    print('Инициализация таблиц...')
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print('Таблицы созданы/проверены')

async def get_unique_channels(session: AsyncSession):
    result = await session.execute(select(PodcastSlot.channel_name).distinct())
    return result.scalars().all()

async def get_slots_by_channel(session: AsyncSession, channel_name: str):
    # Берем все записи, где есть название выпуска
    result = await session.execute(
        select(PodcastSlot).where(PodcastSlot.channel_name == channel_name)
    )
    return result.scalars().all()

async def get_slot_by_id(session: AsyncSession, slot_id: int):
    result = await session.execute(
        select(PodcastSlot).where(PodcastSlot.id == slot_id)
    )
    return result.scalar()