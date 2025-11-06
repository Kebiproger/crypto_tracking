import requests
import logging

logger = logging.getLogger("__name__")

BASE_API_URL = "https://api.coingecko.com/api/v3"

# (Вставь это в coingecko_api.py)

def search_for_coin(query: str) -> list:
    """
    Ищет монеты по запросу (query) через /search API.
    Возвращает список словарей (до 7 результатов).
    """
    url = f"{BASE_API_URL}/search"
    params = {'query': query}
    
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        
        # Берем только 'coins' и ограничиваем список, чтобы не заспамить
        return data.get('coins', [])[:7] 
        
    except requests.RequestException as e:
        logger.error(f"Ошибка при поиске монеты '{query}': {e}")
        return []

# ... (тут импорты: import requests, import logging, BASE_API_URL) ...
# ... (logger = ...) ...

def fetch_coin_list() -> dict:
    """
    Загружает полный список монет (ID и Symbol) с CoinGecko.
    Возвращает словарь-карту: {"btc": "bitcoin", "eth": "ethereum", ...}
    
    Использует двухпроходный метод для решения неоднозначности (н.р. usdt, bnb).
    """
    url = f"{BASE_API_URL}/coins/list"
    coin_map = {}
    
    try:
        response = requests.get(url)
        response.raise_for_status()  # Вызовет ошибку, если запрос неудачный
        data = response.json()
        
        # --- ⬇️ ⬇️ ⬇️ ВОТ ВАЖНЫЕ ИЗМЕНЕНИЯ ⬇️ ⬇️ ⬇️ ---
        
        # Шаг 1: Приоритет для "идеальных" совпадений, где ID == Symbol
        # (например, "bnb" == "bnb" - такого нет, но "btc" == "btc" может быть)
        # (На самом деле, 'id' у bnb - 'binancecoin', а 'symbol' - 'bnb')
        # (Давай сделаем приоритет для главных монет вручную, это надежнее)
        
        # Шаг 1: Добавляем самые важные монеты вручную (100% гарантия)
        coin_map['btc'] = 'bitcoin'
        coin_map['eth'] = 'ethereum'
        coin_map['usdt'] = 'tether'
        coin_map['bnb'] = 'binancecoin' # <-- Вот он!
        coin_map['xrp'] = 'ripple' # <-- И этот
        coin_map['sol'] = 'solana'
        coin_map['usdc'] = 'usd-coin'
        
        # Шаг 2: Добавляем все остальные, которые еще не были добавлены
        for coin in data:
            symbol = coin['symbol'].lower()
            # Если такой символ мы еще не записывали (ручные - в приоритете)
            if symbol not in coin_map:
                coin_map[symbol] = coin['id']
        # --- ⬆️ ⬆️ ⬆️ КОНЕЦ ИЗМЕНЕНИЙ ⬆️ ⬆️ ⬆️
            
        logger.info(f"Загружен словарь-переводчик: {len(coin_map)} монет.")
        return coin_map
        
    except requests.RequestException as e:
        logger.error(f"Ошибка при загрузке списка монет: {e}")
        return {} # Возвращаем пустой словарь в случае ошибки

# ... (остальные функции get_price и search_for_coin остаются как есть) ...

def get_price(coin_id):
    params = {
         "ids": coin_id,
         "vs_currencies":"usd"
    }

    try:
        response = requests.get(f"{BASE_API_URL}/simple/price",params=params)
        data = response.json()
        if coin_id in data and "usd" in data[coin_id]:
            return data[coin_id]["usd"]
        else:
            logger.warning(f"API не вернуло цену для ID:{coin_id}")
            return None
             
    
    except requests.RequestException as e:
            logger.error(f"Ошибка при запросе цены:{coin_id} {e}")
            return None