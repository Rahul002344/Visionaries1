# backend/app.py
import warnings
warnings.filterwarnings("ignore", category=FutureWarning)

from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3
from pathlib import Path
from embeddings_store import EmbeddingStore
from models import sentiment_pipe, predict_priority, predict_intent
from db_init import init_db
import json, hashlib, time, re, secrets
from datetime import datetime, timedelta

# --- Base setup ---
BASE = Path(__file__).parent
DB = BASE / "tickets.db"
init_db()
es = EmbeddingStore(path=str(BASE / "kb_store"))

app = Flask(__name__)
CORS(app)

# --- Mock Orders ---
MOCK_ORDERS = {
    "55555": {"order_id":"55555","status":"delivered","paid":True,"amount":49.90,"refundable":True},
    "99999": {"order_id":"99999","status":"shipped","paid":True,"amount":129.00,"refundable":False},
}

# --- Init DB Tables ---
def init_extra_tables():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    # accounts
    c.execute('''
      CREATE TABLE IF NOT EXISTS accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT
      )
    ''')
    # conversations
    c.execute('''
      CREATE TABLE IF NOT EXISTS conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_id INTEGER,
        role TEXT,
        message TEXT,
        ts REAL
      )
    ''')
    conn.commit()
    conn.close()

init_extra_tables()

# --- Accounts ---
def register_account(username, password):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    try:
        c.execute('INSERT INTO accounts(username,password) VALUES(?,?)',(username,password))
        conn.commit(); conn.close()
        return {"status":"created","username":username}
    except sqlite3.IntegrityError:
        conn.close()
        return {"status":"exists","username":username}

def authenticate_account(username, password):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute('SELECT id FROM accounts WHERE username=? AND password=?',(username,password))
    row = c.fetchone(); conn.close()
    return {"status":"success","username":username} if row else {"status":"failed","username":username}

# --- Ticket DB ---
def save_ticket(channel, text, priority, intent, sentiment, compliance):
    conn = sqlite3.connect(DB); c = conn.cursor()
    c.execute('''
      INSERT INTO tickets (channel, raw_text, priority, intent, sentiment, compliance_flag)
      VALUES (?,?,?,?,?,?)
    ''',(channel,text,priority,intent,sentiment,int(compliance)))
    tid = c.lastrowid; conn.commit(); conn.close()
    return tid

def update_ticket_priority(ticket_id, priority):
    conn = sqlite3.connect(DB); c = conn.cursor()
    c.execute('UPDATE tickets SET priority=? WHERE id=?',(priority,ticket_id))
    conn.commit(); conn.close()

def log_ai_action(ticket_id, step, detail):
    conn = sqlite3.connect(DB); c = conn.cursor()
    c.execute('INSERT INTO ai_logs(ticket_id,step,detail) VALUES(?,?,?)',(ticket_id,step,detail))
    conn.commit(); conn.close()

# --- Conversation DB ---
def add_conversation(ticket_id, role, message):
    conn = sqlite3.connect(DB); c = conn.cursor()
    c.execute('INSERT INTO conversations(ticket_id,role,message,ts) VALUES(?,?,?,?)',
              (ticket_id,role,message,time.time()))
    conn.commit(); conn.close()

def get_conversation(ticket_id):
    conn = sqlite3.connect(DB); c = conn.cursor()
    c.execute('SELECT role,message,ts FROM conversations WHERE ticket_id=? ORDER BY ts',(ticket_id,))
    rows = c.fetchall(); conn.close()
    return [{"role":r[0],"text":r[1],"ts":r[2]} for r in rows]

# --- Helpers ---
def extract_order_id(text):
    m = re.search(r"#?(\d{5})", text)
    return m.group(1) if m else None

def initiate_refund(order_id, reason="Customer requested refund"):
    rid = f"R-{order_id}-{secrets.token_hex(4)}"
    return {"refund_id":rid,"status":"requested","order_id":order_id,"requested_at":datetime.utcnow().isoformat()}

def generate_password_reset_token(user_identifier):
    token = secrets.token_urlsafe(12)
    return {"reset_link":f"https://demo.example.com/reset?token={token}","expires_at":(datetime.utcnow()+timedelta(hours=1)).isoformat()}

