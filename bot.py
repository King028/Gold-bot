import yfinance as yf
import pandas as pd
import requests, os
TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")
def send(msg):
    requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data={"chat_id": CHAT_ID, "text": msg})
df = yf.download("GC=F", interval="15m", period="2d", progress=False, auto_adjust=True)
df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
df['EMA200'] = df['Close'].ewm(span=200).mean()
last = df.iloc[-1]
price = float(last['Close']); ema200 = float(last['EMA200'])
RISK = 3
REWARD = 9
if price > ema200:
    entry = round(price, 1); sl = round(price - RISK, 1); tp = round(price + REWARD, 1)
    msg = f"🔥 Instant Execution Signal 🔥\n\nXAUUSD BUY NOW\n\nBELOW {entry}\n\nSL: {sl}\nTP: {tp}\n\nAs Always, Trade Safe with the appropriate lot size and EP Range"
else:
    entry = round(price, 1); sl = round(price + RISK, 1); tp = round(price - REWARD, 1)
    msg = f"🔥 Instant Execution Signal 🔥\n\nXAUUSD SELL NOW\n\nABOVE {entry}\n\nSL: {sl}\nTP: {tp}\n\nAs Always, Trade Safe with the appropriate lot size and EP Range"
print(msg)
send(msg)