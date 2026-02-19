import sqlite3
import os
from config import DB_PATH
from questions_data import QUESTIONS_DATA
from datetime import datetime

def init_db():
    try:
        db_dir = os.path.dirname(DB_PATH)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir)
        
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        cursor.execute("PRAGMA foreign_keys = ON")

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                user_name TEXT NOT NULL,
                first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS topics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic_id INTEGER NOT NULL,
                difficulty INTEGER NOT NULL CHECK(difficulty IN (1,2,3)),
                question TEXT NOT NULL,
                correct_answer TEXT NOT NULL,
                wrong1 TEXT NOT NULL,
                wrong2 TEXT NOT NULL,
                explanation TEXT,
                image_url TEXT,
                FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                user_name TEXT NOT NULL,
                topic_id INTEGER NOT NULL,
                topic_name TEXT NOT NULL,
                difficulty INTEGER NOT NULL,
                correct INTEGER NOT NULL,
                total INTEGER NOT NULL,
                percentage REAL NOT NULL,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_stats (
                user_id INTEGER PRIMARY KEY,
                user_name TEXT NOT NULL,
                total_tests INTEGER DEFAULT 0,
                total_questions INTEGER DEFAULT 0,
                total_correct INTEGER DEFAULT 0,
                avg_percentage REAL DEFAULT 0,
                last_active TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS topic_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                topic_id INTEGER NOT NULL,
                topic_name TEXT NOT NULL,
                tests_count INTEGER DEFAULT 0,
                total_questions INTEGER DEFAULT 0,
                correct_answers INTEGER DEFAULT 0,
                avg_percentage REAL DEFAULT 0,
                best_score INTEGER DEFAULT 0,
                last_attempt TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE,
                UNIQUE(user_id, topic_id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS achievements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                achievement_type TEXT NOT NULL,
                achievement_name TEXT NOT NULL,
                achieved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            )
        """)

        cursor.execute("CREATE INDEX IF NOT EXISTS idx_stats_user_id ON stats(user_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_stats_topic_id ON stats(topic_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_stats_timestamp ON stats(timestamp)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_achievements_user_id ON achievements(user_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_topic_stats_user_id ON topic_stats(user_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_topic_stats_topic_id ON topic_stats(topic_id)")

        load_topics_and_questions(cursor)
        
        conn.commit()
        conn.close()
        print("✅ База данных инициализирована")
        return True
        
    except Exception as e:
        print(f"❌ Ошибка при инициализации БД: {e}")
        return False

def register_user(user_id, user_name):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        timestamp = datetime.now().isoformat()
        
        print(f"👤 Регистрация пользователя: {user_name} (ID: {user_id})")

        cursor.execute("SELECT user_id, user_name FROM users WHERE user_id = ?", (user_id,))
        existing_user = cursor.fetchone()
        
        if existing_user:
            print(f"👤 Пользователь уже существует: {existing_user[1]}")
            
            cursor.execute("""
                UPDATE users 
                SET last_active = ?, user_name = ?
                WHERE user_id = ?
            """, (timestamp, user_name, user_id))
            print(f"👤 Обновлено время активности для {user_name}")
        else:
            cursor.execute("""
                INSERT INTO users (user_id, user_name, first_seen, last_active)
                VALUES (?, ?, ?, ?)
            """, (user_id, user_name, timestamp, timestamp))
            print(f"👤 Создан новый пользователь: {user_name}")
        
        conn.commit()

        cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        user_data = cursor.fetchone()
        print(f"👤 Данные в БД: {user_data}")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Ошибка при регистрации пользователя: {e}")
        return False

def load_topics_and_questions(cursor):
    for topic_name in QUESTIONS_DATA.keys():
        cursor.execute("INSERT OR IGNORE INTO topics (name) VALUES (?)", (topic_name,))

    cursor.execute("SELECT id, name FROM topics")
    topic_ids = {name: id for id, name in cursor.fetchall()}

    cursor.execute("SELECT COUNT(*) FROM questions")
    if cursor.fetchone()[0] > 0:
        print("📚 Вопросы уже загружены")
        return

    questions_loaded = 0
    for topic_name, difficulties in QUESTIONS_DATA.items():
        topic_id = topic_ids.get(topic_name)
        if not topic_id:
            continue
            
        for difficulty, questions in difficulties.items():
            for q in questions:
                cursor.execute("""
                    INSERT INTO questions 
                    (topic_id, difficulty, question, correct_answer, wrong1, wrong2, explanation)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    topic_id,
                    difficulty,
                    q["question"],
                    q["correct"],
                    q["answers"][1] if len(q["answers"]) > 1 else "",
                    q["answers"][2] if len(q["answers"]) > 2 else "",
                    q["explanation"]
                ))
                questions_loaded += 1
    
    print(f"📚 Загружено {questions_loaded} вопросов")