# --- Auto Resolve (always reply) ---
def attempt_auto_resolve(ticket_id, text):
    text_l = text.lower()

    # Billing
    if any(k in text_l for k in ["refund","exchange","return","billing","order"]):
        oid = extract_order_id(text)
        if not oid: return {"status":"ask","reply":"Please provide your 5-digit order ID."}
        if "refund" in text_l:
            refund = initiate_refund(oid)
            log_ai_action(ticket_id,"auto_refund",json.dumps(refund))
            return {"status":"resolved","reply":f"Refund initiated for order #{oid}. Ref ID {refund['refund_id']}."}
        if "exchange" in text_l:
            return {"status":"resolved","reply":f"Exchange initiated for order #{oid}. Please return the item."}
        if "return" in text_l:
            return {"status":"resolved","reply":f"Return scheduled for order #{oid}. Pickup arranged."}
        return {"status":"ask","reply":"Do you want Refund, Exchange or Return?"}

    # Account
    if "account" in text_l or "login" in text_l or "password" in text_l:
        parts = text.split()
        if "register" in text_l and len(parts)>=3:
            res = register_account(parts[-2],parts[-1])
            return {"status":"resolved","reply":f"Account {res['username']} {res['status']}."}
        if "login" in text_l and len(parts)>=3:
            res = authenticate_account(parts[-2],parts[-1])
            return {"status":res["status"],"reply":f"Login {res['status']} for {res['username']}."}
        if "reset" in text_l:
            token = generate_password_reset_token("user")
            return {"status":"resolved","reply":f"Password reset link: {token['reset_link']} (valid 1h)"}
        return {"status":"ask","reply":"You can type: register <user> <pass>, login <user> <pass>, or reset password."}

    # Shipping
    if "shipping" in text_l or "delivery" in text_l or "track" in text_l:
        oid = extract_order_id(text)
        if not oid: return {"status":"ask","reply":"Please provide your 5-digit order ID for tracking."}
        stages = ["Packed","Shipped","In transit","Out for delivery","Delivered"]
        idx = int(oid[-1]) % len(stages)
        return {"status":"resolved","reply":f"Order #{oid} tracking: {stages[idx]}."}

    # Technical
    if "technical" in text_l or "issue" in text_l:
        if "app" in text_l: return {"status":"resolved","reply":"Fix: Reinstall the app and clear cache."}
        if "payment" in text_l: return {"status":"resolved","reply":"Fix: Retry after verifying card details."}
        if "slow" in text_l: return {"status":"resolved","reply":"Fix: Update app and check your network."}
        if "notification" in text_l: return {"status":"resolved","reply":"Fix: Enable notifications in app settings."}
        return {"status":"ask","reply":"Please specify issue: app crash, payment, slow, or notification."}

    # Customer care
    if "customer" in text_l or "executive" in text_l or "speak" in text_l:
        update_ticket_priority(ticket_id,"P1")
        return {"status":"escalated","reply":"Connecting to a customer care executive... Ticket escalated."}

    # Default → guess category
    return {"status":"suggest","reply":"I understood your request. Could you clarify if this is Billing, Account, Shipping, Technical, or Customer care?"}

# --- Routes ---
@app.route("/ingest",methods=["POST"])
def ingest():
    d = request.json or {}
    text, channel = d.get("text",""), d.get("channel","web")
    sentiment = "NEUTRAL"
    try: sentiment = sentiment_pipe(text)[0]["label"]
    except: pass
    intent,_ = predict_intent(text)
    priority = predict_priority(text)
    compliance = any(b in text.lower() for b in ["suicide","terror","explosive"])
    if compliance: priority="P1"
    tid = save_ticket(channel,text,priority,intent,sentiment,compliance)
    res = attempt_auto_resolve(tid,text)
    add_conversation(tid,"user",text); add_conversation(tid,"assistant",res["reply"])
    return jsonify({"ticket_id":tid,"priority":priority,"intent":intent,"sentiment":sentiment,"ai_reply":res["reply"],"ai_status":res["status"]})

@app.route("/converse",methods=["POST"])
def converse():
    d = request.json or {}
    tid, msg = d.get("ticket_id"), d.get("message","")
    add_conversation(tid,"user",msg)
    res = attempt_auto_resolve(tid,msg)
    add_conversation(tid,"assistant",res["reply"])
    return jsonify({"reply":res["reply"],"status":res["status"],"conversation":get_conversation(tid)})

@app.route("/tickets",methods=["GET"])
def tickets():
    conn=sqlite3.connect(DB);c=conn.cursor()
    c.execute("SELECT id,channel,priority,intent,sentiment,compliance_flag,created_at,raw_text FROM tickets ORDER BY created_at DESC LIMIT 100")
    rows=c.fetchall(); conn.close()
    cols=["id","channel","priority","intent","sentiment","compliance_flag","created_at","raw_text"]
    return jsonify([dict(zip(cols,r)) for r in rows])

@app.route("/conversation/<int:tid>",methods=["GET"])
def get_conv(tid):
    return jsonify(get_conversation(tid))

# --- Run ---
if __name__=="__main__":
    app.run(host="0.0.0.0",port=8000,debug=True)
