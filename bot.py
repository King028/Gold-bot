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

def get_spot_price():
    # Real Spot Gold Price - same as Exness
    try:
        r = requests.get("https://data-asg.goldprice.org/dbXRates/USD", timeout=10).json()
        return float(r['items'][0]['curr'] + r['items'][0]['xauPrice']) if 'xauPrice' in r['items'][0] else float(r['items'][0]['xauPrice'])
    except:
        try:
            r2 = requests.get("https://api.metals.live/v1/spot?metal=gold", timeout=10).json()
            return float(r2[0]['price'])
        except:
            return None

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

    # Trend from GC=F - reliable for 1H and 15m
    df_h1 = yf.download("GC=F", period="5d", interval="1h")
    df_h1 = df_h1.dropna()
    if hasattr(df_h1.columns, 'get_level_values'):
        try: df_h1.columns = df_h1.columns.get_level_values(0)
        except: pass
    price_h1 = float(df_h1['Close'].iloc[-1])
    ema200_h1 = df_h1['Close'].ewm(span=200).mean().iloc[-1]
    ema50_h1 = df_h1['Close'].ewm(span=50).mean().iloc[-1]

    df_m15 = yf.download("GC=F", period="5d", interval="15m")
    df_m15 = df_m15.dropna()
    if hasattr(df_m15.columns, 'get_level_values'):
        try: df_m15.columns = df_m15.columns.get_level_values(0)
        except: pass
    price_trend = float(df_m15['Close'].iloc[-1])
    ema50_m15 = df_m15['Close'].ewm(span=50).mean().iloc[-1]

    # Entry price from Spot - to match Exness
    spot = get_spot_price()
    if spot is None:
        # If spot API fails, use GC=F minus 25 offset as backup
        spot = price_trend - 25.0

    if price_h1 > ema200_h1 and price_h1 > ema50_h1 and price_trend > ema50_m15:
        entry = spot
        sl = entry - RISK
        tp = entry + REWARD
        send(f"🟢 GOLD BUY - TREND UP\n\nNews Check: No High Impact News\n1H Trend: UP\n15m Confirm: UP\nSpot Price: {entry:.2f}\n\nEntry: {entry:.2f}\nSL: {sl:.2f}\nTP: {tp:.2f}\n\nLot: 0.01\nPut SL and TP in same order window, click BUY immediately.")

    elif price_h1 < ema200_h1 and price_h1 < ema50_h1 and price_trend < ema50_m15:
        entry = spot
        sl = entry + RISK
        tp = entry - REWARD
        send(f"🔴 GOLD SELL - TREND DOWN\n\nNews Check: No High Impact News\n1H Trend: DOWN\n15m Confirm: DOWN\nSpot Price: {entry:.2f}\n\nEntry: {entry:.2f}\nSL: {sl:.2f}\nTP: {tp:.2f}\n\nLot: 0.01\nPut SL and TP in same order window, click SELL immediately.")

    else:
        send(f"⚪ NO TRADE - No Clear Trend\n\nSpot Price: {spot:.2f}\nNews Check: Clear\n1H Trend and 15m do not agree, we wait.")

check()
