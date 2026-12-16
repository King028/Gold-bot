import yfinance as yf
import os
import requests
import sys
from datetime import datetime, timezone

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN") or os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID") or os.getenv("CHAT_ID")

def send(msg):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": CHAT_ID, "text": msg})

def get_spot_price():
    try:
        r = requests.get("https://data-asg.goldprice.org/dbXRates/USD", timeout=10).json()
        return float(r['items'][0]['xauPrice'])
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

def get_data():
    df_h1 = yf.download("GC=F", period="5d", interval="1h")
    df_h1 = df_h1.dropna()
    if hasattr(df_h1.columns, 'get_level_values'):
        try: df_h1.columns = df_h1.columns.get_level_values(0)
        except: pass
    df_m15 = yf.download("GC=F", period="5d", interval="15m")
    df_m15 = df_m15.dropna()
    if hasattr(df_m15.columns, 'get_level_values'):
        try: df_m15.columns = df_m15.columns.get_level_values(0)
        except: pass
    return df_h1, df_m15

def send_signals():
    news = check_news()
    if news:
        send(f"⚪ NO TRADE - HIGH IMPACT NEWS\n\nNews: {news}")
        return
    df_h1, df_m15 = get_data()
    price_h1 = float(df_h1['Close'].iloc[-1])
    ema200_h1 = float(df_h1['Close'].ewm(span=200).mean().iloc[-1])
    ema50_h1 = float(df_h1['Close'].ewm(span=50).mean().iloc[-1])
    price_m15 = float(df_m15['Close'].iloc[-1])
    ema50_m15 = float(df_m15['Close'].ewm(span=50).mean().iloc[-1])
    high_20 = float(df_m15['High'].tail(20).max())
    low_20 = float(df_m15['Low'].tail(20).min())
    spot = get_spot_price()
    if spot is None:
        spot = price_m15 - 25.0
    is_up = price_h1 > ema200_h1 and price_h1 > ema50_h1 and price_m15 > ema50_m15
    is_down = price_h1 < ema200_h1 and price_h1 < ema50_h1 and price_m15 < ema50_m15
    if not is_up and not is_down:
        send(f"⚪ NO TRADE\n\nSpot: {spot:.2f}\nNo clear trend, we wait for next best hour.")
        return
    direction = "BUY" if is_up else "SELL"
    word = "BELOW" if is_up else "ABOVE"
    sign = 1 if is_up else -1
    e1 = spot
    sl1 = e1 - sign*12.0
    tp1_1 = e1 + sign*6.0
    tp1_2 = e1 + sign*13.0
    tp1_3 = e1 + sign*20.0
    e2 = float(df_m15['Close'].ewm(span=50).mean().iloc[-1]) - 25.0
    if (direction == "BUY" and e2 >= spot) or (direction == "SELL" and e2 <= spot):
        e2 = spot
    sl2 = e2 - sign*12.0
    tp2_1 = e2 + sign*6.0
    tp2_2 = e2 + sign*13.0
    tp2_3 = e2 + sign*20.0
    e3 = (high_20 - 25.0) if is_up else (low_20 - 25.0)
    if (direction == "BUY" and e3 <= spot) or (direction == "SELL" and e3 >= spot):
        e3 = spot
    sl3 = e3 - sign*12.0
    tp3_1 = e3 + sign*6.0
    tp3_2 = e3 + sign*13.0
    tp3_3 = e3 + sign*20.0
    send(f"""Instant Execution Signal

XAUUSD {direction} NOW
{word} {e1:.0f}

SL: {sl1:.0f}
TP1: {tp1_1:.0f}
TP2: {tp1_2:.2f}
TP3: {tp1_3:.2f}

As Always, Trade Safe with the appropriate lot size and EP Range.
Lot: 0.01

--- SIGNAL 2: PULLBACK ---
XAUUSD {direction} LIMIT
Entry: {e2:.2f}
SL: {sl2:.2f}
TP1: {tp2_1:.2f} | TP2: {tp2_2:.2f} | TP3: {tp2_3:.2f}

--- SIGNAL 3: BREAKOUT ---
XAUUSD {direction} STOP
Entry: {e3:.2f}
SL: {sl3:.2f}
TP1: {tp3_1:.2f} | TP2: {tp3_2:.2f} | TP3: {tp3_3:.2f}

Pick ONLY 1. Write in Excel: Date, Hour, Entry, SL, TP1, TP2, TP3.""")

def monitor():
    df_h1, df_m15 = get_data()
    price_m15 = float(df_m15['Close'].iloc[-1])
    spot = get_spot_price()
    if spot is None:
        spot = price_m15 - 25.0
    send(f"""🔔 LIVE UPDATE - Gold Now: {spot:.2f}

If you are in a trade now, check:

If price hit TP1 -> TP1 Hit
Congratulations 🎉
Move SL to Entry Price

If price hit TP2 -> TP2 Hit
Congratulations 🎉
Close half, move SL to TP1

If price hit TP3 -> TP3 Hit
Congratulations 🎉
Close trade now on {spot:.0f}

If profit was high and now dropping -> Close trade now on {spot:.0f}
Congratulations 🎉 - Secure profit, do not let it turn to loss.

If price hit SL -> SL Hit
Close trade, wait for next session.""")

if len(sys.argv) > 1 and sys.argv[1] == "monitor":
    monitor()
else:
    send_signals()
