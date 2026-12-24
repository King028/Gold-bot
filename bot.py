import yfinance as yf
import pandas as pd
import requests, time, csv, os
from datetime import datetime

TELEGRAM_TOKEN = "PASTE_YOUR_TOKEN_HERE"
CHAT_ID = "YOUR_CHAT_ID"
JOURNAL_FILE = "journal.csv"

def send_telegram(msg):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": CHAT_ID, "text": msg})

def save_trade(date, direction, entry, sl, tp, result, pips):
    if not os.path.exists(JOURNAL_FILE):
        with open(JOURNAL_FILE, "w", newline="") as f:
            csv.writer(f).writerow(["date","direction","entry","sl","tp","result","pips"])
    with open(JOURNAL_FILE, "a", newline="") as f:
        csv.writer(f).writerow([date, direction, entry, sl, tp, result, pips])

def get_data():
    df = yf.download("GC=F", interval="5m", period="2d", progress=False, auto_adjust=True)
    df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
    df['EMA50'] = df['Close'].ewm(span=50).mean()
    df['EMA200'] = df['Close'].ewm(span=200).mean()
    # RSI
    delta = df['Close'].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = -delta.where(delta < 0, 0).rolling(14).mean()
    df['RSI'] = 100 - (100 / (1 + gain/loss))
    return df

active = None
signals_today = 0
last_day = ""
sessions_done = set()

def get_session(hour):
    if 1 <= hour <= 6:
        return "early_morning"
    if 7 <= hour <= 11:
        return "morning"
    if 12 <= hour <= 16:
        return "afternoon"
    if 17 <= hour <= 21:
        return "evening"
    return None

