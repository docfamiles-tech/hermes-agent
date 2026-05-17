import yfinance as yf

def get_analysis(symbol="BTC"):
    tickers = {"BTC": "BTC-USD", "ETH": "ETH-USD", "SOL": "SOL-USD", "BNB": "BNB-USD", "XRP": "XRP-USD", "DOGE": "DOGE-USD", "ADA": "ADA-USD", "AVAX": "AVAX-USD"}
    ticker = tickers.get(symbol.upper(), "BTC-USD")
    hist = yf.Ticker(ticker).history(period="60d")
    
    # RSI
    delta = hist['Close'].diff()
    gain = delta.clip(lower=0).mean()
    loss = -delta.clip(upper=0).mean()
    rsi = round(100 - (100 / (1 + gain/loss)), 1)
    
    # MACD
    ema12 = hist['Close'].ewm(span=12).mean()
    ema26 = hist['Close'].ewm(span=26).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9).mean()
    macd_val = round(macd.iloc[-1], 2)
    signal_val = round(signal.iloc[-1], 2)
    
    price = round(hist['Close'].iloc[-1], 2)
    prev = round(hist['Close'].iloc[-2], 2)
    change = round(((price - prev) / prev) * 100, 2)
    
    # Сигнал
    if rsi < 30 and macd_val > signal_val:
        verdict = "🟢 СИЛЬНЫЙ СИГНАЛ ПОКУПАТЬ"
    elif rsi > 70 and macd_val < signal_val:
        verdict = "🔴 СИЛЬНЫЙ СИГНАЛ ПРОДАВАТЬ"
    elif rsi < 30:
        verdict = "🟡 ВОЗМОЖНО ПОКУПАТЬ (RSI)"
    elif rsi > 70:
        verdict = "🟡 ВОЗМОЖНО ПРОДАВАТЬ (RSI)"
    elif macd_val > signal_val:
        verdict = "🟡 СЛАБЫЙ СИГНАЛ ВВЕРХ"
    else:
        verdict = "🟡 ДЕРЖАТЬ"
    
    return f"""📊 {symbol.upper()} анализ:
💰 Цена: ${price}
📈 Изменение: {change}%
📉 RSI (14): {rsi}
📊 MACD: {macd_val} | Signal: {signal_val}
🎯 Сигнал: {verdict}"""

def get_btc_analysis():
    return get_analysis("BTC")
