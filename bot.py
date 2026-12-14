import yfinance as yf
import os
import requests

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")

# Settings for Exness Standard
RISK = 4.5
REWARD = 9.0

def send(msg):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": CHAT_ID, "text": msg})

def check():
    df = yf.download("GC=F", period="5d", interval="15m")
    if df.empty:
        return
    df = df.dropna()
    # Flatten if multi-index
    if hasattr(df.columns, 'get_level_values'):
        try:
            df.columns = df.columns.get_level_values(0)
        except:
            pass

    close = df['Close']
    ema200 = close.ewm(span=200).mean().iloc[-1]
    price = float(close.iloc[-1])

    # BUY - price above EMA200
    if price > ema200:
        entry = round(price, 2)
        sl = round(price - RISK, 2)
        tp = round(price + REWARD, 2)
        send(f"🟢 GOLD BUY SIGNAL - Exness Standard\n\nEntry: {entry}\nSL: {sl} (-${RISK})\nTP: {tp} (+${REWARD})\n\nLot: 0.01\nRisk:Reward = 1:2\n\nTip: Enter first, then add SL/TP with Modify if MT5 rejects it.")

    # SELL - price below EMA200
    elif price < ema200:
        entry = round(price, 2)
        sl = round(price + RISK, 2)
        tp = round(price - REWARD, 2)
        send(f"🔴 GOLD SELL SIGNAL - Exness Standard\n\nEntry: {entry}\nSL: {sl} (+${RISK})\nTP: {tp} (-${REWARD})\n\nLot: 0.01\nRisk:Reward = 1:2\n\nTip: Enter first, then add SL/TP with Modify if MT5 rejects it.")

    else:
        send(f"⚪ GOLD NO TRADE - Price dey near EMA200\nPrice: {round(price, 2)}")

check()
