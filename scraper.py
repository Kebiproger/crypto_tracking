import requests
import logging

logger = logging.getLogger("__name__")

BASE_API_URL = "https://api.coingecko.com/api/v3"

def search_for_coin(query: str) -> list:
    url = f"{BASE_API_URL}/search"
    params = {'query': query}
    
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        return data.get('coins', [])[:7] 
        
    except requests.RequestException as e:
        logger.error(f"Ошибка при поиске монеты '{query}': {e}")
        return []


def fetch_coin_list() -> dict:
    url = f"{BASE_API_URL}/coins/list"
    coin_map = {}
    
    try:
        response = requests.get(url)
        response.raise_for_status()
        data = response.json()
        
        coin_map['btc'] = 'bitcoin'
        coin_map['eth'] = 'ethereum'
        coin_map['usdt'] = 'tether'
        coin_map['bnb'] = 'binancecoin'
        coin_map['xrp'] = 'ripple'
        coin_map['sol'] = 'solana'
        coin_map['usdc'] = 'usd-coin'
        
        for coin in data:
            symbol = coin['symbol'].lower()
            if symbol not in coin_map:
                coin_map[symbol] = coin['id']
            
        logger.info(f"Загружен словарь-переводчик: {len(coin_map)} монет.")
        return coin_map
        
    except requests.RequestException as e:
        logger.error(f"Ошибка при загрузке списка монет: {e}")
        return {}

def get_price(coin_id):
    params = {
        "ids": coin_id,
        "vs_currencies": "usd"
    }

    try:
        response = requests.get(f"{BASE_API_URL}/simple/price", params=params)
        data = response.json()
        if coin_id in data and "usd" in data[coin_id]:
            return data[coin_id]["usd"]
        else:
            logger.warning(f"API не вернуло цену для ID:{coin_id}")
            return None
    except requests.RequestException as e:
        logger.error(f"Ошибка при запросе цены:{coin_id} {e}")
        return None
