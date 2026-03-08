import asyncio
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text
from core.config import DB_URL

async def test():
    print(f"Попытка подключения к: {DB_URL}")
    engine = create_async_engine(DB_URL)
    try:
        async with engine.connect() as conn:
            result = await conn.execute(text("SELECT 1"))
            print("✅ СВЯЗЬ ЕСТЬ! База ответила:", result.fetchone())
    except Exception as e:
        print(f"❌ ОШИБКА: {e}")
    finally:
        await engine.dispose()

if __name__ == "__main__":
    asyncio.run(test())