def get_topics():
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM topics ORDER BY id")
        data = cursor.fetchall()
        conn.close()
        return data
    except Exception as e:
        print(f"❌ Ошибка при получении тем: {e}")
        return []

def get_questions(topic_id, difficulty):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, topic_id, difficulty, question, correct_answer, wrong1, wrong2, explanation, image_url
            FROM questions
            WHERE topic_id=? AND difficulty=?
        """, (topic_id, difficulty))
        data = cursor.fetchall()
        conn.close()
        return data
    except Exception as e:
        print(f"❌ Ошибка при получении вопросов: {e}")
        return []

def save_stat(user_id, user_name, topic_id, topic_name, difficulty, correct, total):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        percentage = (correct / total * 100) if total > 0 else 0
        timestamp = datetime.now().isoformat()
        
        print(f"💾 Сохраняем статистику: user={user_id} ({user_name}), topic={topic_name}, correct={correct}/{total}")

        cursor.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
        if not cursor.fetchone():
            print(f"⚠️ Пользователь {user_id} не найден в таблице users, создаем...")
            register_user(user_id, user_name)

        cursor.execute("""
            INSERT INTO stats 
            (user_id, user_name, topic_id, topic_name, difficulty, correct, total, percentage, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, user_name, topic_id, topic_name, difficulty, correct, total, percentage, timestamp))
        print(f"✅ Запись добавлена в stats для user_id={user_id}")

        cursor.execute("""
            INSERT INTO user_stats (user_id, user_name, total_tests, total_questions, total_correct, avg_percentage, last_active)
            VALUES (?, ?, 1, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                user_name = excluded.user_name,
                total_tests = user_stats.total_tests + 1,
                total_questions = user_stats.total_questions + excluded.total_questions,
                total_correct = user_stats.total_correct + excluded.total_correct,
                avg_percentage = (user_stats.total_correct + excluded.total_correct) * 100.0 / (user_stats.total_questions + excluded.total_questions),
                last_active = excluded.last_active
        """, (user_id, user_name, total, correct, percentage, timestamp))
        print(f"✅ user_stats обновлена для user_id={user_id}")

        cursor.execute("""
            INSERT INTO topic_stats (user_id, topic_id, topic_name, tests_count, total_questions, correct_answers, avg_percentage, best_score, last_attempt)
            VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, topic_id) DO UPDATE SET
                tests_count = topic_stats.tests_count + 1,
                total_questions = topic_stats.total_questions + excluded.total_questions,
                correct_answers = topic_stats.correct_answers + excluded.correct_answers,
                avg_percentage = (topic_stats.correct_answers + excluded.correct_answers) * 100.0 / (topic_stats.total_questions + excluded.total_questions),
                best_score = MAX(topic_stats.best_score, excluded.best_score),
                last_attempt = excluded.last_attempt
        """, (user_id, topic_id, topic_name, total, correct, percentage, correct, timestamp))
        print(f"✅ topic_stats обновлена для user_id={user_id}")

        check_and_add_achievements(cursor, user_id, user_name, correct, total, percentage)
      
        conn.commit()

        cursor.execute("SELECT COUNT(*) FROM stats WHERE user_id=?", (user_id,))
        stats_count = cursor.fetchone()[0]
        print(f"📊 Всего записей в stats для user {user_id}: {stats_count}")
        
        cursor.execute("SELECT user_id, user_name, total_tests, total_correct FROM user_stats WHERE user_id=?", (user_id,))
        user_stats_data = cursor.fetchone()
        print(f"📊 user_stats для user {user_id}: {user_stats_data}")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Ошибка при сохранении статистики: {e}")
        return False

