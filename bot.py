from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters, ConversationHandler
import random
import database
from config import TOKEN, ADMIN_IDS, DB_PATH
import asyncio
import logging
from datetime import datetime
import os

print(f"🔍 Текущая директория: {os.getcwd()}")
print(f"📁 Путь к БД: {DB_PATH}")
print(f"📁 Существует ли файл БД: {os.path.exists(DB_PATH)}")

CHOOSING_ACTION, ADDING_TOPIC, ADDING_DIFFICULTY, ADDING_QUESTION, ADDING_CORRECT, ADDING_WRONG1, ADDING_WRONG2, ADDING_EXPLANATION = range(8)

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

database.init_db()

def is_admin(user_id):
    return user_id in ADMIN_IDS

def get_difficulty_name(difficulty):
    names = {1: "🥉 Легкий", 2: "🥈 Средний", 3: "🥇 Сложный"}
    return names.get(difficulty, "Неизвестный")

def get_difficulty_emoji(difficulty):
    emojis = {1: "🥉", 2: "🥈", 3: "🥇"}
    return emojis.get(difficulty, "📌")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        if update.callback_query:
            user = update.callback_query.from_user
            message = update.callback_query.message
            is_callback = True
        else:
            user = update.effective_user
            message = update.message
            is_callback = False
        
        user_id = user.id
        user_name = user.first_name
        
        print(f"👤 Команда /start от пользователя: {user_name} (ID: {user_id})")
        
        register_success = database.register_user(user_id, user_name)
        print(f"👤 Регистрация пользователя {'успешна' if register_success else 'не удалась'}")
        
        welcome_text = f"""
        🏔️ *Добро пожаловать в Beyond the Circle!* 
        🌌 _Путешествие за Полярный круг начинается..._
       
        Привет, {user_name}! 👋
        
        Я — твой цифровой гид по Мурманской области! 
        С моей помощью ты можешь:
        
        • 📚 Проверить свои знания о родном крае
        • 🧩 Пройти увлекательные тесты разной сложности
        • 📊 Отслеживать свой прогресс в изучении краеведения
        • 🏆 Соревноваться с друзьями за звание лучшего знатока
        • ⭐ Получать достижения за успехи
        
        *Как это работает?*
        1️⃣ Выбери интересующую тему
        2️⃣ Определи уровень сложности
        3️⃣ Ответь на 5 вопросов
        4️⃣ Узнай результат и получи пояснения
        5️⃣ Следи за своей статистикой и достижениями
        
        *Начнём?* Выбери тему для первого теста! ⬇️
        """
        
        topics = database.get_topics()
        topic_emojis = ["🏙️", "📜", "🎭", "👥", "🏛️"]
        keyboard = []
        
        for idx, topic in enumerate(topics):
            topic_id_val, topic_name_val = topic
            emoji = topic_emojis[idx] if idx < len(topic_emojis) else "📌"
            button = InlineKeyboardButton(f"{emoji} {topic_name_val}", callback_data=f"topic_{topic_id_val}")
            keyboard.append([button])
        
        stats_row = [
            InlineKeyboardButton("📊 Моя статистика", callback_data="show_stats"),
            InlineKeyboardButton("🏆 Достижения", callback_data="show_achievements")
        ]
        keyboard.append(stats_row)
        
        keyboard.append([InlineKeyboardButton("🌟 Таблица лидеров", callback_data="show_leaderboard")])
        
        if is_admin(user_id):
            keyboard.append([InlineKeyboardButton("⚙️ Админ-панель", callback_data="admin_panel")])
        
        markup = InlineKeyboardMarkup(keyboard)
        
        if is_callback:
            await update.callback_query.edit_message_text(welcome_text, parse_mode='Markdown', reply_markup=markup)
        else:
            await message.reply_text(welcome_text, parse_mode='Markdown', reply_markup=markup)
            
    except Exception as e:
        logger.error(f"Ошибка в start: {e}")

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    user_name = query.from_user.first_name
    await query.answer()
    
    try:
        print(f"🔄 Callback получен: {query.data} от пользователя {user_name} (ID: {user_id})")
        
        if query.data == "show_stats":
            await show_detailed_stats(query, context)
        elif query.data == "show_achievements":
            await show_achievements(query, context)
        elif query.data == "show_leaderboard":
            await show_leaderboard(query, context)
        elif query.data.startswith("topic_leaderboard_"):
            await show_topic_leaderboard(query, context)
        elif query.data == "back_to_main":
            await start(update, context)
        elif query.data == "admin_panel":
            await admin_panel(query, context)
        elif query.data == "admin_add_question":
            return await admin_add_question_start(query, context)
        elif query.data == "admin_view_questions":
            await admin_view_topics(query, context)
        elif query.data == "admin_stats":
            await admin_show_stats(query, context)
        elif query.data.startswith("view_topic_"):
            await admin_view_topic_questions(query, context)
        elif query.data.startswith("delete_q_"):
            await admin_delete_question(query, context)
        elif query.data.startswith("topic_"):
            await select_topic(update, context)
        elif query.data.startswith("answer_"):
            await handle_answer(update, context)
        else:
            print(f"⚠️ Неизвестный callback: {query.data}")
    except Exception as e:
        logger.error(f"Ошибка в handle_callback: {e}")
        await query.message.reply_text("😕 Произошла ошибка. Пожалуйста, попробуйте снова.")

