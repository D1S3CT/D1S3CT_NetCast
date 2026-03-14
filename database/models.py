from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship, declarative_base
import datetime

Base = declarative_base()


class Channel(Base):
    """Модель Каналы"""
    __tablename__ = 'channels'
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, unique=True)  # "Подкаст", "Натан", "Соло"
    description = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    sort_index = Column(Integer, default=0)

    issues = relationship('Issue', back_populates='channel')


class Issue(Base):
    """Модель выпуски"""
    __tablename__ = 'issues'
    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(255), nullable=False)
    planned_date = Column(String(255), nullable=False)  # String для гибких дат из таблиц
    view_guarantee = Column(Integer, default=0)
    channel_id = Column(Integer, ForeignKey('channels.id'), nullable=False)

    channel = relationship('Channel', back_populates='issues')
    slot_associations = relationship('IssueSlotAssociation', back_populates='issue', cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint('title', 'channel_id', name='_title_channel_uc'),
    )


class IssueSlotAssociation(Base):
    """Таблица связей: конкретные слоты в выпуске"""
    __tablename__ = 'issue_slot'
    id = Column(Integer, primary_key=True, autoincrement=True)
    issue_id = Column(Integer, ForeignKey('issues.id'), nullable=False)
    slot_type = Column(String(50))  # "Пре-ролл", "1 слот", "2 слот"

    is_available = Column(Boolean, default=True)
    price = Column(Integer, default=0)

    # Данные покупателя (для лидов из бота)
    user_name = Column(String(255), nullable=True)
    company = Column(String(255), nullable=True)
    contact = Column(String(255), nullable=True)
    comment = Column(String, nullable=True)

    payment_date = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    issue = relationship('Issue', back_populates='slot_associations')