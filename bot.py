import yfinance as yf
import os
import requests

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")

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
    if hasattr(df.columns, 'get_level_values'):
        try:
            df.columns = df.columns.get_level_values(0)
        except:
            pass

    close = df['Close']
    ema200 = close.ewm(span=200).mean().iloc[-1]
    price = float(close.iloc[-1])

    if price > ema200:
        entry = price
        sl = price - RISK
        tp = price + REWARD
        send(f"🟢 GOLD BUY - Exness Standard\n\nEntry: {entry:.2f}\nSL: {sl:.2f}\nTP: {tp:.2f}\n\nLot: 0.01\nType for MT5 exactly as you see am, with 2 decimals.")

    elif price < ema200:
        entry = price
        sl = price + RISK
        tp = price - REWARD
        send(f"🔴 GOLD SELL - Exness Standard\n\nEntry: {entry:.2f}\nSL: {sl:.2f}\nTP: {tp:.2f}\n\nLot: 0.01\nType for MT5 exactly as you see am, with 2 decimals.")

    else:
        send(f"⚪ GOLD NO TRADE\nPrice: {price:.2f}")

check()