async def show_detailed_stats(query, context):
    try:
        user_id = query.from_user.id
        user_name = query.from_user.first_name
        
        print(f"📊 show_detailed_stats вызвана для пользователя {user_name} (ID: {user_id})")
        
        summary = database.get_user_summary(user_id)
        
        print(f"📊 Получен ответ от БД: {summary}")
        
        if not summary or not summary["user_stats"] or summary["user_stats"][0] == 0 or summary["user_stats"][0] is None:
            keyboard = [[InlineKeyboardButton("🔙 На главную", callback_data="back_to_main")]]
            await query.edit_message_text(
                "📊 *Твоя статистика*\n\n📭 У тебя пока нет пройденных тестов.\n\nНачни своё первое путешествие в мир знаний! ✨",
                parse_mode='Markdown',
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
            return
        
        user_stats = summary["user_stats"]
        total_tests = user_stats[0] if user_stats[0] is not None else 0
        total_questions = user_stats[1] if user_stats[1] is not None else 0
        total_correct = user_stats[2] if user_stats[2] is not None else 0
        avg_percentage = user_stats[3] if user_stats[3] is not None else 0
        last_active = user_stats[4] if len(user_stats) > 4 else None
        
        if last_active:
            try:
                last_active_date = datetime.fromisoformat(last_active).strftime("%d.%m.%Y %H:%M")
            except:
                last_active_date = str(last_active)
        else:
            last_active_date = "неизвестно"
        
        stats_text = f"📊 *Твоя подробная статистика*\n"
        stats_text += f"━━━━━━━━━━━━━━━━━━━━\n\n"
        stats_text += f"👤 *Пользователь:* {user_name}\n"
        stats_text += f"📅 *Последняя активность:* {last_active_date}\n\n"
        stats_text += f"📈 *Общие показатели:*\n"
        stats_text += f"• Пройдено тестов: *{total_tests}*\n"
        stats_text += f"• Всего вопросов: *{total_questions}*\n"
        stats_text += f"• Правильных ответов: *{total_correct}*\n"
        stats_text += f"• Общая точность: *{avg_percentage:.1f}%*\n\n"
        
        if summary["topic_stats"] and len(summary["topic_stats"]) > 0:
            stats_text += f"📋 *Статистика по темам:*\n"
            for topic_data in summary["topic_stats"]:
                if len(topic_data) >= 5:
                    topic_name_val = topic_data[0]
                    tests_count = topic_data[1] if topic_data[1] is not None else 0
                    total_q = topic_data[2] if topic_data[2] is not None else 0
                    correct_q = topic_data[3] if topic_data[3] is not None else 0
                    avg_perc = topic_data[4] if topic_data[4] is not None else 0
                    stats_text += f"\n• *{topic_name_val}*\n"
                    stats_text += f"  Тестов: {tests_count} | Вопросов: {total_q}\n"
                    stats_text += f"  Правильно: {correct_q} ({avg_perc:.1f}%)\n"
        
        if summary["recent_tests"] and len(summary["recent_tests"]) > 0:
            stats_text += f"\n📋 *Последние 5 тестов:*\n"
            for test in summary["recent_tests"]:
                if len(test) >= 6:
                    topic = test[0]
                    diff = test[1] if test[1] is not None else 1
                    correct = test[2] if test[2] is not None else 0
                    total = test[3] if test[3] is not None else 0
                    perc = test[4] if test[4] is not None else 0
                    timestamp = test[5]
                    try:
                        date = datetime.fromisoformat(timestamp).strftime("%d.%m.%Y")
                    except:
                        date = str(timestamp)[:10] if timestamp else "неизвестно"
                    diff_emoji = get_difficulty_emoji(diff)
                    stats_text += f"\n• {date} | {topic} {diff_emoji}\n"
                    stats_text += f"  {correct}/{total} ({perc:.1f}%)\n"
        
        keyboard = [
            [InlineKeyboardButton("🏆 Достижения", callback_data="show_achievements")],
            [InlineKeyboardButton("🌟 Таблица лидеров", callback_data="show_leaderboard")],
            [InlineKeyboardButton("🔙 На главную", callback_data="back_to_main")]
        ]
        
        await query.edit_message_text(
            stats_text,
            parse_mode='Markdown',
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        
    except Exception as e:
        print(f"❌ Ошибка в show_detailed_stats: {e}")
        await query.message.reply_text("😕 Произошла ошибка при загрузке статистики.")

async def show_achievements(query, context):
    try:
        user_id = query.from_user.id
        user_name = query.from_user.first_name
        print(f"🏆 show_achievements вызвана для пользователя {user_name} (ID: {user_id})")
        
        achievements = database.get_achievements(user_id)
        print(f"🏆 Получено достижений: {len(achievements)}")
        
        text = "🏆 *Твои достижения*\n"
        text += "━━━━━━━━━━━━━━━━━━━━\n\n"
        
        if not achievements or len(achievements) == 0:
            text += "📭 У тебя пока нет достижений.\n\n"
            text += "Пройди больше тестов, чтобы получить первые награды! 💪"
        else:
            for name, date in achievements:
                try:
                    achieved_date = datetime.fromisoformat(date).strftime("%d.%m.%Y")
                except:
                    achieved_date = str(date)[:10] if date else "неизвестно"
                text += f"• {name} — *{achieved_date}*\n"
        
        keyboard = [
            [InlineKeyboardButton("📊 Моя статистика", callback_data="show_stats")],
            [InlineKeyboardButton("🔙 На главную", callback_data="back_to_main")]
        ]
        
        await query.edit_message_text(
            text,
            parse_mode='Markdown',
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        
    except Exception as e:
        print(f"❌ Ошибка в show_achievements: {e}")
        await query.message.reply_text("😕 Произошла ошибка при загрузке достижений.")

async def show_leaderboard(query, context):
    try:
        leaders = database.get_leaderboard(10)
        
        text = "🌟 *Таблица лидеров*\n"
        text += "━━━━━━━━━━━━━━━━━━━━\n\n"
        
        if not leaders:
            text += "Пока нет участников в таблице лидеров.\nСтань первым! 🏆"
        else:
            for idx, (name, tests, correct, total, avg) in enumerate(leaders, 1):
                medal = {1: "🥇", 2: "🥈", 3: "🥉"}.get(idx, f"{idx}.")
                text += f"{medal} *{name}*\n"
                text += f"   📊 Тестов: {tests} | Точность: {avg}%\n"
                text += f"   ✅ {correct}/{total} правильных ответов\n\n"
        
        topics = database.get_topics()
        keyboard = []
        
        for topic_id_val, topic_name_val in topics:
            keyboard.append([InlineKeyboardButton(f"📌 {topic_name_val}", callback_data=f"topic_leaderboard_{topic_id_val}")])
        
        keyboard.append([InlineKeyboardButton("🔙 На главную", callback_data="back_to_main")])
        
        await query.edit_message_text(text, parse_mode='Markdown', reply_markup=InlineKeyboardMarkup(keyboard))
    except Exception as e:
        print(f"❌ Ошибка в show_leaderboard: {e}")
        await query.message.reply_text("😕 Произошла ошибка при загрузке таблицы лидеров.")

async def show_topic_leaderboard(query, context):
    try:
        topic_id_val = int(query.data.split("_")[2])
        topics = dict(database.get_topics())
        topic_name_val = topics.get(topic_id_val, "Неизвестная тема")
        
        leaders = database.get_topic_leaderboard(topic_id_val, 10)
        
        text = f"🌟 *Таблица лидеров по теме: {topic_name_val}*\n"
        text += "━━━━━━━━━━━━━━━━━━━━\n\n"
        
        if not leaders:
            text += "Пока нет участников по этой теме.\nСтань первым! 🏆"
        else:
            for idx, (name, tests, correct, total, avg, best) in enumerate(leaders, 1):
                medal = {1: "🥇", 2: "🥈", 3: "🥉"}.get(idx, f"{idx}.")
                text += f"{medal} *{name}*\n"
                text += f"   📊 Тестов: {tests} | Точность: {avg}%\n"
                text += f"   ✅ {correct}/{total} правильных\n"
                text += f"   🎯 Лучший результат: {best}/5\n\n"
        
        keyboard = [
            [InlineKeyboardButton("🌟 Общая таблица", callback_data="show_leaderboard")],
            [InlineKeyboardButton("🔙 На главную", callback_data="back_to_main")]
        ]
        
        await query.edit_message_text(text, parse_mode='Markdown', reply_markup=InlineKeyboardMarkup(keyboard))
    except Exception as e:
        print(f"❌ Ошибка в show_topic_leaderboard: {e}")
        await query.message.reply_text("😕 Произошла ошибка при загрузке таблицы лидеров.")

async def get_stats_text(user_id, user_name):
    try:
        summary = database.get_user_summary(user_id)
        
        if not summary or not summary["user_stats"] or summary["user_stats"][0] == 0 or summary["user_stats"][0] is None:
            return "📊 *Твоя статистика*\n\n📭 У тебя пока нет пройденных тестов.\n\nНачни своё первое путешествие в мир знаний! ✨"
        
        user_stats = summary["user_stats"]
        total_tests = user_stats[0] if user_stats[0] is not None else 0
        total_questions = user_stats[1] if user_stats[1] is not None else 0
        total_correct = user_stats[2] if user_stats[2] is not None else 0
        avg_percentage = user_stats[3] if user_stats[3] is not None else 0
        last_active = user_stats[4] if len(user_stats) > 4 else None
        
        if last_active:
            try:
                last_active_date = datetime.fromisoformat(last_active).strftime("%d.%m.%Y %H:%M")
            except:
                last_active_date = str(last_active)
        else:
            last_active_date = "неизвестно"
        
        stats_text = f"📊 *Твоя подробная статистика*\n"
        stats_text += f"━━━━━━━━━━━━━━━━━━━━\n\n"
        stats_text += f"👤 *Пользователь:* {user_name}\n"
        stats_text += f"📅 *Последняя активность:* {last_active_date}\n\n"
        stats_text += f"📈 *Общие показатели:*\n"
        stats_text += f"• Пройдено тестов: *{total_tests}*\n"
        stats_text += f"• Всего вопросов: *{total_questions}*\n"
        stats_text += f"• Правильных ответов: *{total_correct}*\n"
        stats_text += f"• Общая точность: *{avg_percentage:.1f}%*\n\n"
        
        if summary["topic_stats"] and len(summary["topic_stats"]) > 0:
            stats_text += f"📋 *Статистика по темам:*\n"
            for topic_data in summary["topic_stats"]:
                if len(topic_data) >= 5:
                    topic_name_val = topic_data[0]
                    tests_count = topic_data[1] if topic_data[1] is not None else 0
                    total_q = topic_data[2] if topic_data[2] is not None else 0
                    correct_q = topic_data[3] if topic_data[3] is not None else 0
                    avg_perc = topic_data[4] if topic_data[4] is not None else 0
                    stats_text += f"\n• *{topic_name_val}*\n"
                    stats_text += f"  Тестов: {tests_count} | Вопросов: {total_q}\n"
                    stats_text += f"  Правильно: {correct_q} ({avg_perc:.1f}%)\n"
        
        if summary["recent_tests"] and len(summary["recent_tests"]) > 0:
            stats_text += f"\n📋 *Последние 5 тестов:*\n"
            for test in summary["recent_tests"]:
                if len(test) >= 6:
                    topic = test[0]
                    diff = test[1] if test[1] is not None else 1
                    correct = test[2] if test[2] is not None else 0
                    total = test[3] if test[3] is not None else 0
                    perc = test[4] if test[4] is not None else 0
                    timestamp = test[5]
                    try:
                        date = datetime.fromisoformat(timestamp).strftime("%d.%m.%Y")
                    except:
                        date = str(timestamp)[:10] if timestamp else "неизвестно"
                    diff_emoji = get_difficulty_emoji(diff)
                    stats_text += f"\n• {date} | {topic} {diff_emoji}\n"
                    stats_text += f"  {correct}/{total} ({perc:.1f}%)\n"
        
        return stats_text
        
    except Exception as e:
        print(f"❌ Ошибка в get_stats_text: {e}")
        return "📊 *Твоя статистика*\n\n😕 Произошла ошибка при загрузке статистики."

async def select_topic(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    topic_id_val = int(query.data.split("_")[1])
    
    topics = database.get_topics()
    topic_name_val = next((t[1] for t in topics if t[0] == topic_id_val), "Выбранная тема")
    
    context.user_data["topic_id"] = topic_id_val
    context.user_data["topic_name"] = topic_name_val
    
    print(f"📌 Выбрана тема: {topic_name_val} (ID: {topic_id_val})")
    
    keyboard = [["🥉 Легко", "🥈 Средне", "🥇 Сложно"], ["🔙 Назад к темам"]]
    markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True, input_field_placeholder="Выбери уровень сложности...")
    
    await query.message.reply_text(f"🎯 *Отлично!* Ты выбрал тему:\n\n📌 *{topic_name_val}*\n\nТеперь определись с уровнем сложности:\n\n• 🥉 *Легко* — базовые факты и понятия\n• 🥈 *Средне* — вопросы на понимание\n• 🥇 *Сложно* — углубленные знания и анализ\n\nИспользуй кнопки ниже 👇", parse_mode='Markdown', reply_markup=markup)

async def handle_difficulty_or_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = update.message.from_user.id
    user_name = update.message.from_user.first_name
    
    try:
        print(f"📝 handle_difficulty_or_choice: пользователь {user_name} (ID: {user_id}) выбрал '{text}'")
        
        if text == "🔄 Пройти новый тест":
            await start(update, context)
        elif text == "📊 Посмотреть статистику":
            print(f"📊 Запрос статистики от пользователя {user_name} (ID: {user_id})")
            summary = database.get_user_summary(user_id)
            if not summary or not summary["user_stats"] or summary["user_stats"][0] == 0 or summary["user_stats"][0] is None:
                keyboard = [["🔄 Пройти новый тест"], ["🚪 Завершить работу"]]
                markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
                await update.message.reply_text(
                    "📊 *Твоя статистика*\n\n📭 У тебя пока нет пройденных тестов.\n\nНачни своё первое путешествие в мир знаний! ✨",
                    parse_mode='Markdown',
                    reply_markup=markup
                )
            else:
                stats_text = await get_stats_text(user_id, user_name)
                keyboard = [["🔄 Пройти новый тест"], ["🏆 Мои достижения"], ["🌟 Таблица лидеров"], ["🚪 Завершить работу"]]
                markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
                await update.message.reply_text(stats_text, parse_mode='Markdown', reply_markup=markup)
        elif text == "🏆 Мои достижения":
            print(f"🏆 Запрос достижений от пользователя {user_name} (ID: {user_id})")
            achievements = database.get_achievements(user_id)
            text = "🏆 *Твои достижения*\n━━━━━━━━━━━━━━━━━━━━\n\n"
            if not achievements or len(achievements) == 0:
                text += "📭 У тебя пока нет достижений.\n\nПройди больше тестов, чтобы получить первые награды! 💪"
            else:
                for name, date in achievements:
                    try:
                        achieved_date = datetime.fromisoformat(date).strftime("%d.%m.%Y")
                    except:
                        achieved_date = str(date)[:10] if date else "неизвестно"
                    text += f"• {name} — *{achieved_date}*\n"
            keyboard = [["🔄 Пройти новый тест"], ["📊 Посмотреть статистику"], ["🚪 Завершить работу"]]
            markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
            await update.message.reply_text(text, parse_mode='Markdown', reply_markup=markup)
        elif text == "🌟 Таблица лидеров":
            leaders = database.get_leaderboard(10)
            text = "🌟 *Таблица лидеров*\n━━━━━━━━━━━━━━━━━━━━\n\n"
            if not leaders:
                text += "Пока нет участников в таблице лидеров.\nСтань первым! 🏆"
            else:
                for idx, (name, tests, correct, total, avg) in enumerate(leaders, 1):
                    medal = {1: "🥇", 2: "🥈", 3: "🥉"}.get(idx, f"{idx}.")
                    text += f"{medal} *{name}*\n"
                    text += f"   📊 Тестов: {tests} | Точность: {avg}%\n"
                    text += f"   ✅ {correct}/{total} правильных ответов\n\n"
            keyboard = [["🔄 Пройти новый тест"], ["📊 Посмотреть статистику"], ["🏆 Мои достижения"], ["🚪 Завершить работу"]]
            markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
            await update.message.reply_text(text, parse_mode='Markdown', reply_markup=markup)
        elif text == "🚪 Завершить работу":
            await update.message.reply_text("👋 *Спасибо за игру!*\n\nЕсли захочешь снова проверить свои знания — просто введи команду /start\n\nДо новых встреч в мире знаний Мурманской области! 🌌", parse_mode='Markdown', reply_markup=ReplyKeyboardRemove())
        elif text in ["🥉 Легко", "🥈 Средне", "🥇 Сложно"]:
            await select_difficulty(update, context)
        elif text == "🔙 Назад к темам":
            await start(update, context)
        else:
            if "questions" in context.user_data and context.user_data.get("current_index", 0) < len(context.user_data.get("questions", [])):
                await update.message.reply_text("🤔 Пожалуйста, используй кнопки для ответа на вопрос.", reply_markup=ReplyKeyboardRemove())
            else:
                keyboard = [["🔄 Пройти новый тест"], ["📊 Посмотреть статистику"], ["🏆 Мои достижения"], ["🌟 Таблица лидеров"], ["🚪 Завершить работу"]]
                markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True, input_field_placeholder="Выбери действие...")
                await update.message.reply_text("🤔 Пожалуйста, выбери действие с помощью кнопок ниже 👇", reply_markup=markup)
    except Exception as e:
        logger.error(f"Ошибка в handle_difficulty_or_choice: {e}")

async def select_difficulty(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    
    difficulty_map = {"🥉 Легко": 1, "🥈 Средне": 2, "🥇 Сложно": 3}
    difficulty = difficulty_map[text]
    
    context.user_data["difficulty"] = difficulty
    topic_id_val = context.user_data["topic_id"]
    topic_name_val = context.user_data["topic_name"]
    
    context.user_data["user_id"] = update.message.from_user.id
    context.user_data["user_name"] = update.message.from_user.first_name
    
    difficulty_names = {1: "🥉 Легкий", 2: "🥈 Средний", 3: "🥇 Сложный"}
    
    print(f"🎯 Выбрана сложность: {difficulty_names[difficulty]} для темы {topic_name_val}")
    print(f"👤 ID пользователя сохранен в контексте: {context.user_data['user_id']}")
    
    await update.message.reply_text(f"🔄 *Готовлю вопросы...*\n\n📚 Тема: *{topic_name_val}*\n⚡ Уровень: *{difficulty_names[difficulty]}*\n\n⏳ _Подбираю интересные вопросы..._", parse_mode='Markdown')
    
    questions = database.get_questions(topic_id_val, difficulty)
    
    if not questions:
        await update.message.reply_text("❌ В выбранной теме пока нет вопросов этого уровня сложности.\nПопробуй выбрать другую тему или уровень.", reply_markup=ReplyKeyboardRemove())
        await start(update, context)
        return
    
    random.shuffle(questions)
    context.user_data["questions"] = questions[:5]
    context.user_data["current_index"] = 0
    context.user_data["correct_count"] = 0
    
    print(f"📚 Загружено {len(context.user_data['questions'])} вопросов")
    
    await update.message.reply_text("✅ *Готово!* Тест начинается...\n\n📝 Всего вопросов: *5*\n🎯 Цель: ответить правильно на максимальное количество!\n\nУдачи! 🍀", parse_mode='Markdown', reply_markup=ReplyKeyboardRemove())
    
    await asyncio.sleep(1.5)
    await show_question(update.message, context)

async def show_question(message, context):
    print(f"❓ show_question вызвана")
    questions = context.user_data.get("questions", [])
    index = context.user_data.get("current_index", 0)
    
    print(f"   questions: {len(questions)}, index: {index}")
    
    if index >= len(questions):
        print(f"   🏁 ВЫЗЫВАЕМ finish_test из show_question")
        await finish_test(message, context)
        return
    
    q = questions[index]
    
    answers = [q[4], q[5], q[6]]
    random.shuffle(answers)
    
    context.user_data["answer_map"] = {str(i): ans for i, ans in enumerate(answers)}
    context.user_data["current_question"] = q
    
    keyboard = []
    answer_emojis = ["🅰️", "🅱️", "🇨"]
    
    for i, answer in enumerate(answers):
        button = InlineKeyboardButton(f"{answer_emojis[i]} {answer}", callback_data=f"answer_{i}")
        keyboard.append([button])
    
    question_number = index + 1
    total_questions = len(questions)
    
    question_text = f"*Вопрос {question_number}/{total_questions}*\n━━━━━━━━━━━━━━━━━━━━\n\n📝 {q[3]}\n\n*Выбери правильный ответ:*"
    
    print(f"📝 Показан вопрос {question_number}/{total_questions}")
    
    await message.reply_text(question_text, parse_mode='Markdown', reply_markup=InlineKeyboardMarkup(keyboard))

async def handle_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    user_name = query.from_user.first_name
    
    print(f"✏️ handle_answer вызвана для пользователя {user_name} (ID: {user_id})")
    print(f"   callback_data: {query.data}")
    
    try:
        selected_idx = int(query.data.split("_")[1])
        
        q = context.user_data.get("current_question")
        if q is None:
            print("❌ Ошибка: current_question не найден в контексте")
            await query.answer()
            return
            
        answer_map = context.user_data.get("answer_map", {})
        
        user_answer = answer_map.get(str(selected_idx))
        correct_answer = q[4]
        
        question_number = context.user_data.get("current_index", 0) + 1
        
        if user_answer == correct_answer:
            context.user_data["correct_count"] = context.user_data.get("correct_count", 0) + 1
            result_emoji = "✅"
            result_text = "*Верно!* 🎉"
            print(f"✅ Ответ правильный")
        else:
            result_emoji = "❌"
            result_text = "*Неверно*"
            print(f"❌ Ответ неправильный")
        
        result_message = f"{result_emoji} {result_text}\n\n🏆 *Твой ответ:* {user_answer}\n🎯 *Правильный ответ:* {correct_answer}\n\n💡 *Пояснение:*\n{q[7]}\n\n━━━━━━━━━━━━━━━━━━━━\n📊 *Текущий счёт:* {context.user_data.get('correct_count', 0)}/{question_number}\n"
        
        await query.message.reply_text(result_message, parse_mode='Markdown')
        
        context.user_data["current_index"] += 1
        print(f"➡️ Переход к следующему вопросу, индекс теперь {context.user_data['current_index']}")
        
        await asyncio.sleep(2)
        await show_question(query.message, context)
    except Exception as e:
        logger.error(f"Ошибка в handle_answer: {e}")
    finally:
        await query.answer()

async def finish_test(message, context):
    print("="*50)
    print("🏁 FINISH_TEST ВЫЗВАНА!")
    
    total = len(context.user_data.get("questions", []))
    correct = context.user_data.get("correct_count", 0)
    topic_id_val = context.user_data.get("topic_id")
    topic_name_val = context.user_data.get("topic_name")
    difficulty = context.user_data.get("difficulty")
    
    user_id = context.user_data.get("user_id")
    user_name = context.user_data.get("user_name")

    print(f"👤 Пользователь из контекста: {user_name} (ID: {user_id})")
    print(f"📊 Результаты: правильно {correct} из {total}")
    print(f"📌 Тема: {topic_name_val} (ID: {topic_id_val})")
    print(f"⚡ Сложность: {difficulty}")
    print(f"📦 context.user_data: {context.user_data}")
    print("="*50)

    if topic_id_val is not None and difficulty is not None and user_id is not None:
        print(f"💾 ВЫЗОВ save_stat:")
        print(f"   user_id={user_id}")
        print(f"   user_name={user_name}")
        print(f"   topic_id={topic_id_val}")
        print(f"   topic_name={topic_name_val}")
        print(f"   difficulty={difficulty}")
        print(f"   correct={correct}")
        print(f"   total={total}")
        
        success = database.save_stat(
            user_id=user_id,
            user_name=user_name,
            topic_id=topic_id_val,
            topic_name=topic_name_val,
            difficulty=difficulty,
            correct=correct,
            total=total
        )
        
        if success:
            print(f"✅ save_stat ВЕРНУЛ True")
        else:
            print(f"❌ save_stat ВЕРНУЛ False")
    else:
        print(f"⚠️ Неполные данные: topic_id={topic_id_val}, difficulty={difficulty}, user_id={user_id}")

    percentage = (correct / total * 100) if total > 0 else 0
    
    if percentage >= 90:
        rating = "🏅 *Отлично!* Ты настоящий эксперт!"
        rating_emoji = "🌟"
    elif percentage >= 70:
        rating = "🎖️ *Хорошо!* Отличный результат!"
        rating_emoji = "👍"
    elif percentage >= 50:
        rating = "📚 *Неплохо!* Есть что повторить."
        rating_emoji = "🤔"
    else:
        rating = "📖 *Есть над чем поработать!*"
        rating_emoji = "💪"
    
    result_text = f"🏁 *Тест завершён!*\n━━━━━━━━━━━━━━━━━━━━\n\n📊 *Результаты:*\n• Правильных ответов: *{correct}/{total}*\n• Процент правильных: *{percentage:.1f}%*\n• Тема: *{topic_name_val}*\n• Уровень сложности: *{['Легкий', 'Средний', 'Сложный'][difficulty-1]}*\n\n{rating_emoji} {rating}\n\nЧто будем делать дальше? 👇"
    
    keyboard = [["🔄 Пройти новый тест"], ["📊 Посмотреть статистику"], ["🏆 Мои достижения"], ["🌟 Таблица лидеров"], ["🚪 Завершить работу"]]
    
    markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True, input_field_placeholder="Выбери действие...")
    
    await message.reply_text(result_text, parse_mode='Markdown', reply_markup=markup)

    context.user_data.pop("questions", None)
    context.user_data.pop("current_index", None)
    context.user_data.pop("correct_count", None)
    context.user_data.pop("current_question", None)
    context.user_data.pop("answer_map", None)
    
    print(f"🧹 Данные теста очищены, user_id {user_id} сохранен в контексте")
    print("="*50)

async def admin_panel(query, context):
    if not is_admin(query.from_user.id):
        await query.message.reply_text("⛔ У вас нет доступа к админ-панели.")
        return
    
    keyboard = [
        [InlineKeyboardButton("➕ Добавить вопрос", callback_data="admin_add_question")],
        [InlineKeyboardButton("📋 Просмотреть вопросы", callback_data="admin_view_questions")],
        [InlineKeyboardButton("📊 Статистика бота", callback_data="admin_stats")],
        [InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")]
    ]
    
    markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text("⚙️ *Админ-панель*\n\nВыберите действие:", parse_mode='Markdown', reply_markup=markup)

async def admin_add_question_start(query, context):
    if not is_admin(query.from_user.id):
        await query.answer()
        return ConversationHandler.END
    
    context.user_data.pop("adding_question", None)
    context.user_data["adding_question"] = {}
    
    await query.edit_message_text("➕ *Добавление нового вопроса*\n\nВведите *название темы* для вопроса:", parse_mode='Markdown')
    return ADDING_TOPIC

async def admin_handle_topic_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    topic = update.message.text.strip()
    context.user_data["adding_question"]["topic"] = topic
    
    keyboard = [["🥉 Легкий (1)"], ["🥈 Средний (2)"], ["🥇 Сложный (3)"], ["🔙 Отмена"]]
    markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=True)
    
    await update.message.reply_text("Выберите *уровень сложности*:", parse_mode='Markdown', reply_markup=markup)
    
    return ADDING_DIFFICULTY

async def admin_handle_difficulty_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    
    if text == "🔙 Отмена":
        await cancel_addition(update, context)
        return ConversationHandler.END
    
    difficulty_map = {"🥉 Легкий (1)": 1, "🥈 Средний (2)": 2, "🥇 Сложный (3)": 3}
    
    if text not in difficulty_map:
        await update.message.reply_text("Пожалуйста, выберите уровень из предложенных вариантов.")
        return ADDING_DIFFICULTY
    
    context.user_data["adding_question"]["difficulty"] = difficulty_map[text]
    
    await update.message.reply_text("Введите *текст вопроса*:", parse_mode='Markdown', reply_markup=ReplyKeyboardRemove())
    
    return ADDING_QUESTION

async def admin_handle_question_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    question = update.message.text.strip()
    context.user_data["adding_question"]["question"] = question
    
    await update.message.reply_text("Введите *правильный ответ*:", parse_mode='Markdown')
    
    return ADDING_CORRECT

async def admin_handle_correct_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    correct = update.message.text.strip()
    context.user_data["adding_question"]["correct"] = correct
    
    await update.message.reply_text("Введите *первый неправильный ответ*:", parse_mode='Markdown')
    
    return ADDING_WRONG1

async def admin_handle_wrong1_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    wrong1 = update.message.text.strip()
    context.user_data["adding_question"]["wrong1"] = wrong1
    
    await update.message.reply_text("Введите *второй неправильный ответ*:", parse_mode='Markdown')
    
    return ADDING_WRONG2

async def admin_handle_wrong2_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    wrong2 = update.message.text.strip()
    context.user_data["adding_question"]["wrong2"] = wrong2
    
    await update.message.reply_text("Введите *пояснение* к ответу:", parse_mode='Markdown')
    
    return ADDING_EXPLANATION

async def admin_handle_explanation_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    explanation = update.message.text.strip()
    data = context.user_data["adding_question"]

    data["explanation"] = explanation

    await update.message.reply_text("⏳ Сохраняю вопрос...", reply_markup=ReplyKeyboardRemove())
    success = database.add_question(
        topic_name=data["topic"],
        difficulty=data["difficulty"],
        question=data["question"],
        correct_answer=data["correct"],
        wrong1=data["wrong1"],
        wrong2=data["wrong2"],
        explanation=explanation
    )
    
    if success:
        await update.message.reply_text(f"✅ *Вопрос успешно добавлен!*\n\n📌 *Тема:* {data['topic']}\n⚡ *Сложность:* {get_difficulty_name(data['difficulty'])}\n📝 *Вопрос:* {data['question']}\n✅ *Правильный ответ:* {data['correct']}\n❌ *Неверные ответы:* {data['wrong1']}, {data['wrong2']}\n💡 *Пояснение:* {explanation}", parse_mode='Markdown')
    else:
        await update.message.reply_text("❌ *Ошибка при добавлении вопроса*\nПожалуйста, проверьте данные и попробуйте снова.", parse_mode='Markdown')
    keyboard = [
        [InlineKeyboardButton("➕ Добавить ещё вопрос", callback_data="admin_add_question")],
        [InlineKeyboardButton("🔙 В админ-панель", callback_data="admin_panel")]
    ]
    markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text("Выберите действие:", reply_markup=markup)

    context.user_data.pop("adding_question", None)
    
    return ConversationHandler.END

async def cancel_addition(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("adding_question", None)
    await update.message.reply_text("❌ Добавление вопроса отменено.", reply_markup=ReplyKeyboardRemove())
    keyboard = [[InlineKeyboardButton("🔙 В админ-панель", callback_data="admin_panel")]]
    markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text("Выберите действие:", reply_markup=markup)
    
    return ConversationHandler.END

async def cancel_addition_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    context.user_data.pop("adding_question", None)
    
    keyboard = [[InlineKeyboardButton("🔙 В админ-панель", callback_data="admin_panel")]]
    markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text("❌ Добавление вопроса отменено.", reply_markup=markup)
    
    return ConversationHandler.END

async def admin_show_stats(query, context):
    if not is_admin(query.from_user.id):
        return
    
    stats = database.get_admin_stats()
    
    text = "📊 *Статистика бота*\n━━━━━━━━━━━━━━━━━━━━\n\n"
    text += f"👥 *Пользователей:* {stats.get('total_users', 0)}\n"
    text += f"📝 *Всего тестов:* {stats.get('total_tests', 0)}\n"
    text += f"❓ *Вопросов в базе:* {stats.get('total_questions', 0)}\n"
    text += f"📈 *Средняя точность:* {stats.get('avg_percentage', 0)}%\n\n"
    
    if stats.get('tests_by_topic'):
        text += "📋 *Тесты по темам:*\n"
        for topic, count in stats['tests_by_topic']:
            text += f"• {topic}: {count}\n"
    
    if stats.get('daily_activity'):
        text += "\n📅 *Активность за 7 дней:*\n"
        for date, count in stats['daily_activity']:
            text += f"• {date}: {count} тестов\n"
    
    keyboard = [[InlineKeyboardButton("🔙 В админ-панель", callback_data="admin_panel")]]
    
    await query.edit_message_text(text, parse_mode='Markdown', reply_markup=InlineKeyboardMarkup(keyboard))

async def admin_view_topics(query, context):
    if not is_admin(query.from_user.id):
        return
    
    topics = database.get_all_topics_with_counts()
    
    if not topics:
        await query.edit_message_text("📭 В базе данных нет тем.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data="admin_panel")]]))
        return
    
    text = "📋 *Список тем*\n\n"
    keyboard = []
    
    for topic_id_val, name, easy, medium, hard in topics:
        text += f"• *{name}*\n  🥉 Легких: {easy} | 🥈 Средних: {medium} | 🥇 Сложных: {hard}\n\n"
        keyboard.append([InlineKeyboardButton(f"📌 {name}", callback_data=f"view_topic_{topic_id_val}")])
    
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="admin_panel")])
    
    await query.edit_message_text(text, parse_mode='Markdown', reply_markup=InlineKeyboardMarkup(keyboard))

async def admin_view_topic_questions(query, context):
    if not is_admin(query.from_user.id):
        return
    
    topic_id_val = int(query.data.split("_")[2])
    questions = database.get_questions_by_topic(topic_id_val)
    
    topics = dict(database.get_topics())
    topic_name_val = topics.get(topic_id_val, "Неизвестная тема")
    
    if not questions:
        await query.edit_message_text(f"📭 В теме *{topic_name_val}* нет вопросов.", parse_mode='Markdown', reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад к темам", callback_data="admin_view_questions")]]))
        return
    
    text = f"📋 *Вопросы по теме: {topic_name_val}*\n\n"
    keyboard = []
    
    for q_id, difficulty, question, correct, wrong1, wrong2, explanation in questions[:10]:
        diff_symbol = {1: "🥉", 2: "🥈", 3: "🥇"}.get(difficulty, "📌")
        text += f"{diff_symbol} *ID {q_id}:* {question[:50]}...\n   ✅ {correct}\n\n"
        keyboard.append([InlineKeyboardButton(f"❌ Удалить вопрос #{q_id}", callback_data=f"delete_q_{q_id}")])
    
    if len(questions) > 10:
        text += f"\n*... и ещё {len(questions) - 10} вопросов*"
    
    keyboard.append([InlineKeyboardButton("🔙 Назад к темам", callback_data="admin_view_questions")])
    
    await query.edit_message_text(text, parse_mode='Markdown', reply_markup=InlineKeyboardMarkup(keyboard))

async def admin_delete_question(query, context):
    if not is_admin(query.from_user.id):
        return
    
    question_id = int(query.data.split("_")[2])
    
    success = database.delete_question(question_id)
    
    if success:
        await query.edit_message_text(f"✅ Вопрос #{question_id} успешно удален!", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад к темам", callback_data="admin_view_questions")]]))
    else:
        await query.edit_message_text(f"❌ Ошибка при удалении вопроса #{question_id}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад к темам", callback_data="admin_view_questions")]]))

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Ошибка: {context.error}")
    try:
        if update and update.effective_message:
            await update.effective_message.reply_text("😕 Произошла ошибка. Пожалуйста, попробуйте снова или используйте /start", reply_markup=ReplyKeyboardRemove())
    except Exception as e:
        logger.error(f"Ошибка при обработке ошибки: {e}")