def check_and_add_achievements(cursor, user_id, user_name, correct, total, percentage):
    cursor.execute("""
        SELECT total_tests, total_correct, total_questions 
        FROM user_stats WHERE user_id = ?
    """, (user_id,))
    stats = cursor.fetchone()
    
    if not stats:
        print(f"⚠️ user_stats не найдены для user {user_id}")
        return
    
    total_tests, total_correct, total_questions = stats
    print(f"🏆 Проверка достижений для user {user_id}: тестов={total_tests}, правильно={total_correct}")
    
    if total_tests == 1:
        cursor.execute("""
            INSERT OR IGNORE INTO achievements (user_id, achievement_type, achievement_name)
            VALUES (?, 'first_test', '🏅 Первый шаг')
        """, (user_id,))
        print(f"🏆 Добавлено достижение: Первый шаг для user {user_id}")
    
    if correct == total and total > 0:
        cursor.execute("""
            INSERT OR IGNORE INTO achievements (user_id, achievement_type, achievement_name)
            VALUES (?, 'perfect_score', '🎯 Идеальный результат')
        """, (user_id,))
        print(f"🏆 Добавлено достижение: Идеальный результат для user {user_id}")
    
    if total_tests == 5:
        cursor.execute("""
            INSERT OR IGNORE INTO achievements (user_id, achievement_type, achievement_name)
            VALUES (?, 'five_tests', '📚 Начинающий исследователь')
        """, (user_id,))
        print(f"🏆 Добавлено достижение: Начинающий исследователь для user {user_id}")
    
    if total_tests == 10:
        cursor.execute("""
            INSERT OR IGNORE INTO achievements (user_id, achievement_type, achievement_name)
            VALUES (?, 'ten_tests', '🔬 Опытный исследователь')
        """, (user_id,))
        print(f"🏆 Добавлено достижение: Опытный исследователь для user {user_id}")
    
    if total_correct >= 50:
        cursor.execute("""
            INSERT OR IGNORE INTO achievements (user_id, achievement_type, achievement_name)
            VALUES (?, 'fifty_correct', '⭐ Знаток края')
        """, (user_id,))
        print(f"🏆 Добавлено достижение: Знаток края для user {user_id}")
    
    if total_questions > 0:
        avg_percentage = (total_correct / total_questions * 100)
        if avg_percentage >= 80:
            cursor.execute("""
                INSERT OR IGNORE INTO achievements (user_id, achievement_type, achievement_name)
                VALUES (?, 'high_avg', '📈 Стабильный результат')
            """, (user_id,))
            print(f"🏆 Добавлено достижение: Стабильный результат для user {user_id}")

