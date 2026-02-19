from telegram import InlineKeyboardButton, InlineKeyboardMarkup

def topics_keyboard(topics):
    kb = [[InlineKeyboardButton(t[1], callback_data=f"topic_{t[0]}")] for t in topics]
    return InlineKeyboardMarkup(kb)

def difficulty_keyboard():
    kb = [
        [InlineKeyboardButton("1", callback_data="diff_1")],
        [InlineKeyboardButton("2", callback_data="diff_2")],
        [InlineKeyboardButton("3", callback_data="diff_3")]
    ]
    return InlineKeyboardMarkup(kb)

def answers_keyboard(answers):
    kb = [[InlineKeyboardButton(a[1], callback_data=f"ans_{a[2]}")] for a in answers]
    return InlineKeyboardMarkup(kb)