def main():
    application = ApplicationBuilder().token(TOKEN).build()

    add_question_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(admin_add_question_start, pattern="^admin_add_question$")],
        states={
            ADDING_TOPIC: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_handle_topic_input)],
            ADDING_DIFFICULTY: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_handle_difficulty_input)],
            ADDING_QUESTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_handle_question_input)],
            ADDING_CORRECT: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_handle_correct_input)],
            ADDING_WRONG1: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_handle_wrong1_input)],
            ADDING_WRONG2: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_handle_wrong2_input)],
            ADDING_EXPLANATION: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_handle_explanation_input)],
        },
        fallbacks=[
            CommandHandler("cancel", cancel_addition),
            CallbackQueryHandler(cancel_addition_callback, pattern="^admin_panel$")
        ],
        name="add_question_conversation",
        persistent=False,
        per_user=True,
        per_chat=True,
        allow_reentry=True
    )

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("admin", admin_panel))
    application.add_handler(add_question_conv)  
    application.add_handler(CallbackQueryHandler(handle_callback))  
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_difficulty_or_choice))
    
    application.add_error_handler(error_handler)
    
    print("🤖 Бот Beyond the Circle запускается...")
    print("⚡ Пытаюсь подключиться к Telegram...")
    print(f"👑 Администраторы: {ADMIN_IDS}")
    
    try:
        application.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)
    except Exception as e:
        logger.error(f"Критическая ошибка при запуске бота: {e}")
        print(f"❌ Не удалось запустить бота: {e}")

if __name__ == "__main__":
    main()