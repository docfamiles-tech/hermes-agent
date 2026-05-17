import asyncio
import os
import sys
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv

_root = Path(__file__).resolve().parent
load_dotenv(_root / ".env")
# Ключи из соседнего проекта carsur (если заданы там — подхватим, не затирая hermes)
_carsur_sibling = _root.parent / "carsur" / ".env"
if _carsur_sibling.is_file():
    load_dotenv(_carsur_sibling, override=False)
elif _root.parent.name == "carsur" and (_root.parent / ".env").is_file():
    load_dotenv(_root.parent / ".env", override=False)
# Hermes корневой .env часто задаёт TELEGRAM_BOT_TOKEN вместо TELEGRAM_TOKEN
if not os.getenv("TELEGRAM_TOKEN") and os.getenv("TELEGRAM_BOT_TOKEN"):
    os.environ["TELEGRAM_TOKEN"] = os.environ["TELEGRAM_BOT_TOKEN"]

from analyze import get_analysis, get_btc_analysis
from bybit_info import get_balance, get_btc_price
from chart import create_chart
from compare import compare_coins
from news import get_crypto_news
from telegram import Update
from telegram.error import Conflict
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

TELEGRAM_TOKEN = (os.environ.get("TELEGRAM_TOKEN") or "").strip()
if not TELEGRAM_TOKEN:
    raise SystemExit(
        "TELEGRAM_TOKEN пустой: задайте токен от @BotFather в hermes-agent/.env "
        "или в carsur/.env рядом с каталогом hermes-agent (или TELEGRAM_BOT_TOKEN в hermes .env)."
    )
CHAT_ID = None

# Получаем текущую дату для контекста
_now = datetime.now()
_date_str = _now.strftime("%Y-%m-%d (%A)")
_time_str = _now.strftime("%H:%M:%S")

HERMES_SYSTEM = f"""Ты Hermes — профессиональный крипто-трейдер. 
Текущая дата: {_date_str}
Текущее время: {_time_str}
Отвечай кратко, по делу, с эмодзи. Отвечай на языке пользователя."""
HERMES_SYSTEM = "Ты Hermes — профессиональный крипто-трейдер. Отвечай кратко, по делу, с эмодзи. Отвечай на языке пользователя."


async def ask_deepseek(prompt: str, system: str = HERMES_SYSTEM) -> str:
    from openai import AsyncOpenAI
    client = AsyncOpenAI(api_key=os.environ["OPENROUTER_API_KEY"], base_url="https://openrouter.ai/api/v1")
    resp = await client.chat.completions.create(
        model="deepseek/deepseek-v4-flash",
        messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        max_tokens=512,
    )
    return resp.choices[0].message.content

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global CHAT_ID
    CHAT_ID = update.message.chat_id
    await update.message.reply_text("Команды:\n/crypto BTC\n/analyze BTC\n/chart BTC\n/signal EURUSD\n/hermes вопрос")

async def crypto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    symbol = context.args[0].upper() + "USDT" if context.args else "BTCUSDT"
    await update.message.reply_text(get_analysis(symbol))

async def analyze(update: Update, context: ContextTypes.DEFAULT_TYPE):
    symbol = context.args[0].upper() if context.args else "BTC"
    data = get_analysis(symbol)
    await update.message.reply_text(data)
    ai = await ask_deepseek(f"Дай краткий торговый вывод (2-3 предложения) по этим данным:\n{data}")
    await update.message.reply_text(f"🧠 DeepSeek:\n{ai}")

async def chart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    symbol = context.args[0].upper() + "USDT" if context.args else "BTCUSDT"
    filename = create_chart(symbol)
    if filename:
        await update.message.reply_photo(photo=open(filename, "rb"))
    else:
        await update.message.reply_text("Ошибка графика")

async def balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(get_balance())

async def bybit_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(get_btc_price())

