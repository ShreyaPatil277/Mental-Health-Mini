from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3
from datetime import datetime

app = Flask(__name__)
CORS(app)

# ====== DATABASE SETUP ======
def init_db():
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS screening(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phq9_score INTEGER,
            gad7_score INTEGER,
            severity TEXT,
            timestamp TEXT
        );
    """)
    conn.commit()
    conn.close()

init_db()

# ====== SEVERITY LOGIC ======
def get_severity(score):
    if score >= 20: return "Severe"
    if score >= 15: return "Moderately Severe"
    if score >= 10: return "Moderate"
    if score >= 5: return "Mild"
    return "None"

# ====== API: SCREENING ======
@app.post("/screening")
def screening():
    data = request.json
    phq9 = sum(data["phq9"])       
    gad7 = sum(data["gad7"])       

    final_score = phq9 + gad7
    severity = get_severity(final_score)

    # Save to DB
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    cur.execute("INSERT INTO screening(phq9_score, gad7_score, severity, timestamp) VALUES (?, ?, ?, ?)",
                (phq9, gad7, severity, datetime.now()))
    conn.commit()
    conn.close()

    return jsonify({
        "phq9_score": phq9,
        "gad7_score": gad7,
        "severity": severity
    })

if __name__ == "__main__":
    app.run(debug=True)

from flask import request, jsonify
from transformers import pipeline
import sqlite3
from datetime import datetime

# Load sentiment model once
sentiment_model = pipeline("sentiment-analysis")

# =========================
# HELPER: Save flagged chats
# =========================
def save_flagged_message(user_message, score):
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS flagged_messages(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message TEXT,
            sentiment_score REAL,
            timestamp TEXT
        )
    """)
    cur.execute("INSERT INTO flagged_messages(message, sentiment_score, timestamp) VALUES (?, ?, ?)",
                (user_message, score, datetime.now()))
    conn.commit()
    conn.close()


# =========================
# CHAT RESPONSE TEMPLATES
# =========================

def generate_reply(user_message, sentiment_label, sentiment_score):

    empathetic_templates = [
        "Thank you for sharing that. I can imagine it feels heavy. I'm here with you.",
        "It really sounds overwhelming, and it's okay to feel this way. You're not alone.",
        "I'm proud of you for expressing this. It takes courage.",
        "I’m here for you. Let’s take this one step at a time.",
        "That sounds really tough. But you’re doing your best, and that matters."
    ]

    encouraging_templates = [
        "You’re stronger than you think, and I’m here to support you.",
        "I know things may feel difficult, but I truly believe you deserve care and peace.",
        "You’ve made a positive choice by reaching out.",
        "You're doing well by acknowledging your feelings.",
        "You don’t have to go through this alone. I’m right here with you."
    ]

    neutral_supportive = [
        "I hear you. Tell me more about what you're feeling.",
        "Thanks for opening up. I'm listening.",
        "I'm here with you. What happened?",
        "I understand. Let’s explore this together."
    ]

    # Distress detection → more empathetic reply
    if sentiment_label == "NEGATIVE" and sentiment_score > 0.85:
        save_flagged_message(user_message, sentiment_score)
        return "That sounds deeply painful, and I'm really glad you shared it with me. You don’t have to face this alone."

    # Moderate negative or stressed → empathy templates
    if sentiment_label == "NEGATIVE":
        return empathetic_templates[0]

    # Positive → encouraging
    if sentiment_label == "POSITIVE":
        return encouraging_templates[0]

    # Neutral
    return neutral_supportive[0]


# =========================
# FLASK API ROUTE: /chat
# =========================

@app.post("/chat")
def chat():
    data = request.json
    user_message = data["message"]

    # Sentiment analysis
    result = sentiment_model(user_message)[0]
    label = result["label"]
    score = result["score"]

    reply = generate_reply(user_message, label, score)

    return jsonify({
        "reply": reply,
        "sentiment": label,
        "score": score
    })