def run():
    global active, signals_today, last_day, sessions_done
    now = datetime.now()
    today_str = now.strftime("%d/%m")
    hour = now.hour

    # Reset daily count
    if today_str != last_day:
        last_day = today_str
        signals_today = 0
        sessions_done = set()

    df = get_data()
    last = df.iloc[-1]
    price = float(last['Close'])
    ema200 = float(last['EMA200'])
    ema50 = float(last['EMA50'])
    rsi = float(last['RSI'])

    # ===== STEP 1 - SIGNAL ALONE =====
    if active is None:
        session = get_session(hour)
        # Only in best sessions, max 1 per session, max 4 per day
        if session is None or session in sessions_done or signals_today >= 4:
            return

        # Strong setup only - not every candle
        is_buy = price > ema200 and ema50 > ema200 and rsi < 65
        is_sell = price < ema200 and ema50 < ema200 and rsi > 35

        if is_sell:
            entry = round(price, 2)
            sl = round(price + 5, 2)
            tp1 = round(price - 3, 2)
            tp2 = round(price - 5, 2)
            tp3 = round(price - 7, 2)
            tp4 = round(price - 10, 2)
            active = {"dir":"SELL","entry":entry,"sl":sl,"tp1":tp1,"tp2":tp2,"tp3":tp3,"tp4":tp4,"stage":0}
            sessions_done.add(session)
            signals_today += 1
            send_telegram(f"Instant Execution Signal\n\nXAUUSD SELL NOW\n\nABOVE {entry}\n\nSL: {sl}\nTP1: {tp1}\nTP2: {tp2}\nTP3: {tp3}\nTP4: {tp4}\n\nAs Always, Trade Safe with the appropriate lot size and EP Range.")
            print("SELL SIGNAL", entry)
        elif is_buy:
            entry = round(price, 2)
            sl = round(price - 5, 2)
            tp1 = round(price + 3, 2)
            tp2 = round(price + 5, 2)
            tp3 = round(price + 7, 2)
            tp4 = round(price + 10, 2)
            active = {"dir":"BUY","entry":entry,"sl":sl,"tp1":tp1,"tp2":tp2,"tp3":tp3,"tp4":tp4,"stage":0}
            sessions_done.add(session)
            signals_today += 1
            send_telegram(f"Instant Execution Signal\n\nXAUUSD BUY NOW\n\nBELOW {entry}\n\nSL: {sl}\nTP1: {tp1}\nTP2: {tp2}\nTP3: {tp3}\nTP4: {tp4}\n\nAs Always, Trade Safe with the appropriate lot size and EP Range.")
            print("BUY SIGNAL", entry)
        return

    # ===== STEP 2 - TRADE IS RUNNING, TELL MODIFY / CLOSE =====
    d = active
    today = today_str

    if d["dir"] == "SELL":
        # SL HIT
        if price >= d["sl"]:
            send_telegram("SL hit\n\nWe take full responsibility")
            save_trade(today, "SELL", d["entry"], d["sl"], d["tp3"], "LOSS", -50)
            active = None
            return
        # TP4 HIT - Final
        if price <= d["tp4"]:
            send_telegram("TP4 Hit\n\nClose Trade Now\nCongratulations 🎉🎈🍾")
            save_trade(today, "SELL", d["entry"], d["sl"], d["tp4"], "WIN", 100)
            active = None
            return
        # TP3 HIT
        if d["stage"] == 2 and price <= d["tp3"]:
            send_telegram("TP3 Hit\n\nCongratulations 🎉")
            d["stage"] = 3
            return
        # TP2 HIT - Modify to secure profit
        if d["stage"] == 1 and price <= d["tp2"]:
            new_sl = round(d["entry"] - 2, 2)
            send_telegram(f"TP2 Hit\nModify SL to {new_sl} to secure some profits")
            d["stage"] = 2
            return
        # TP1 HIT - Modify to entry
        if d["stage"] == 0 and price <= d["tp1"]:
            send_telegram(f"TP1 Hit\nModify SL to {d['entry']} to secure trade")
            d["stage"] = 1
            return

    if d["dir"] == "BUY":
        if price <= d["sl"]:
            send_telegram("SL hit\n\nWe take full responsibility")
            save_trade(today, "BUY", d["entry"], d["sl"], d["tp3"], "LOSS", -50)
            active = None
            return
        if price <= d["tp4"]:
            pass
        if price >= d["tp4"]:
            send_telegram("TP4 Hit\n\nClose Trade Now\nCongratulations 🎉🎈🍾")
            save_trade(today, "BUY", d["entry"], d["sl"], d["tp4"], "WIN", 100)
            active = None
            return
        if d["stage"] == 2 and price >= d["tp3"]:
            send_telegram("TP3 Hit\n\nCongratulations 🎉")
            d["stage"] = 3
            return
        if d["stage"] == 1 and price >= d["tp2"]:
            new_sl = round(d["entry"] + 2, 2)
            send_telegram(f"TP2 Hit\nModify SL to {new_sl} to secure some profits")
            d["stage"] = 2
            return
        if d["stage"] == 0 and price >= d["tp1"]:
            send_telegram(f"TP1 Hit\nModify SL to {d['entry']} to secure trade")
            d["stage"] = 1
            return

def weekly_report():
    if not os.path.exists(JOURNAL_FILE):
        return
    df = pd.read_csv(JOURNAL_FILE)
    gross_profit = df[df['pips']>0]['pips'].sum()
    gross_loss = df[df['pips']<0]['pips'].sum()
    net = gross_profit + gross_loss
    msg = "Our Weekly Signal Performance Report\n\n"
    for date, group in df.groupby("date"):
        msg += f"{date}\n"
        for _, row in group.iterrows():
            icon = "✅" if row['pips']>0 else "❌"
            msg += f"XAUUSD: {int(row['pips'])}{icon}\n"
        msg += "\n"
    msg += f"Gross Loss: {int(gross_loss)} pips❌\nGross Profit: +{int(gross_profit)} pips✅\nNet Profit: +{int(net)} pips✅\n\n0.01 (Lot size) = +${net*0.1:.2f}"
    send_telegram(msg)

# Run every 5 mins
while True:
    try:
        run()
    except Exception as e:
        print("Error", e)
    time.sleep(300)
