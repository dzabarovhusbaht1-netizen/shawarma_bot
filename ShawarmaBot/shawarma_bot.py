import telebot
from telebot import types
import sqlite3
import random

TOKEN = "7644137987:AAEw2K_9ysNqpwy_PVEZzz1iRWaFNqHSjoI"
ADMIN_ID = 123456789  # твой Telegram ID
bot = telebot.TeleBot(TOKEN, threaded=True)

# --- База данных ---
def init_db():
    conn = sqlite3.connect("shawarma.db")
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        user_name TEXT,
        order_text TEXT,
        status TEXT
    )
    """)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        user_name TEXT,
        orders_count INTEGER DEFAULT 0
    )
    """)
    conn.commit()
    conn.close()

init_db()

# --- Корзины ---
carts = {}

# --- Меню с ценами ---
shawarma_menu = {
    "Классическая": 150,
    "Мексиканская": 180,
    "XXL": 250,
    "С курицей": 200,
    "С говядиной": 220,
    "Сырный лаваш": 190
}

drinks_menu = {
    "Coca-Cola": 80,
    "Fanta": 80,
    "Чай": 50,
    "Кофе": 70
}

# --- Старт ---
@bot.message_handler(commands=['start'])
def start(message):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add("🌯 Меню", "🥤 Напитки", "🛒 Корзина", "💳 Оформить заказ")
    if message.chat.id == ADMIN_ID:
        markup.add("👨‍🍳 Админ-панель")
    bot.send_message(message.chat.id,
    f"👋 Привет, {message.from_user.first_name}!\n\n"
    "Добро пожаловать в ШаурмаBot! 😋\n\n"
    "Выбирай шаурму и напитки, добавляй в корзину и оформляй заказ!\n"
    "🎁 Каждый 5-й заказ — бесплатный напиток!",
    reply_markup=markup)

# --- Показ меню с двумя рядами ---
def show_menu(message):
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [types.InlineKeyboardButton(f"🌯 {name} - {price}₽", callback_data=f"add_{name}")
               for name, price in shawarma_menu.items()]
    markup.add(*buttons)
    bot.send_message(message.chat.id, "Выберите шаурму:", reply_markup=markup)

def show_drinks(message):
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [types.InlineKeyboardButton(f"🥤 {name} - {price}₽", callback_data=f"add_{name}")
               for name, price in drinks_menu.items()]
    markup.add(*buttons)
    bot.send_message(message.chat.id, "Выберите напиток:", reply_markup=markup)

# --- Корзина ---
def show_cart(message):
    user_id = message.chat.id
    if user_id not in carts or len(carts[user_id]) == 0:
        bot.send_message(user_id, "🛒 Ваша корзина пуста.")
        return

    shawarma_items = [item for item in carts[user_id] if "🌯" in item]
    drink_items = [item for item in carts[user_id] if "🥤" in item]

    total = sum(int(item.split(" - ")[1].replace("₽","")) for item in carts[user_id])
    bonus = ""
    if user_id in carts and len(carts[user_id]) >= 5:
        bonus = "🎁 Вы получили бонусный напиток!"

    text = "🛒 Ваша корзина:\n"
    if shawarma_items:
        text += "\n🌯 Шаурма:\n" + "\n".join(shawarma_items)
    if drink_items:
        text += "\n\n🥤 Напитки:\n" + "\n".join(drink_items)
    text += f"\n\n💰 Итого: {total}₽\n{bonus}"
    bot.send_message(user_id, text)

def add_to_cart(user_id, item):
    if user_id not in carts:
        carts[user_id] = []
    carts[user_id].append(item)

# --- Добавление через inline кнопки ---
@bot.callback_query_handler(func=lambda call: call.data.startswith("add_"))
def handle_add(call):
    item_name = call.data.replace("add_", "")
    price = shawarma_menu.get(item_name) or drinks_menu.get(item_name)
    emoji = "🌯" if item_name in shawarma_menu else "🥤"
    add_to_cart(call.from_user.id, f"{emoji} {item_name} - {price}₽")
    bot.answer_callback_query(call.id, f"✅ {item_name} добавлен в корзину!")
    bot.send_message(call.message.chat.id, f"✅ {emoji} {item_name} - {price}₽ добавлен в корзину!")

# --- Оформление заказа ---
def place_order(message):
    user_id = message.chat.id
    if user_id not in carts or len(carts[user_id]) == 0:
        bot.send_message(user_id, "❌ Корзина пуста!")
        return

    order_text = ", ".join(carts[user_id])
    order_number = random.randint(1000, 9999)

    conn = sqlite3.connect("shawarma.db")
    cursor = conn.cursor()
    cursor.execute("INSERT INTO orders (user_id, user_name, order_text, status) VALUES (?, ?, ?, ?)",
                   (user_id, message.from_user.first_name, order_text, "Ожидает"))
    cursor.execute("INSERT OR IGNORE INTO users (user_id, user_name, orders_count) VALUES (?, ?, 0)",
                   (user_id, message.from_user.first_name))
    cursor.execute("UPDATE users SET orders_count = orders_count + 1 WHERE user_id = ?", (user_id,))
    cursor.execute("SELECT orders_count FROM users WHERE user_id = ?", (user_id,))
    count = cursor.fetchone()[0]
    conn.commit()
    conn.close()

    bonus_text = "🎁 Бесплатный напиток!" if count % 5 == 0 else ""
    bot.send_message(user_id,
        f"✅ Заказ оформлен!\nНомер заказа: #{order_number}\nВаш заказ: {order_text}\n{bonus_text}")

    bot.send_message(ADMIN_ID, f"🆕 Новый заказ от {message.from_user.first_name}:\n{order_text}")
    carts[user_id] = []

# --- Обработка текстовых сообщений ---
@bot.message_handler(func=lambda message: True)
def menu(message):
    if message.text == "🌯 Меню":
        show_menu(message)
    elif message.text == "🥤 Напитки":
        show_drinks(message)
    elif message.text == "🛒 Корзина":
        show_cart(message)
    elif message.text == "💳 Оформить заказ":
        place_order(message)
    else:
        bot.send_message(message.chat.id, "Выберите раздел из меню ⬇️")

# --- Запуск бота ---
print("Бот запущен...")
bot.infinity_polling()
