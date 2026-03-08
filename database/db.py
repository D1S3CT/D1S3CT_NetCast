from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, declarative_base
from core.config import DB_URL

engine = create_async_engine(DB_URL, echo=True, connect_args={'timeout': 10})


async_session = sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
Base = declarative_base()

async def init_db():
    print('Инициализация таблиц...')
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print('Таблицы созданы/проверены')