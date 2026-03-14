from aiogram.fsm.state import State, StatesGroup

class AdminEdit(StatesGroup):
    waiting_for_new_description = State()

class AdminState(StatesGroup):
    view_leads_page = State() # Для хранения номера страницы

class AdminPrices(StatesGroup):
    selecting_channel = State()
    selecting_issue = State()
    selecting_slot = State()
    entering_price = State()