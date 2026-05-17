import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

_session = None


def _get_session():
    global _session
    if _session is not None:
        return _session
    key = os.getenv("BYBIT_API_KEY")
    secret = os.getenv("BYBIT_API_SECRET")
    if not key or not secret:
        return None
    from pybit.unified_trading import HTTP

    _session = HTTP(testnet=True, api_key=key, api_secret=secret)
    return _session


def get_balance():
    session = _get_session()
    if session is None:
        return (
            "⚠️ В .env не заданы BYBIT_API_KEY / BYBIT_API_SECRET "
            "(см. .env.bot.example). Баланс недоступен."
        )
    result = session.get_wallet_balance(accountType="UNIFIED")
    coins = result["result"]["list"][0]["coin"]
    msg = "💼 Bybit Testnet баланс:\n\n"
    for coin in coins:
        if float(coin["walletBalance"]) > 0:
            msg += f"• {coin['coin']}: {round(float(coin['walletBalance']), 4)}\n"
    return msg


def get_btc_price():
    session = _get_session()
    if session is not None:
        result = session.get_tickers(category="spot", symbol="BTCUSDT")
        price = result["result"]["list"][0]["lastPrice"]
        return f"💰 BTC/USDT на Bybit: ${price}"
    import httpx

    r = httpx.get(
        "https://api-testnet.bybit.com/v5/market/tickers",
        params={"category": "spot", "symbol": "BTCUSDT"},
        timeout=10.0,
    )
    r.raise_for_status()
    data = r.json()
    price = data["result"]["list"][0]["lastPrice"]
    return f"💰 BTC/USDT на Bybit (testnet): ${price}"
