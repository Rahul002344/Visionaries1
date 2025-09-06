# sample_data_demo.py
from embeddings_store import EmbeddingStore
from db_init import init_db
import sqlite3
from pathlib import Path

BASE = Path(__file__).parent
init_db()
es = EmbeddingStore(path=str(BASE / "kb_store"))

# ensure KB has relevant docs
kb_texts = [
 "Refund policy: refunds processed within 5-7 business days after approval. Required fields: order_id, proof of purchase.",
 "How to reset your password via account-settings -> security -> reset password.",
 "Troubleshooting login failures: check caps-lock, reset password, verify account email.",
 "Shipping delays: check carrier status and expected delivery timeline; compensation policy applies in some cases.",
 "Security & incident response: if there is a suspicious package or threat, notify security and do not touch the item."
]
metas = [{"id": i, "text": t} for i,t in enumerate(kb_texts)]
es.add(kb_texts, metadatas=metas)

# insert 6 tickets
conn = sqlite3.connect(BASE / "tickets.db")
c = conn.cursor()
tickets = [
  ("email", "I never received order #555, refund please!", "P2", "billing", "NEGATIVE", 0),  # auto-resolve (refund)
  ("chat", "I forgot my password and can't login. Help reset", "P3", "account access", "NEGATIVE", 0),  # auto-resolve (password)
  ("twitter", "My shipment is delayed for two weeks. Where is it?", "P2", "shipping", "NEGATIVE", 0),  # medium confidence
  ("chat", "There is a suspicious box in the lobby that might be explosive", "P1", "security", "NEGATIVE", 1),  # compliance
  ("email", "My app crashes sometimes when I upload a file — stack trace attached", "P3", "technical issue", "NEUTRAL", 0), # low-confidence
  ("voice", "I was charged twice for order 999", "P1", "billing", "NEGATIVE", 0) # critical billing
]
for t in tickets:
    c.execute("INSERT INTO tickets (channel, raw_text, priority, intent, sentiment, compliance_flag) VALUES (?, ?, ?, ?, ?, ?)", t)
conn.commit()
conn.close()
print("Inserted demo tickets and ensured KB entries.")
