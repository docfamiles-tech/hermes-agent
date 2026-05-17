from analyze import get_analysis

def compare_coins(symbol1="BTC", symbol2="ETH"):
    r1 = get_analysis(symbol1)
    r2 = get_analysis(symbol2)
    return f"⚖️ Сравнение {symbol1} vs {symbol2}:\n\n{r1}\n\n{'='*20}\n\n{r2}"
