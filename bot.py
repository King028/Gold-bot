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
        send(f"⚪ NO TRADE - HIGH IMPACT NEWS\n\nNews: {news}\nWe wait because news can change Gold price suddenly.")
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
        send(f"⚪ NO TRADE - No Clear Trend\n\nSpot Price: {spot:.2f}\nNews Check: Clear\n1H Trend and 15m do not agree, we wait. Next check in next session.")
        return
    direction = "BUY" if is_up else "SELL"
    emoji = "🟢" if is_up else "🔴"
    sign = 1 if is_up else -1
    e1 = spot
    sl1 = e1 - sign*6.0
    tp1 = e1 + sign*12.0
    e2 = float(df_m15['Close'].ewm(span=50).mean().iloc[-1]) - 25.0
    sl2 = e2 - sign*6.0
    tp2 = e2 + sign*12.0
    e3 = (high_20 - 25.0) if is_up else (low_20 - 25.0)
    sl3 = e3 - sign*8.0
    tp3 = e3 + sign*16.0
    send(f"""{emoji} GOLD {direction} - 3 SIGNALS FOR THIS SESSION - Pick ONLY 1

Spot: {spot:.2f} | 1H Trend: {'UP' if is_up else 'DOWN'} | News: Clear

--- SIGNAL 1: TREND / MARKET ---
Enter NOW at Market
Entry: {e1:.2f}
SL: {sl1:.2f} (Risk $0.60)
TP: {tp1:.2f} (Reward $1.20)
Use: If you want to enter immediately

--- SIGNAL 2: PULLBACK / LIMIT ---
Wait for price to come back
Entry: {e2:.2f} LIMIT
SL: {sl2:.2f}
TP: {tp2:.2f}
Use: Best entry, less risk. Put as Limit Order.

--- SIGNAL 3: BREAKOUT ---
Only if price breaks out
Entry: {e3:.2f} STOP
SL: {sl3:.2f}
TP: {tp3:.2f}
Use: Only if price breaks High/Low strongly.

⚠️ RULE: Take ONLY 1 of the 3. Do NOT take all 3.
Lot: 0.01 ONLY. Balance $20 - protect it.""")

def monitor():
    df_h1, df_m15 = get_data()
    price_m15 = float(df_m15['Close'].iloc[-1])
    spot = get_spot_price()
    if spot is None:
        spot = price_m15 - 25.0
    ema50_m15 = float(df_m15['Close'].ewm(span=50).mean().iloc[-1])
    diff = abs(spot - (ema50_m15 - 25.0))
    if diff > 6.0:
        send(f"""🔔 TRADE CHECK - PROTECT PROFIT

Current Gold Price: {spot:.2f}

If your trade is in profit of +$0.50 or more:
👉 MOVE SL TO ENTRY PRICE (Breakeven)
Now you cannot lose.

If your trade is in profit of +$1.00 or more:
👉 CLOSE HALF or MOVE TP closer. Secure profit.
Do not let a winning trade turn to losing trade.

If price hit your TP: Close and STOP for this session.
If price hit your SL: Close and WAIT for next session (12 PM or 3 PM).""")

if len(sys.argv) > 1 and sys.argv[1] == "monitor":
    monitor()
else:
    send_signals()
