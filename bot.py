import os
import logging
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)
import openai
import sqlite3
import json
from dotenv import load_dotenv
load_dotenv()  # Загрузить переменные из .env


# Создание базы данных для хранения истории
def init_database():
    conn = sqlite3.connect('chat_history.db')
    cursor = conn.cursor()
    
    # Таблица пользователей
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            last_name TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Таблица сессий чата
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS chat_sessions (
            session_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            ended_at TIMESTAMP,
            topic TEXT,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        )
    ''')
    
    # Таблица сообщений
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            message_id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER,
            user_id INTEGER,
            role TEXT,
            content TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (session_id) REFERENCES chat_sessions(session_id),
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        )
    ''')
    
    conn.commit()
    conn.close()


# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Константы для состояний разговора
CHOOSING_ACTION, CHATTING, SPECIALIST_SEARCH, VIEWING_PROFILE = range(4)

# База данных специалистов
SPECIALISTS = [
    {
        "id": 1,
        "name": "Др. Айгуль Касымова",
        "specialty": "Клинический психолог",
        "experience": "12 лет",
        "education": "КазНУ им. аль-Фараби, PhD психология",
        "specialization": "Тревожные расстройства, депрессия, семейная терапия",
        "rating": 4.9,
        "reviews": 156,
        "price": "15000 ₸/час",
        "languages": "Русский, Казахский, Английский",
        "contact": "@psycholog_aigul"
    },
    {
        "id": 2,
        "name": "Др. Сергей Волков",
        "specialty": "Психотерапевт",
        "experience": "8 лет",
        "education": "КГМУ, специализация психотерапия",
        "specialization": "Когнитивно-поведенческая терапия, панические атаки",
        "rating": 4.8,
        "reviews": 98,
        "price": "18000 ₸/час",
        "languages": "Русский, Английский",
        "contact": "@therapist_volkov"
    },
    {
        "id": 3,
        "name": "Др. Медина Нурланова",
        "specialty": "Детский психолог",
        "experience": "10 лет",
        "education": "МГУ, детская психология",
        "specialization": "Работа с детьми и подростками, СДВГ, аутизм",
        "rating": 5.0,
        "reviews": 203,
        "price": "12000 ₸/час",
        "languages": "Русский, Казахский",
        "contact": "@child_psych_medina"
    },
    {
        "id": 4,
        "name": "Др. Дмитрий Ким",
        "specialty": "Психиатр",
        "experience": "15 лет",
        "education": "Астана Медицинский Университет",
        "specialization": "Биполярное расстройство, шизофрения, медикаментозная терапия",
        "rating": 4.7,
        "reviews": 87,
        "price": "20000 ₸/час",
        "languages": "Русский, Корейский",
        "contact": "@psychiatrist_kim"
    },
]


