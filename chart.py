import yfinance as yf
import mplfinance as mpf
import matplotlib
matplotlib.use('Agg')

def create_chart(symbol="BTC", period="30d"):
    tickers = {"BTC": "BTC-USD", "ETH": "ETH-USD", "SOL": "SOL-USD", "BNB": "BNB-USD", "XRP": "XRP-USD", "DOGE": "DOGE-USD", "ADA": "ADA-USD", "AVAX": "AVAX-USD"}
    periods = {"7d": "7d", "1m": "1mo", "3m": "3mo", "30d": "1mo"}
    ticker = tickers.get(symbol.upper(), "BTC-USD")
    yf_period = periods.get(period.lower(), "1mo")
    hist = yf.Ticker(ticker).history(period=yf_period)
    filename = f"/tmp/{symbol}_{period}_chart.png"
    mpf.plot(hist, type='candle', style='charles', title=f'{symbol} ({period})', savefig=filename, volume=True)
    return filename
