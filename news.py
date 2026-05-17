import feedparser

def get_crypto_news():
    feed = feedparser.parse("https://cointelegraph.com/rss")
    msg = "📰 Последние новости крипто:\n\n"
    for entry in feed.entries[:5]:
        msg += f"• {entry.title}\n"
    return msg
