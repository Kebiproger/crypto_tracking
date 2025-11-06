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

from scraper import get_price, fetch_coin_list, search_for_coin

load_dotenv()
TOKEN = os.getenv("TOKEN")

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

STATE_SEARCH_QUERY, STATE_CHOOSE_COIN = range(2)

async def dana(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Салем Дана, бул бот жауап беруде, боттан шыга берсениз болады <3")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await update.message.reply_html(
        f"Привет, {user.first_name}! 👋\n\n"
        f"Я бот, который поможет тебе узнать цены на криптовалюту.\n"
        f"Напиши /price, чтобы начать поиск."
    )
    
    if "coin_map" not in context.bot_data:
        logger.info("(start) Загрузка словаря-переводчика в фоне...")
        context.bot_data['coin_map'] = fetch_coin_list()
        logger.info("(start) Словарь загружен.")

async def price_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Какую монету ты хочешь найти? (Напиши тикер или название)")
    return STATE_SEARCH_QUERY

async def handle_search_query(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.message.text.lower()
    logger.info(f"Пользователь {update.effective_user.first_name} ищет: '{query}'")
    
    coin_map = context.bot_data.get("coin_map", {})
    direct_id_match = coin_map.get(query)

    if direct_id_match:
        logger.info(f"Найдено прямое совпадение: {query} -> {direct_id_match}")
        price_value = get_price(direct_id_match)
        if price_value is not None:
            await update.message.reply_text(f"Цена {direct_id_match}: ${price_value:,.2f} USD")
            return ConversationHandler.END
            
    search_results = search_for_coin(query)
    
    if not search_results:
        await update.message.reply_text(f"😕 Не могу найти ничего по запросу: '{query}'.\nПопробуй еще раз /price.")
        return ConversationHandler.END

    keyboard = []
    for coin in search_results:
        button = InlineKeyboardButton(
            text=f"{coin['name']} ({coin['symbol'].upper()})",
            callback_data=f"price_{coin['id']}"
        )
        keyboard.append([button])

    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Я нашел несколько вариантов. Выбери нужный:", reply_markup=reply_markup)

    return STATE_CHOOSE_COIN

async def handle_button_click(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    coin_id = query.data.split('_')[1]
    
    logger.info(f"Пользователь выбрал ID: '{coin_id}'")

    price_value = get_price(coin_id)

    if price_value is not None:
        await query.edit_message_text(f"Цена {coin_id}: ${price_value:,.2f} USD")
    else:
        await query.edit_message_text(f"😕 Не смог получить цену для {coin_id}.")

    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Поиск отменен.")
    return ConversationHandler.END

def main():
    print("Запуск бота...")
    app = Application.builder().token(TOKEN).build()

    price_conv_handler = ConversationHandler(
        entry_points=[CommandHandler("price", price_start)],
        states={
            STATE_SEARCH_QUERY: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_search_query)],
            STATE_CHOOSE_COIN: [CallbackQueryHandler(handle_button_click, pattern="^price_")]
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        per_message=False
     )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("dana", dana))
    app.add_handler(price_conv_handler)

    print("Бот запущен и готов к работе...")
    app.run_polling()

if __name__ == "__main__":
    main()