def get_user_summary(user_id):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        print(f"🔍 get_user_summary вызвана для user_id={user_id}")

        cursor.execute("SELECT user_id, user_name FROM users WHERE user_id = ?", (user_id,))
        user_exists = cursor.fetchone()
        print(f"👤 Пользователь существует в users: {user_exists}")

        cursor.execute("SELECT COUNT(*) FROM stats WHERE user_id=?", (user_id,))
        stats_count = cursor.fetchone()[0]
        print(f"📊 В stats {stats_count} записей для user {user_id}")
        
        if stats_count == 0:
            print(f"📭 Нет записей в stats для user {user_id}")
            conn.close()
            return {
                "user_stats": None,
                "topic_stats": [],
                "recent_tests": []
            }

        cursor.execute("""
            SELECT total_tests, total_questions, total_correct, avg_percentage, last_active
            FROM user_stats
            WHERE user_id = ?
        """, (user_id,))
        user_stats = cursor.fetchone()
        
        if user_stats:
            print(f"📊 user_stats для user {user_id}: тестов={user_stats[0]}, правильно={user_stats[2]}, процент={user_stats[3]:.1f}%")
        else:
            print(f"📊 user_stats не найдены для user {user_id}, вычисляем вручную")
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_tests,
                    SUM(total) as total_questions,
                    SUM(correct) as total_correct,
                    AVG(percentage) as avg_percentage,
                    MAX(timestamp) as last_active
                FROM stats
                WHERE user_id = ?
            """, (user_id,))
            user_stats = cursor.fetchone()
            print(f"📊 Вычисленная статистика для user {user_id}: тестов={user_stats[0]}, правильно={user_stats[2]}, процент={user_stats[3]:.1f}%")

        cursor.execute("""
            SELECT topic_name, tests_count, total_questions, correct_answers, avg_percentage, best_score
            FROM topic_stats
            WHERE user_id = ?
            ORDER BY tests_count DESC
        """, (user_id,))
        topic_stats = cursor.fetchall()
        print(f"📊 topic_stats для user {user_id}: {len(topic_stats)} записей")
        
        if not topic_stats and stats_count > 0:
            print(f"📊 topic_stats не найдены для user {user_id}, вычисляем вручную")
            cursor.execute("""
                SELECT 
                    topic_name,
                    COUNT(*) as tests_count,
                    SUM(total) as total_questions,
                    SUM(correct) as correct_answers,
                    AVG(percentage) as avg_percentage,
                    MAX(correct) as best_score
                FROM stats
                WHERE user_id = ?
                GROUP BY topic_name
                ORDER BY tests_count DESC
            """, (user_id,))
            topic_stats = cursor.fetchall()
            print(f"📊 Вычисленная topic_stats для user {user_id}: {len(topic_stats)} записей")

        cursor.execute("""
            SELECT topic_name, difficulty, correct, total, percentage, timestamp
            FROM stats
            WHERE user_id = ?
            ORDER BY timestamp DESC
            LIMIT 5
        """, (user_id,))
        recent_tests = cursor.fetchall()
        print(f"📊 recent_tests для user {user_id}: {len(recent_tests)} записей")
        
        conn.close()
        
        if user_stats and user_stats[0] is None:
            user_stats = (0, 0, 0, 0, None)
        
        return {
            "user_stats": user_stats,
            "topic_stats": topic_stats if topic_stats else [],
            "recent_tests": recent_tests if recent_tests else []
        }
        
    except Exception as e:
        print(f"❌ Ошибка при получении сводной статистики для user {user_id}: {e}")
        return {
            "user_stats": None,
            "topic_stats": [],
            "recent_tests": []
        }

def get_achievements(user_id):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        print(f"🏆 Запрос достижений для user_id={user_id}")
        
        cursor.execute("""
            SELECT achievement_name, achieved_at
            FROM achievements
            WHERE user_id = ?
            ORDER BY achieved_at DESC
        """, (user_id,))
        
        data = cursor.fetchall()
        print(f"🏆 Найдено {len(data)} достижений для user {user_id}")
        conn.close()
        return data
        
    except Exception as e:
        print(f"❌ Ошибка при получении достижений для user {user_id}: {e}")
        return []

def get_leaderboard(limit=10):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        print("🏆 Запрос таблицы лидеров")
        
        cursor.execute("""
            SELECT user_name, total_tests, total_correct, total_questions, 
                   ROUND(avg_percentage, 1) as avg_percentage
            FROM user_stats
            WHERE total_tests >= 1
            ORDER BY avg_percentage DESC, total_correct DESC
            LIMIT ?
        """, (limit,))
        
        data = cursor.fetchall()
        print(f"🏆 Найдено {len(data)} участников в таблице лидеров")
        
        for row in data:
            print(f"🏆 {row}")
            
        conn.close()
        return data
        
    except Exception as e:
        print(f"❌ Ошибка при получении таблицы лидеров: {e}")
        return []

def get_topic_leaderboard(topic_id, limit=10):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT u.user_name, ts.tests_count, ts.correct_answers, 
                   ts.total_questions, ROUND(ts.avg_percentage, 1) as avg_percentage,
                   ts.best_score
            FROM topic_stats ts
            JOIN user_stats u ON ts.user_id = u.user_id
            WHERE ts.topic_id = ? AND ts.tests_count >= 1
            ORDER BY ts.avg_percentage DESC, ts.correct_answers DESC
            LIMIT ?
        """, (topic_id, limit))
        
        data = cursor.fetchall()
        conn.close()
        return data
        
    except Exception as e:
        print(f"❌ Ошибка при получении таблицы лидеров по теме: {e}")
        return []

