from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey
from database.base import Base
import datetime

class PodcastSlot(Base):
    __tablename__ = 'podcast_slots'

    id = Column(Integer, primary_key=True)
    channel_name = Column(String) #Подкаст, Натан, Соло
    guest_name = Column(String) #Выпуск
    date_info = Column(String) #Плановая дата

    #Цены
    price_preroll = Column(Integer, nullable=True)
    price_slot_1 = Column(Integer, nullable=True)
    price_slot_2 = Column(Integer, nullable=True)

    #Занятость
    is_preroll_busy = Column(Boolean, nullable=True)
    is_slot_1_busy = Column(Boolean, nullable=True)
    is_slot_2_busy = Column(Boolean, nullable=True)

    update_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class AdOrder(Base):
    __tablename__ = 'ad_orders'
    id = Column(Integer, primary_key=True)
    slot_id = Column(Integer, ForeignKey('podcast_slots.id'))
    channel_name = Column(String)
    guest_name = Column(String)
    slot_type = Column(String) # Например: "Слот 1" или "Пре-ролл"
    user_name = Column(String)
    company = Column(String)
    contact = Column(String)
    comment = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)