import yfinance as yf
import pandas as pd
import requests, csv, os, json, time, random
from datetime import datetime, timedelta, timezone

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")
STATE_FILE = "state.json"
JOURNAL_FILE = "journal.csv"
HISTORY_FILE = "price_history.csv"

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
    entry = int(round(price))
    state["active"] = {"dir": "SELL", "entry": entry, "sl": int(round(price + 5)), "tp1": int(round(price - 5)), "tp2": int(round(price - 10)), "tp3": int(round(price - 15)), "tp4": int(round(price - 20)), "stage": 0}
    state["sessions_done"].append(session)
    send(f"Instant Execution Signal\n\nXAUUSD SELL NOW\n\nABOVE {entry}\n\nSL: {state['active']['sl']}\nTP1: {state['active']['tp1']}\nTP2: {state['active']['tp2']}\nTP3: {state['active']['tp3']}\nTP4: {state['active']['tp4']}")

def open_buy(session, price):
    entry = int(round(price))
    state["active"] = {"dir": "BUY", "entry": entry, "sl": int(round(price - 5)), "tp1": int(round(price + 5)), "tp2": int(round(price + 10)), "tp3": int(round(price + 15)), "tp4": int(round(price + 20)), "stage": 0}
    state["sessions_done"].append(session)
    send(f"Instant Execution Signal\n\nXAUUSD BUY NOW\n\nBELOW {entry}\n\nSL: {state['active']['sl']}\nTP1: {state['active']['tp1']}\nTP2: {state['active']['tp2']}\nTP3: {state['active']['tp3']}\nTP4: {state['active']['tp4']}")

def maybe_open(price, ema200, ema50, rsi):
    session = get_session(now.hour)
    if session is None:
        print(f"DEBUG: No session for hour {now.hour}")
        return
    if session in state["sessions_done"]:
        print(f"DEBUG: Session {session} already done")
        return
    if len(state["sessions_done"]) >= 4:
        print("DEBUG: 4 sessions done")
        return
    if abs(price - ema200) < 3:
        print(f"DEBUG: Blocked - Price too close to EMA200, diff {abs(price-ema200):.2f}")
        return
    if price > ema200 and ema50 > ema200 and 30 <= rsi <= 60: open_sell(session, price)
    elif price < ema200 and ema50 < ema200 and 40 <= rsi <= 70: open_buy(session, price)
    else:
        print(f"DEBUG: No direction match - Price {price:.2f} EMA200 {ema200:.2f} EMA50 {ema50:.2f} RSI {rsi:.1f}")

def check_active(price):
    d = state["active"]
    if d["dir"] == "SELL": check_sell(price, d)
    if d["dir"] == "BUY": check_buy(price, d)

def check_sell(price, d):
    if price >= d["sl"]: close_trade("SELL", d, "LOSS", -50)
    if price <= d["tp4"]: close_trade("SELL", d, "WIN", 100)
    if d["stage"] == 2 and price <= d["tp3"]: send("TP3 Hit\n\nCongratulations\nModify SL to TP1"); d["stage"] = 3
    if d["stage"] == 1 and price <= d["tp2"]: send("TP2 Hit\n\nModify SL to entry"); d["stage"] = 2
    if d["stage"] == 0 and price <= d["tp1"]: send("TP1 Hit\n\nModify SL to entry"); d["stage"] = 1

def check_buy(price, d):
    if price <= d["sl"]: close_trade("BUY", d, "LOSS", -50)
    if price >= d["tp4"]: close_trade("BUY", d, "WIN", 100)
    if d["stage"] == 2 and price >= d["tp3"]: send("TP3 Hit\n\nCongratulations\nModify SL to TP1"); d["stage"] = 3
    if d["stage"] == 1 and price >= d["tp2"]: send("TP2 Hit\n\nModify SL to entry"); d["stage"] = 2
    if d["stage"] == 0 and price >= d["tp1"]: send("TP1 Hit\n\nModify SL to entry"); d["stage"] = 1

def close_trade(direction, d, result, pips):
    if result == "LOSS": send("SL Hit\n\nWe take full responsibility")
    if result == "WIN": send("TP4 Hit\n\nClose Trade Now\n\nCongratulations")
    save_trade(date, direction, d["entry"], d["sl"], d["tp4"], result, pips)
    state["active"] = None

now = datetime.now() + timedelta(hours=1)
date = now.strftime("%Y-%m-%d")
today = now.strftime("%d/%m")
if now.weekday() >= 5: print("Weekend, market closed"); exit()
if today in ["25/12", "26/12", "01/01"]: print("Holiday, market closed"); exit()
state = load_state()
if state["day"] != today: state = {"active": None, "sessions_done": [], "day": today}

df = pd.DataFrame()
headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
try:
    url = "https://query1.finance.yahoo.com/v8/finance/chart/GC=F?range=2d&interval=5m"
    r = requests.get(url, headers=headers, timeout=20)
    j = r.json()
    res = j["chart"]["result"][0]
    ts = res["timestamp"]
    closes = res["indicators"]["quote"][0]["close"]
    df = pd.DataFrame({"Close": closes}, index=pd.to_datetime(ts, unit="s", utc=True))
    df = df.dropna()
    print("Using Yahoo Chart API")
except Exception as e:
    print(f"Yahoo Chart API failed: {e}")
    df = pd.DataFrame()

if df is None or df.empty:
    print("Trying Gold-API backup...")
    try:
        r = requests.get("https://api.gold-api.com/price/XAU", timeout=15)
        live = float(r.json()["price"])
        print(f"Using Gold-API backup, live price {live}")
        # Build history from saved file + live price
        if os.path.exists(HISTORY_FILE):
            df = pd.read_csv(HISTORY_FILE, index_col=0, parse_dates=True)
        else:
            df = pd.DataFrame(columns=["Close"])
        new_row = pd.DataFrame({"Close": [live]}, index=[pd.Timestamp.now(timezone.utc)])
        df = pd.concat([df, new_row])
        df = df.tail(500)
        df.to_csv(HISTORY_FILE)
    except Exception as e:
        print(f"Gold-API failed: {e}")
        df = pd.DataFrame()

if df is None or df.empty:
    print("No price data, will retry next run")
    save_state(state)
    exit()

df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
now_utc = datetime.now(timezone.utc)
last_candle_utc = df.index[-1].to_pydatetime()
if last_candle_utc.tzinfo is None:
    last_candle_utc = last_candle_utc.replace(tzinfo=timezone.utc)
last_candle_utc = last_candle_utc.astimezone(timezone.utc)
if (now_utc - last_candle_utc).total_seconds() > 10800 and len(df) > 5: print("Stale data, market closed"); exit()
df["EMA50"] = df["Close"].ewm(span=50).mean()
df["EMA200"] = df["Close"].ewm(span=200).mean()
delta = df["Close"].diff()
gain = delta.where(delta > 0, 0).rolling(14).mean()
loss = -delta.where(delta < 0, 0).rolling(14).mean()
df["RSI"] = 100 - (100 / (1 + gain / loss))
last = df.iloc[-1]
price = float(last["Close"])
ema200 = float(last["EMA200"])
ema50 = float(last["EMA50"])
rsi = float(last["RSI"])
if pd.isna(rsi): rsi = 50.0
if state["active"] is None: maybe_open(price, ema200, ema50, rsi)
if state["active"] is not None: check_active(price)
save_state(state)
print("Done. Price:", price)
print(f"DEBUG EMA50: {ema50:.2f} EMA200: {ema200:.2f} RSI: {rsi:.1f} Diff: {abs(price-ema200):.2f} Session: {get_session(now.hour)}")
