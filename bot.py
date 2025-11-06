import logging
import os
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, 
    CommandHandler, 
    ContextTypes, 
    ConversationHandler, 
    MessageHandler, 
    CallbackQueryHandler, 
    filters
)
# Убедись, что импортируешь из правильного файла (scraper.py или coingecko_api.py)
from scraper import get_price, fetch_coin_list, search_for_coin

# Загружаем переменные окружения (ТОКЕН)
load_dotenv()
TOKEN = os.getenv("TOKEN")

# Настройка логирования
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# Определяем "состояния" нашего диалога
STATE_SEARCH_QUERY, STATE_CHOOSE_COIN = range(2)


# --- ОБЫЧНЫЕ КОМАНДЫ ---

async def dana(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Исправленная команда /dana.
    Использует reply_text вместо reply_html, чтобы <3 не вызывал ошибку.
    """
    await update.message.reply_text("Салем Дана, бул бот жауап беруде, боттан шыга берсениз болады <3")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Команда /start. Приветствует и загружает словарь-переводчик.
    """
    user = update.effective_user
    await update.message.reply_html(
        f"Привет, {user.first_name}! 👋\n\n"
        f"Я бот, который поможет тебе узнать цены на криптовалюту.\n"
        f"Напиши /price, чтобы начать поиск."
    )
    
    # --- ИСПРАВЛЕНИЕ: Загружаем словарь, если его еще нет ---
    if "coin_map" not in context.bot_data:
        logger.info("(start) Загрузка словаря-переводчика в фоне...")
        context.bot_data['coin_map'] = fetch_coin_list()
        logger.info("(start) Словарь загружен.")


# --- ЛОГИКА ДИАЛОГА /PRICE ---

async def price_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Шаг 1: Точка входа для /price. 
    Запускает диалог и спрашивает, что искать.
    """
    await update.message.reply_text("Какую монету ты хочешь найти? (Напиши тикер или название)")
    
    # Говорим ConversationHandler, что мы перешли в состояние STATE_SEARCH_QUERY
    # Бот теперь будет ждать текстового сообщения от пользователя
    return STATE_SEARCH_QUERY


async def handle_search_query(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Шаг 2: Пользователь ввел текст (н.р. "astar" или "btc").
    Ищет монету и либо дает цену, либо показывает кнопки.
    """
    query = update.message.text.lower()
    logger.info(f"Пользователь {update.effective_user.first_name} ищет: '{query}'")
    
    # Пытаемся найти в "словаре-переводчике" (для btc, eth и т.д.)
    coin_map = context.bot_data.get("coin_map", {})
    direct_id_match = coin_map.get(query) # Ищем 'btc' -> 'bitcoin'

    if direct_id_match:
        # Если нашли точное совпадение (btc) - сразу показываем цену
        logger.info(f"Найдено прямое совпадение: {query} -> {direct_id_match}")
        price_value = get_price(direct_id_match)
        if price_value is not None:
            await update.message.reply_text(f"Цена {direct_id_match}: ${price_value:,.2f} USD")
            return ConversationHandler.END # Завершаем диалог
        # Если не нашли (странно, но бывает), продолжаем поиск
            
    # --- Если прямого совпадения нет, используем API поиска ---
    search_results = search_for_coin(query)
    
    if not search_results:
        await update.message.reply_text(f"😕 Не могу найти ничего по запросу: '{query}'.\nПопробуй еще раз /price.")
        return ConversationHandler.END # Завершаем диалог

    # --- Если нашли результаты, строим кнопки ---
    keyboard = []
    for coin in search_results:
        # coin - это словарь, н.р. {'id': 'astar', 'name': 'Astar', 'symbol': 'ASTR'}
        button = InlineKeyboardButton(
            text=f"{coin['name']} ({coin['symbol'].upper()})",
            callback_data=f"price_{coin['id']}" # н.р. "price_astar"
        )
        keyboard.append([button]) # Каждая кнопка на новой строке

    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Я нашел несколько вариантов. Выбери нужный:", reply_markup=reply_markup)

    # Переходим в состояние "Ожидание нажатия кнопки"
    return STATE_CHOOSE_COIN


async def handle_button_click(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Шаг 3: Пользователь нажал на кнопку.
    Обрабатывает нажатие, получает ID и показывает цену.
    """
    query = update.callback_query # Получаем данные о нажатии
    await query.answer() # "Отвечаем" телеграму, что мы получили нажатие

    # Наши данные имеют вид "price_ID" (н.р. "price_astar")
    coin_id = query.data.split('_')[1] # Получаем ID
    
    logger.info(f"Пользователь выбрал ID: '{coin_id}'")

    price_value = get_price(coin_id)

    if price_value is not None:
        await query.edit_message_text(f"Цена {coin_id}: ${price_value:,.2f} USD")
    else:
        await query.edit_message_text(f"😕 Не смог получить цену для {coin_id}.")

    # Завершаем диалог
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Отменяет текущий диалог (поиск)."""
    await update.message.reply_text("Поиск отменен.")
    return ConversationHandler.END

# --- ГЛАВНАЯ ФУНКЦИЯ ЗАПУСКА ---

def main():
    print("Запуск бота...")
    app = Application.builder().token(TOKEN).build()

    # --- ИСПРАВЛЕНИЕ: Создаем ConversationHandler ---
    price_conv_handler = ConversationHandler(
        entry_points=[CommandHandler("price", price_start)], # Точка входа в диалог
        states={
            # Состояние 1: Ждем текстовый запрос
            STATE_SEARCH_QUERY: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_search_query)],
            
            # Состояние 2: Ждем нажатие кнопки
            STATE_CHOOSE_COIN: [CallbackQueryHandler(handle_button_click, pattern="^price_")]
        },
        fallbacks=[CommandHandler("cancel", cancel)], # Команда для отмены
        per_message=False
     )

    # Регистрируем наши обработчики
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("dana", dana))
    
    # --- ИСПРАVЛЕНИЕ: Добавляем ТОЛЬКО ConversationHandler для /price ---
    # Мы УБРАЛИ отдельный CommandHandler("price", price)
    app.add_handler(price_conv_handler)

    print("Бот запущен и готов к работе...")
    app.run_polling()


if __name__ == "__main__":
    main()