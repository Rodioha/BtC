
import os

TOKEN = "8586997630:AAGAh5RmGfg4R_MsFd0PUqqpii1jR2k1fgA"
ADMIN_IDS = [1201223452]  # Замените на свой Telegram ID

# Абсолютный путь к файлу базы данных
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "quiz.db")

print(f"📁 База данных будет создана по пути: {DB_PATH}")