class TelegramBot:
    def __init__(self, telegram_token: str, openai_api_key: str):
        self.telegram_token = telegram_token
        openai.api_key = openai_api_key
        self.user_conversations = {}
        init_database()
        self.db_name = 'chat_history.db'
    
    def save_user(self, user):
        """Сохранить или обновить пользователя"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO users (user_id, username, first_name, last_name)
            VALUES (?, ?, ?, ?)
        ''', (user.id, user.username, user.first_name, user.last_name))
        conn.commit()
        conn.close()

    def create_chat_session(self, user_id):
        """Создать новую сессию чата"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO chat_sessions (user_id) VALUES (?)
        ''', (user_id,))
        session_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return session_id

    def save_message(self, session_id, user_id, role, content):
        """Сохранить сообщение в БД"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO messages (session_id, user_id, role, content)
            VALUES (?, ?, ?, ?)
        ''', (session_id, user_id, role, content))
        conn.commit()
        conn.close()

    def analyze_topic(self, messages):
        """Анализ темы разговора через OpenAI"""
        try:
            text = " ".join([m['content'] for m in messages[-5:]])
            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[{
                    "role": "user",
                    "content": f"Определи главную тему этого разговора одним словом или фразой (максимум 3 слова): {text}"
                }],
                max_tokens=20,
                temperature=0.3
            )
            return response.choices[0].message.content.strip()
        except:
            return "Общая беседа"

    def update_session_topic(self, session_id, topic):
        """Обновить тему сессии"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE chat_sessions SET topic = ? WHERE session_id = ?
        ''', (topic, session_id))
        conn.commit()
        conn.close()

    def get_user_history(self, user_id, limit=10):
        """Получить историю сообщений пользователя"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT m.content, m.role, m.timestamp, cs.topic
            FROM messages m
            JOIN chat_sessions cs ON m.session_id = cs.session_id
            WHERE m.user_id = ?
            ORDER BY m.timestamp DESC
            LIMIT ?
        ''', (user_id, limit))
        results = cursor.fetchall()
        conn.close()
        return results
    
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        """Обработка команды /start"""
        user = update.effective_user
        self.save_user(user)

        keyboard = [
            [InlineKeyboardButton("💬 Поговорить с ИИ", callback_data="chat_ai")],
            [InlineKeyboardButton("ℹ️ Помощь", callback_data="help")],
            [InlineKeyboardButton("📊 Моя история", callback_data="my_history")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        welcome_text = f"""
Привет, {user.first_name}! 👋

Я бот-помощник для поиска психологов и психотерапевтов.

🤖 Я могу:
• Поговорить с вами и понять вашу ситуацию
• Порекомендовать подходящего специалиста
• Показать профили всех доступных специалистов

Выберите действие:
        """
        
        await update.message.reply_text(welcome_text, reply_markup=reply_markup)
        return CHOOSING_ACTION
    
    async def button_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        """Обработка нажатий на кнопки"""
        query = update.callback_query
        await query.answer()
        
        if query.data == "chat_ai":
            user_id = query.from_user.id
            session_id = self.create_chat_session(user_id)
            context.user_data['session_id'] = session_id
            
            await query.edit_message_text(
                "💬 Режим беседы с ИИ активирован.\n\n"
                "Расскажите мне, что вас беспокоит или с чем вы хотели бы поработать. "
                "Я постараюсь понять вашу ситуацию и порекомендовать подходящего специалиста.\n\n"
                "Напишите /menu чтобы вернуться в главное меню."
            )
            context.user_data['chat_history'] = []
            return CHATTING
        
        elif query.data == "help":
            await self.show_help(query)
            return CHOOSING_ACTION
        
        elif query.data == "my_history":
            await self.show_user_history(query)
            return CHOOSING_ACTION
        
        elif query.data == "back_to_menu":
            return await self.back_to_menu(query, context)
        
        return CHOOSING_ACTION
    
    async def chat_with_ai(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        """Общение с ИИ"""
        user_message = update.message.text
        user_id = update.effective_user.id
        
        if user_message == "/menu":
            return await self.show_menu(update, context)
        
        if 'chat_history' not in context.user_data:
            context.user_data['chat_history'] = []
        
        if 'session_id' not in context.user_data:
            context.user_data['session_id'] = self.create_chat_session(user_id)
        
        session_id = context.user_data['session_id']
        
        self.save_message(session_id, user_id, "user", user_message)
        
        context.user_data['chat_history'].append({
            "role": "user",
            "content": user_message
        })
        
        await update.message.chat.send_action("typing")
        
        try:
            system_prompt = """Ты эмпатичный помощник-психолог, который помогает людям понять их проблемы 
            и рекомендует обратиться к специалисту. Задавай уточняющие вопросы, будь поддерживающим, 
            но не давай медицинских диагнозов. После 2-3 сообщений предложи найти подходящего специалиста."""
            
            messages = [{"role": "system", "content": system_prompt}]
            messages.extend(context.user_data['chat_history'][-10:])
            
            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=messages,
                max_tokens=500,
                temperature=0.7
            )
            
            ai_response = response.choices[0].message.content
            
            self.save_message(session_id, user_id, "assistant", ai_response)
            
            context.user_data['chat_history'].append({
                "role": "assistant",
                "content": ai_response
            })
            
            if len(context.user_data['chat_history']) % 6 == 0:
                topic = self.analyze_topic(context.user_data['chat_history'])
                self.update_session_topic(session_id, topic)
            
            keyboard = [
                [InlineKeyboardButton("📋 Главное меню", callback_data="back_to_menu")],
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await update.message.reply_text(ai_response, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Ошибка при общении с OpenAI: {e}")
            await update.message.reply_text(
                "Извините, произошла ошибка. Пожалуйста, попробуйте еще раз или вернитесь в меню командой /menu"
            )
        
        return CHATTING
    
    async def show_help(self, query) -> None:
        """Показать помощь"""
        help_text = """
ℹ️ <b>Помощь по использованию бота</b>

<b>Доступные команды:</b>
/start - Начать работу с ботом
/menu - Главное меню
/help - Показать эту справку

<b>Как пользоваться:</b>

1️⃣ <b>Поговорить с ИИ</b>
Расскажите о своей проблеме ИИ-помощнику. Он задаст уточняющие вопросы и поможет лучше понять ситуацию.

2️⃣ <b>Моя история</b>
Посмотрите историю ваших разговоров с ботом.

<b>Конфиденциальность:</b>
Все разговоры конфиденциальны. Информация не передается третьим лицам.

<b>Не забывайте:</b>
Этот бот - помощник для поиска специалистов. Он не заменяет профессиональную психологическую помощь.
        """
        
        keyboard = [[InlineKeyboardButton("🔙 Главное меню", callback_data="back_to_menu")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(help_text, reply_markup=reply_markup, parse_mode='HTML')
    
    async def show_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        """Показать главное меню"""
        keyboard = [
            [InlineKeyboardButton("💬 Поговорить с ИИ", callback_data="chat_ai")],
            [InlineKeyboardButton("ℹ️ Помощь", callback_data="help")],
            [InlineKeyboardButton("📊 Моя история", callback_data="my_history")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text("📋 Главное меню:", reply_markup=reply_markup)
        return CHOOSING_ACTION
    
    async def show_user_history(self, query) -> None:
        """Показать историю пользователя"""
        user_id = query.from_user.id
        history = self.get_user_history(user_id, limit=20)
        
        if not history:
            text = "📊 У вас пока нет истории сообщений."
        else:
            text = "📊 <b>Ваша история (последние 20 сообщений):</b>\n\n"
            current_topic = None
            
            for content, role, timestamp, topic in reversed(history):
                if topic != current_topic:
                    current_topic = topic
                    text += f"\n<b>Тема: {topic or 'Общая беседа'}</b>\n"
                
                role_emoji = "👤" if role == "user" else "🤖"
                time_str = timestamp.split('.')[0] if '.' in timestamp else timestamp
                text += f"{role_emoji} <i>{time_str}</i>\n{content[:100]}...\n\n"
        
        keyboard = [[InlineKeyboardButton("🔙 Главное меню", callback_data="back_to_menu")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode='HTML')
    
    async def back_to_menu(self, query, context: ContextTypes.DEFAULT_TYPE) -> int:
        """Вернуться в главное меню"""
        keyboard = [
            [InlineKeyboardButton("💬 Поговорить с ИИ", callback_data="chat_ai")],
            [InlineKeyboardButton("ℹ️ Помощь", callback_data="help")],
            [InlineKeyboardButton("📊 Моя история", callback_data="my_history")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text("📋 Главное меню:", reply_markup=reply_markup)
        return CHOOSING_ACTION
    
    async def cancel(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        """Отмена и выход"""
        await update.message.reply_text(
            "Работа с ботом завершена. Напишите /start чтобы начать снова."
        )
        return ConversationHandler.END
    
    def run(self):
        """Запуск бота"""
        application = Application.builder().token(self.telegram_token).build()
        
        conv_handler = ConversationHandler(
            entry_points=[CommandHandler("start", self.start)],
            states={
                CHOOSING_ACTION: [
                    CallbackQueryHandler(self.button_callback),
                ],
                CHATTING: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.chat_with_ai),
                    CallbackQueryHandler(self.button_callback),
                ],
            },
            fallbacks=[
                CommandHandler("cancel", self.cancel),
                CommandHandler("menu", self.show_menu),
                CommandHandler("help", self.start),
            ],
        )
        
        application.add_handler(conv_handler)
        
        logger.info("Бот запущен")
        application.run_polling(allowed_updates=Update.ALL_TYPES)


def main():
    """Главная функция"""
    # Загрузить из .env файла
    load_dotenv()
    
    TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    
    if not TELEGRAM_TOKEN or not OPENAI_API_KEY:
        print("⚠️ ОШИБКА: Токены не найдены в .env файле!")
        print("Создайте файл .env со следующими строками:")
        print("TELEGRAM_BOT_TOKEN=ваш_токен")
        print("OPENAI_API_KEY=ваш_ключ")
        return
    
    bot = TelegramBot(TELEGRAM_TOKEN, OPENAI_API_KEY)
    bot.run()
    


if __name__ == "__main__":
    main()
