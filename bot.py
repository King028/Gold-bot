import yfinance as yf
import pandas as pd
import requests, csv, os, json
from datetime import datetime, timedelta

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")
STATE_FILE = "state.json"
JOURNAL_FILE = "journal.csv"

def send(msg):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": CHAT_ID, "text": msg})

def load_state():
    if os.path.exists(STATE_FILE):
        return json.load(open(STATE_FILE))
    return {"active": None, "sessions_done": [], "day": ""}

def save_state(s):
    json.dump(s, open(STATE_FILE, "w"))

def save_trade(date, direction, entry, sl, tp, result, pips):
    if not os.path.exists(JOURNAL_FILE):
        with open(JOURNAL_FILE, "w", newline="") as f:
            csv.writer(f).writerow(["date","direction","entry","sl","tp","result","pips"])
    with open(JOURNAL_FILE, "a", newline="") as f:
        csv.writer(f).writerow([date, direction, entry, sl, tp, result, pips])

def get_session(h):
    if 1 <= h <= 6: return "early_morning"
    if 7 <= h <= 11: return "morning"
    if 12 <= h <= 16: return "afternoon"
    if 17 <= h <= 21: return "evening"
    return None

def open_sell(session, price):
    entry = round(price, 2)
    state["active"] = {"dir": "SELL", "entry": entry, "sl": round(price + 5, 2),
        "tp1": round(price - 5, 2), "tp2": round(price - 10, 2),
        "tp3": round(price - 15, 2), "tp4": round(price - 20, 2), "stage": 0}
    state["sessions_done"].append(session)
    send(f"Instant Execution Signal\n\nXAUUSD SELL NOW\n\nABOVE {entry}\n\nSL: {state['active']['sl']}\nTP1: {state['active']['tp1']}\nTP2: {state['active']['tp2']}\nTP3: {state['active']['tp3']}\nTP4: {state['active']['tp4']}")

def open_buy(session, price):
    entry = round(price, 2)
    state["active"] = {"dir": "BUY", "entry": entry, "sl": round(price - 5, 2),
        "tp1": round(price + 5, 2), "tp2": round(price + 10, 2),
        "tp3": round(price + 15, 2), "tp4": round(price + 20, 2), "stage": 0}
    state["sessions_done"].append(session)
    send(f"Instant Execution Signal\n\nXAUUSD BUY NOW\n\nBELOW {entry}\n\nSL: {state['active']['sl']}\nTP1: {state['active']['tp1']}\nTP2: {state['active']['tp2']}\nTP3: {state['active']['tp3']}\nTP4: {state['active']['tp4']}")

def maybe_open(price, ema200, ema50, rsi):
    session = get_session(now.hour)
    if session is None: return
    if session in state["sessions_done"]: return
    if len(state["sessions_done"]) >= 4: return
    if abs(price - ema200) < 3: return
    if price > ema200 and ema50 > ema200 and 30 <= rsi <= 60: open_sell(session, price)
    if price < ema200 and ema50 < ema200 and 40 <= rsi <= 70: open_buy(session, price)

def check_active(price):
    d = state["active"]
    if d["dir"] == "SELL": check_sell(price, d)
    if d["dir"] == "BUY": check_buy(price, d)

def check_sell(price, d):
    if price >= d["sl"]: close_trade("SELL", d, "LOSS", -50)
    if price <= d["tp4"]: close_trade("SELL", d, "WIN", 100)
    if d["stage"] == 2 and price <= d["tp3"]: send("TP3 Hit\n\n
