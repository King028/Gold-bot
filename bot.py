import yfinance as yf
import pandas as pd
import requests, csv, os, json
from datetime import datetime
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")
STATE_FILE = "state.json"
JOURNAL_FILE = "journal.csv"
def send(msg):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": CHAT_ID, "text": msg})
def load_state():
    if os.path.exists(STATE_FILE): return json.load(open(STATE_FILE))
    return {"active": None, "sessions_done": [], "day": ""}
def save_state(s):
    json.dump(s, open(STATE_FILE, "w"))
def save_trade(date, direction, entry, sl, tp, result, pips):
    if not os.path.exists(JOURNAL_FILE):
        with open(JOURNAL_FILE, "w", newline="") as f: csv.writer(f).writerow(["date","direction","entry","sl","tp","result","pips"])
    with open(JOURNAL_FILE, "a", newline="") as f: csv.writer(f).writerow([date, direction, entry, sl, tp, result, pips])
def get_session(h):
    if 1 <= h <= 6: return "early_morning"
    if 7 <= h <= 11: return "morning"
    if 12 <= h <= 16: return "afternoon"
    if 17 <= h <= 21: return "evening"
    return None
def open_sell(session, price):
    entry = round(price, 2)
    state["active"] = {"dir":"SELL","entry":entry,"sl":round(price+5,2),"tp1":round(price-3,2),"tp2":round(price-5,2),"tp3":round(price-7,2),"tp4":round(price-10,2),"stage":0}
    state["sessions_done"].append(session)
    send(f"Instant Execution Signal\n\nXAUUSD SELL NOW\n\nABOVE {entry}\n\nSL: {state['active']['sl']}\nTP1: {state['active']['tp1']}\nTP2: {state['active']['tp2']}\nTP3: {state['active']['tp3']}\nTP4: {state['active']['tp4']}\n\nAs Always, Trade Safe with the appropriate lot size and EP Range.")
def open_buy(session, price):
    entry = round(price, 2)
    state["active"] = {"dir":"BUY","entry":entry,"sl":round(price-5,2),"tp1":round(price+3,2),"tp2":round(price+5,2),"tp3":round(price+7,2),"tp4":round(price+10,2),"stage":0}
    state["sessions_done"].append(session)
    send(f"Instant Execution Signal\n\nXAUUSD BUY NOW\n\nBELOW {entry}\n\nSL: {state['active']['sl']}\nTP1: {state['active']['tp1']}\nTP2: {state['active']['tp2']}\nTP3: {state['active']['tp3']}\nTP4: {state['active']['tp4']}\n\nAs Always, Trade Safe with the appropriate lot size and EP Range.")
def maybe_open(price, ema200, ema50, rsi):
    session = get_session(now.hour)
    if session is None: return
    if session in state["sessions_done"]: return
    if len(state["sessions_done"]) >= 4: return
    if abs(price - ema200) < 2: return
    if price < ema200 and ema50 < ema200 and 35 <= rsi <= 55: open_sell(session, price)
    if price > ema200 and ema50 > ema200 and 45 <= rsi <= 65: open_buy(session, price)
def check_active(price):
    d = state["active"]
    if d["dir"] == "SELL": check_sell(price, d)
    if d["dir"] == "BUY": check_buy(price, d)
def check_sell(price, d):
    if price >= d["sl"]: close_trade("SELL", d, "LOSS", -50)
    if price <= d["tp4"]: close_trade("SELL", d, "WIN", 100)
    if d["stage"] == 2 and price <= d["tp3"]: send("TP3 Hit\n\nCongratulations \U0001f389")
    if d["stage"] == 1 and price <= d["tp2"]: send(f"TP2 Hit\nModify SL to {round(d['entry']-2,2)} to secure some profits")
    if d["stage"] == 0 and price <= d["tp1"]: send(f"TP1 Hit\nModify SL to {d['entry']} to secure trade")
    if d["stage"] == 2 and price <= d["tp3"]: d["stage"] = 3
    if d["stage"] == 1 and price <= d["tp2"]: d["stage"] = 2
    if d["stage"] == 0 and price <= d["tp1"]: d["stage"] = 1
def check_buy(price, d):
    if price <= d["sl"]: close_trade("BUY", d, "LOSS", -50)
    if price >= d["tp4"]: close_trade("BUY", d, "WIN", 100)
    if d["stage"] == 2 and price >= d["tp3"]: send("TP3 Hit\n\nCongratulations \U0001f389")
    if d["stage"] == 1 and price >= d["tp2"]: send(f"TP2 Hit\nModify SL to {round(d['entry']+2,2)} to secure some profits")
    if d["stage"] == 0 and price >= d["tp1"]: send(f"TP1 Hit\nModify SL to {d['entry']} to secure trade")
    if d["stage"] == 2 and price >= d["tp3"]: d["stage"] = 3
    if d["stage"] == 1 and price >= d["tp2"]: d["stage"] = 2
    if d["stage"] == 0 and price >= d["tp1"]: d["stage"] = 1
def close_trade(direction, d, result, pips):
    if result == "LOSS": send("SL hit\n\nWe take full responsibility")
    if result == "WIN": send("TP4 Hit\n\nClose Trade Now\nCongratulations \U0001f389\U0001f388\U0001f37e")
    save_trade(today, direction, d["entry"], d["sl"], d["tp3"], result, pips)
    state["active"] = None
now = datetime.now()
today = now.strftime("%d/%m")
if now.weekday() >= 5: print("Weekend, market closed"); exit()
if today in ["25/12", "26/12", "01/01"]: print("Holiday, market closed"); exit()
state = load_state()
if state["day"] != today: state = {"active": None, "sessions_done": [], "day": today}
df = yf.download("GC=F", interval="5m", period="2d", progress=False, auto_adjust=True)
df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
last_candle_time = df.index[-1].to_pydatetime().replace(tzinfo=None)
if (now - last_candle_time).total_seconds() > 3600: print("Stale data, market closed"); exit()
df['EMA50'] = df['Close'].ewm(span=50).mean()
df['EMA200'] = df['Close'].ewm(span=200).mean()
delta = df['Close'].diff()
gain = delta.where(delta > 0, 0).rolling(14).mean()
loss = -delta.where(delta < 0, 0).rolling(14).mean()
df['RSI'] = 100 - (100 / (1 + gain/loss))
last = df.iloc[-2]
price = float(last['Close'])
ema200 = float(last['EMA200'])
ema50 = float(last['EMA50'])
rsi = float(last['RSI'])
if state["active"] is None: maybe_open(price, ema200, ema50, rsi)
if state["active"] is not None: check_active(price)
save_state(state)
print("Done. Price:", price)