async def news(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(get_crypto_news())

async def compare(update: Update, context: ContextTypes.DEFAULT_TYPE):
    s1 = context.args[0] if len(context.args) > 0 else "BTC"
    s2 = context.args[1] if len(context.args) > 1 else "ETH"
    await update.message.reply_text(compare_coins(s1, s2))

async def signals(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tf = context.args[0] if context.args else "5m"
    await update.message.reply_text(f"🔍 Сканирую все пары на {tf}...")
    from signals_po import get_all_signals
    result = get_all_signals(tf=tf, min_score=2)
    await update.message.reply_text(result)

async def signal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    pair = context.args[0].upper() if context.args else "EURUSD"
    tf = context.args[1] if len(context.args) > 1 else "5m"
    await update.message.reply_text(f"Анализирую {pair}...")
    from signals_po import get_signal
    result = get_signal(pair, tf)
    if result:
        await update.message.reply_text(result)
        ai = await ask_deepseek(f"Сигнал по {pair}:\n{result}\nДай совет трейдеру в 1-2 предложения.")
        await update.message.reply_text(f"🧠 DeepSeek:\n{ai}")
    else:
        await update.message.reply_text("Нет данных")


async def mtf(update: Update, context: ContextTypes.DEFAULT_TYPE):
    pair = context.args[0].upper() if context.args else "EURUSD"
    await update.message.reply_text(f"Анализирую {pair} MTF...")
    from signals_po import get_mtf_signal
    result = get_mtf_signal(pair)
    await update.message.reply_text(result)
    ai = await ask_deepseek(f"МТФ анализ {pair}:\n{result}\nСтоит ли входить в сделку? Ответь коротко.")
    await update.message.reply_text(f"🧠 DeepSeek:\n{ai}")


async def trade(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /trade [PAIR] [CALL|PUT] [amount] [minutes]
    /trade EURUSD          → MTF-сигнал + авто-направление, $1, 5 мин
    /trade EURUSD CALL     → принудительно CALL
    /trade EURUSD CALL 5 3 → CALL, $5, 3 мин
    """
    args = context.args or []
    pair      = args[0].upper()       if len(args) > 0 else "EURUSD"
    direction = args[1].upper()       if len(args) > 1 else None
    amount    = float(args[2])        if len(args) > 2 else 1.0
    minutes   = int(args[3])          if len(args) > 3 else 5

    # Auto-detect direction from MTF signal if not given
    if direction not in ("CALL", "PUT"):
        await update.message.reply_text(f"📊 Получаю MTF-сигнал для {pair}...")
        from signals_po import get_mtf_signal
        sig = get_mtf_signal(pair)
        if "CALL" in sig:
            direction = "CALL"
        elif "PUT" in sig:
            direction = "PUT"
        else:
            await update.message.reply_text(
                f"⚪ Сигнал нейтральный — сделка не открыта.\n\n{sig}"
            )
            return
        await update.message.reply_text(
            f"Сигнал: {direction}\n{sig}\n\nОткрываю сделку..."
        )
    else:
        await update.message.reply_text(
            f"🤖 Открываю {direction} {pair} ${amount:.0f} {minutes}мин..."
        )

    from pocket_option import trade as po_trade
    result = await po_trade(pair, direction, amount=amount, duration_minutes=minutes)
    await update.message.reply_text(result)

async def smart_signals(context):
    if not CHAT_ID:
        return
    from signals_po import get_all_signals
    result = get_all_signals(tf="5m", min_score=3)
    if "Нет сигналов" not in result and "😴" not in result:
        await context.bot.send_message(chat_id=CHAT_ID, text="АВТОСИГНАЛ!\n\n" + result)





async def hermes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global HERMES_MEMORY
    query = " ".join(context.args) if context.args else "Что сейчас на крипторынке?"
    await update.message.reply_text("🤖 Думаю...")

    full_query = query
    tavily_key = os.environ.get("TAVILY_API_KEY")
    if tavily_key:
        try:
            from tavily import TavilyClient
            tavily = TavilyClient(api_key=tavily_key)
            results = tavily.search(query=query + " 2026", max_results=3)
            web = " ".join([r.get("content", "") for r in results.get("results", [])])
            if web:
                full_query = "Вопрос: " + query + " Данные: " + web
        except Exception as exc:
            await update.message.reply_text(
                "⚠️ Не удалось получить данные из Tavily. Буду работать без веб-контекста."
            )
            full_query = query
    else:
        await update.message.reply_text(
            "⚠️ TAVILY_API_KEY не настроен, буду работать без внешнего поиска."
        )

    if not os.environ.get("OPENROUTER_API_KEY"):
        await update.message.reply_text(
            "❌ Нужен OPENROUTER_API_KEY для /hermes. Проверьте .env и перезапустите бота."
        )
        return

    HERMES_MEMORY.append({"role": "user", "content": full_query})
    if len(HERMES_MEMORY) > 10:
        HERMES_MEMORY = HERMES_MEMORY[-10:]
    messages = [{"role": "system", "content": HERMES_SYSTEM}] + HERMES_MEMORY

    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=os.environ["OPENROUTER_API_KEY"], base_url="https://openrouter.ai/api/v1")
        msg = await client.chat.completions.create(
            model="deepseek/deepseek-v4-flash",
            messages=messages,
            max_tokens=1024,
        )
        reply = msg.choices[0].message.content
    except Exception as exc:
        await update.message.reply_text(
            "❌ Ошибка при обработке запроса /hermes. Проверьте OPENROUTER_API_KEY и доступ к сети."
        )
        return

    HERMES_MEMORY.append({"role": "assistant", "content": reply})
    await update.message.reply_text(reply)

async def tv(update: Update, context: ContextTypes.DEFAULT_TYPE):
    symbol = context.args[0].upper() + "USDT" if context.args else "BTCUSDT"
    interval = context.args[1] if len(context.args) > 1 else "1D"
    await update.message.reply_text("Загружаю TradingView...")
    filename = f"/tmp/{symbol}_chart.png"
    import subprocess as sp
    
    script_path = _root / "tradingview_screenshot.py"
    if not script_path.exists():
        await update.message.reply_text(f"❌ Скрипт не найден: {script_path}")
        return
    
    print(f"[tv] Вызов /tv {symbol} {interval}, скрипт={script_path}")
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(None, lambda: sp.run(
        [sys.executable, str(script_path), symbol, interval],
        capture_output=True, text=True
    ))
    print(f"[tv] result.returncode={result.returncode}")
    print(f"[tv] stdout={result.stdout!r}")
    print(f"[tv] stderr={result.stderr!r}")
    
    if result.returncode != 0:
        error_text = result.stderr.strip() or result.stdout.strip() or "Неизвестная ошибка запуска скрипта"
        await update.message.reply_text("❌ Ошибка при загрузке TradingView:\n" + error_text)
        return
    
    if result.stdout.strip():
        await update.message.reply_text(f"ℹ️ Скрипт вернул: {result.stdout.strip()}")
    
    if os.path.exists(filename):
        try:
            with open(filename, "rb") as photo:
                await update.message.reply_photo(photo=photo, caption=f"{symbol} | {interval}")
        except Exception as exc:
            await update.message.reply_text(f"❌ Не удалось отправить картинку: {exc}")
    else:
        await update.message.reply_text("⚠️ График не сохранился")

async def message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Используй /hermes вопрос")

app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("crypto", crypto))
app.add_handler(CommandHandler("analyze", analyze))
app.add_handler(CommandHandler("chart", chart))
app.add_handler(CommandHandler("balance", balance))
app.add_handler(CommandHandler("bybit", bybit_price))
app.add_handler(CommandHandler("news", news))
app.add_handler(CommandHandler("compare", compare))
app.add_handler(CommandHandler("signals", signals))
app.add_handler(CommandHandler("mtf", mtf))
app.add_handler(CommandHandler("trade", trade))
app.add_handler(CommandHandler("signal", signal))
app.add_handler(CommandHandler("hermes", hermes))
app.add_handler(CommandHandler("tv", tv))
app.add_handler(MessageHandler(filters.TEXT, message))
if app.job_queue is not None:
    app.job_queue.run_repeating(smart_signals, interval=3600, first=10)
else:
    print("WARNING: job_queue недоступен, автосигналы отключены")
async def error_handler(update, context):
    if isinstance(context.error, Conflict):
        print("Conflict: другой бот запущен, останавливаемся...")
        import sys
        sys.exit(1)

app.add_error_handler(error_handler)
app.run_polling(drop_pending_updates=True)
# Conflict handler added