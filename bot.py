import yfinance as yf
import os
import requests
from datetime import datetime, timezone

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")

RISK = 6.0
REWARD = 12.0

def send(msg):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": CHAT_ID, "text": msg})

def check_news():
    try:
        url = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
        data = requests.get(url, timeout=10).json()
        now = datetime.now(timezone.utc)
        for event in data:
            if event.get("country") != "USD":
                continue
            if event.get("impact") != "High":
                continue
            event_time_str = event.get("date") + " " + event.get("time", "00:00")
            try:
                event_time = datetime.strptime(event_time_str, "%Y-%m-%d %I:%M%p").replace(tzinfo=timezone.utc)
            except:
                continue
            diff = abs((event_time - now).total_seconds() / 3600)
            if diff < 1.5:
                return event.get("title", "High Impact USD News")
        return None
    except:
        return None

def check():
    news = check_news()
    if news:
        send(f"⚪ NO TRADE - HIGH IMPACT NEWS\n\nNews: {news}\nWe wait because news can change Gold price suddenly.")
        return

    # 1H - Main Trend - Using Spot Gold to match Exness
    df_h1 = yf.download("XAUUSD=X", period="5d", interval="1h")
    df_h1 = df_h1.dropna()
    if hasattr(df_h1.columns, 'get_level_values'):
        try: df_h1.columns = df_h1.columns.get_level_values(0)
        except: pass
    price_h1 = float(df_h1['Close'].iloc[-1])
    ema200_h1 = df_h1['Close'].ewm(span=200).mean().iloc[-1]
    ema50_h1 = df_h1['Close'].ewm(span=50).mean().iloc[-1]

    # 15m - Entry confirmation - Using Spot Gold to match Exness
    df_m15 = yf.download("XAUUSD=X", period="5d", interval="15m")
    df_m15 = df_m15.dropna()
    if hasattr(df_m15.columns, 'get_level_values'):
        try: df_m15.columns = df_m15.columns.get_level_values(0)
        except: pass
    price = float(df_m15['Close'].iloc[-1])
    ema50_m15 = df_m15['Close'].ewm(span=50).mean().iloc[-1]

    if price_h1 > ema200_h1 and price_h1 > ema50_h1 and price > ema50_m15:
        entry = price
        sl = price - RISK
        tp = price + REWARD
        send(f"🟢 GOLD BUY - TREND UP\n\nNews Check: No High Impact News\n1H Trend: UP\n15m Confirm