def get_admin_stats():
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        stats = {}
        
        cursor.execute("SELECT COUNT(DISTINCT user_id) FROM users")
        stats["total_users"] = cursor.fetchone()[0] or 0
        
        cursor.execute("SELECT COUNT(*) FROM stats")
        stats["total_tests"] = cursor.fetchone()[0] or 0
        
        cursor.execute("SELECT COUNT(*) FROM questions")
        stats["total_questions"] = cursor.fetchone()[0] or 0
        
        cursor.execute("SELECT AVG(percentage) FROM stats")
        avg = cursor.fetchone()[0]
        stats["avg_percentage"] = round(avg, 1) if avg else 0
        
        cursor.execute("""
            SELECT topic_name, COUNT(*) as count
            FROM stats
            GROUP BY topic_name
            ORDER BY count DESC
        """)
        stats["tests_by_topic"] = cursor.fetchall()
        
        cursor.execute("""
            SELECT DATE(timestamp) as date, COUNT(*) as count
            FROM stats
            WHERE timestamp >= DATE('now', '-7 days')
            GROUP BY DATE(timestamp)
            ORDER BY date DESC
        """)
        stats["daily_activity"] = cursor.fetchall()
        
        conn.close()
        return stats
        
    except Exception as e:
        print(f"❌ Ошибка при получении админ-статистики: {e}")
        return {}

def add_question(topic_name, difficulty, question, correct_answer, wrong1, wrong2, explanation, image_url=None):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM topics WHERE name = ?", (topic_name,))
        topic = cursor.fetchone()
        
        if not topic:
            cursor.execute("INSERT INTO topics (name) VALUES (?)", (topic_name,))
            topic_id = cursor.lastrowid
            print(f"➕ Создана новая тема: {topic_name}")
        else:
            topic_id = topic[0]

        cursor.execute("""
            INSERT INTO questions 
            (topic_id, difficulty, question, correct_answer, wrong1, wrong2, explanation, image_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (topic_id, difficulty, question, correct_answer, wrong1, wrong2, explanation, image_url))
        
        conn.commit()
        conn.close()
        print(f"✅ Вопрос добавлен в тему {topic_name}")
        return True
        
    except Exception as e:
        print(f"❌ Ошибка при добавлении вопроса: {e}")
        return False

def get_all_topics_with_counts():
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT 
                t.id,
                t.name,
                COUNT(CASE WHEN q.difficulty = 1 THEN 1 END) as easy_count,
                COUNT(CASE WHEN q.difficulty = 2 THEN 1 END) as medium_count,
                COUNT(CASE WHEN q.difficulty = 3 THEN 1 END) as hard_count
            FROM topics t
            LEFT JOIN questions q ON t.id = q.topic_id
            GROUP BY t.id, t.name
            ORDER BY t.id
        """)
        
        data = cursor.fetchall()
        conn.close()
        return data
        
    except Exception as e:
        print(f"❌ Ошибка при получении статистики тем: {e}")
        return []

def get_questions_by_topic(topic_id):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT id, difficulty, question, correct_answer, wrong1, wrong2, explanation
            FROM questions
            WHERE topic_id = ?
            ORDER BY difficulty, id
        """, (topic_id,))
        
        data = cursor.fetchall()
        conn.close()
        return data
        
    except Exception as e:
        print(f"❌ Ошибка при получении вопросов: {e}")
        return []

def delete_question(question_id):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM questions WHERE id = ?", (question_id,))
        deleted = cursor.rowcount
        
        conn.commit()
        conn.close()
        
        if deleted > 0:
            print(f"✅ Вопрос #{question_id} удален")
            return True
        else:
            print(f"⚠️ Вопрос #{question_id} не найден")
            return False
            
    except Exception as e:
        print(f"❌ Ошибка при удалении вопроса: {e}")
        return False