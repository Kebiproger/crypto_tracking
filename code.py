import logging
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

# --- Импортируем ВСЕ наши функции из coingecko_api.py ---
# get_price нам все еще нужна, чтобы получить цену ПОСЛЕ нажатия кнопки
from coingecko_api import get_price, fetch_coin_list, search_for_coin

# --- ВСТАВЬ СЮДА СВОЙ ТОКЕН ---
TOKEN = "YOUR_TELEGRAM_BOT_TOKEN" # Замени на свой!

# Включаем логирование
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# --- НОВОЕ: Определяем "состояния" нашего диалога ---
# Это шаги, на которых может находиться пользователь
STATE_SEARCH_QUERY, STATE_CHOOSE_COIN = range(2)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Отправляет приветственное сообщение в ответ на команду /start."""
    user = update.effective_user
    await update.message.reply_text(
        f"Привет, {user.first_name}! 👋\n\n"
        "Я бот для цен на криптовалюту.\n"
        "Введи /price, чтобы начать поиск."
    )
    # Загружаем словарь-переводчик в память (если его там еще нет)
    if 'coin_map' not in context.bot_data:
        logger.info("Загрузка словаря-переводчика в фоне...")
        context.bot_data['coin_map'] = fetch_coin_list()
        

# --- Шаг 1 диалога: Пользователь вводит /price ---
async def price_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Начинает диалог /price и спрашивает, что искать."""
    await update.message.reply_text("Какую монету ты хочешь найти? (Напиши тикер или название)")
    
    # Говорим ConversationHandler, что мы перешли в состояние STATE_SEARCH_QUERY
    # Бот теперь будет ждать текстового сообщения от пользователя
    return STATE_SEARCH_QUERY


# --- Шаг 2 диалога: Пользователь ввел текст (н.р. "astar") ---
async def handle_search_query(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обрабатывает текстовый запрос, ищет монеты и показывает кнопки."""
    query = update.message.text.lower()
    logger.info(f"Пользователь {update.effective_user.first_name} ищет: '{query}'")

    # Сначала ищем по нашему "словарю-переводчику" (для btc, eth и т.д.)
    coin_map = context.bot_data.get('coin_map', {})
    direct_id_match = coin_map.get(query) # Ищем 'btc' -> 'bitcoin'

    if direct_id_match:
        # Если нашли точное совпадение (btc, eth, usdt) - сразу показываем цену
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
        # В callback_data мы ОБЯЗАТЕЛЬНО кладем ID, т.к. он уникален
        button = InlineKeyboardButton(
            text=f"{coin['name']} ({coin['symbol'].upper()})",
            callback_data=f"price_{coin['id']}" # н.р. "price_astar"
        )
        keyboard.append([button]) # Каждая кнопка на новой строке

    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Я нашел несколько вариантов. Выбери нужный:", reply_markup=reply_markup)

    # Переходим в состояние "Ожидание нажатия кнопки"
    return STATE_CHOOSE_COIN


# --- Шаг 3 диалога: Пользователь нажал на кнопку ---
async def handle_button_click(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обрабатывает нажатие кнопки, получает ID и показывает цену."""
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


# --- Отмена диалога ---
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Отменяет текущий диалог (поиск)."""
    await update.message.reply_text("Поиск отменен.")
    return ConversationHandler.END


def main() -> None:
    """Главная функция для запуска бота."""
    
    print("Запуск бота...")
    application = Application.builder().token(TOKEN).build()

    # --- НОВОЕ: Создаем ConversationHandler ---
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
    
    # Добавляем наши хэндлеры
    application.add_handler(CommandHandler("start", start))
    application.add_handler(price_conv_handler) # <-- Добавляем весь диалог ОДНОЙ строкой

    # Запускаем бота
    print("Бот запущен и готов к работе...")
    application.run_polling()


if __name__ == "__main__":
    # Загружаем словарь один раз при старте (это не обязательно, 
    # т.к. 'start' его тоже загрузит, но так надежнее)
    # global_coin_map = fetch_coin_list()
    # (Мы решили делать это в 'start', чтобы не тормозить запуск)
    main()