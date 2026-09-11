import sqlite3
import os
from datetime import datetime
from passlib.context import CryptContext

DATABASE = "email_assistant.db"
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            password TEXT NOT NULL,
            is_admin INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS emails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            sender TEXT NOT NULL,
            subject TEXT NOT NULL,
            body TEXT NOT NULL,
            priority TEXT,
            intent TEXT,
            sentiment TEXT,
            is_spam TEXT DEFAULT 'Not Spam',
            keywords TEXT,
            auto_reply TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    cursor.execute("PRAGMA table_info(emails)")
    columns = [row[1] for row in cursor.fetchall()]
    if "is_spam" not in columns:
        cursor.execute("ALTER TABLE emails ADD COLUMN is_spam TEXT DEFAULT 'Not Spam'")

    admin_password = pwd_context.hash("admin123")
    cursor.execute("""
        INSERT OR IGNORE INTO users (username, email, full_name, password, is_admin)
        VALUES (?, ?, ?, ?, ?)
    """, ("admin", "admin@example.com", "Administrator", admin_password, 1))

    conn.commit()
    conn.close()


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_user(username: str, email: str, full_name: str, password: str):
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO users (username, email, full_name, password) VALUES (?, ?, ?, ?)",
            (username, email, full_name, hash_password(password))
        )
        conn.commit()
        user_id = cursor.lastrowid
        conn.close()
        return user_id
    except sqlite3.IntegrityError:
        conn.close()
        return None


def authenticate_user(username: str, password: str):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    user = cursor.fetchone()
    conn.close()
    if user and verify_password(password, user["password"]):
        return dict(user)
    return None


def get_user_by_id(user_id: int):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    user = cursor.fetchone()
    conn.close()
    return dict(user) if user else None


def get_all_users():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, email, full_name, is_admin, created_at FROM users")
    users = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return users


def save_email(user_id: int, sender: str, subject: str, body: str,
               priority: str, intent: str, sentiment: str, is_spam: str,
               keywords: str, auto_reply: str):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO emails (user_id, sender, subject, body, priority, intent, sentiment, is_spam, keywords, auto_reply)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (user_id, sender, subject, body, priority, intent, sentiment, is_spam, keywords, auto_reply))
    conn.commit()
    email_id = cursor.lastrowid
    conn.close()
    return email_id


def get_user_emails(user_id: int):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM emails WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
    emails = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return emails


def get_email_by_id(email_id: int):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM emails WHERE id = ?", (email_id,))
    email = cursor.fetchone()
    conn.close()
    return dict(email) if email else None


def get_all_emails():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT e.*, u.username FROM emails e
        JOIN users u ON e.user_id = u.id
        ORDER BY e.created_at DESC
    """)
    emails = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return emails


def get_total_emails():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) as count FROM emails")
    result = cursor.fetchone()
    conn.close()
    return result["count"]


def get_total_users():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) as count FROM users WHERE is_admin = 0")
    result = cursor.fetchone()
    conn.close()
    return result["count"]


def get_priority_stats():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT priority, COUNT(*) as count FROM emails GROUP BY priority")
    stats = {row["priority"]: row["count"] for row in cursor.fetchall()}
    conn.close()
    return stats


def get_sentiment_stats():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT sentiment, COUNT(*) as count FROM emails GROUP BY sentiment")
    stats = {row["sentiment"]: row["count"] for row in cursor.fetchall()}
    conn.close()
    return stats


def delete_user(user_id: int):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM emails WHERE user_id = ?", (user_id,))
    cursor.execute("DELETE FROM users WHERE id = ? AND is_admin = 0", (user_id,))
    conn.commit()
    conn.close()


def delete_email(email_id: int):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM emails WHERE id = ?", (email_id,))
    conn.commit()
    conn.close()
