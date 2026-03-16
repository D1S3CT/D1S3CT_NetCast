from aiogram.fsm.state import State, StatesGroup

class OrderSlot(StatesGroup):
    waiting_for_name = State()
    waiting_for_company = State()
    waiting_for_contact = State()
    waiting_for_comment = State()