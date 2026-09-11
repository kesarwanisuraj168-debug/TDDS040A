import os
import json
import re
from datetime import datetime, timedelta
from typing import Optional

from fastapi import FastAPI, Request, Form, Depends, HTTPException, Response
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from jose import jwt, JWTError
from passlib.context import CryptContext

import database as db

SECRET_KEY = os.getenv("SECRET_KEY", "ai-email-assistant-secret-key-2024")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

app = FastAPI(title="AI Email Assistant")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

db.init_db()


def create_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(request: Request) -> Optional[dict]:
    token = request.cookies.get("token")
    if not token:
        return None
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            return None
        user = db.get_user_by_id(int(user_id))
        return user
    except (JWTError, ValueError):
        return None


def require_user(request: Request):
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=302, headers={"Location": "/login"})
    return user


def require_admin(request: Request):
    user = get_current_user(request)
    if not user or not user.get("is_admin"):
        raise HTTPException(status_code=302, headers={"Location": "/admin/login"})
    return user


def analyze_email_content(sender: str, subject: str, body: str) -> dict:
    body_lower = body.lower()
    subject_lower = subject.lower()
    combined = subject_lower + " " + body_lower

    spam_patterns = [
        "click here",
        "claim your prize",
        "winner",
        "lottery",
        "limited time offer",
        "verify your account",
        "urgent transfer",
        "act now",
        "guaranteed income",
        "free gift card",
        "bank account",
        "click below"
    ]
    is_spam = "Spam" if any(pattern in combined for pattern in spam_patterns) else "Not Spam"

    urgent_words = ["urgent", "immediately", "asap", "critical", "emergency", "deadline", "overdue", "past due"]
    high_words = ["important", "priority", "required", "need", "must", "please respond"]
    low_words = ["fyi", "newsletter", "update", "information", "no reply"]

    if any(w in combined for w in urgent_words):
        priority = "Urgent"
    elif any(w in combined for w in high_words):
        priority = "High"
    elif any(w in combined for w in low_words):
        priority = "Low"
    else:
        priority = "Medium"

    question_words = ["?", "how to", "what is", "can you", "could you", "would you"]
    request_words = ["request", "please", "kindly", "would like", "need"]
    complaint_words = ["complaint", "issue", "problem", "disappointed", "frustrated", "unacceptable"]
    thank_words = ["thank", "thanks", "grateful", "appreciate"]
    meeting_words = ["meeting", "schedule", "calendar", "appointment", "conference"]

    if any(w in combined for w in complaint_words):
        intent = "Complaint"
    elif any(w in combined for w in question_words):
        intent = "Inquiry"
    elif any(w in combined for w in request_words):
        intent = "Request"
    elif any(w in combined for w in thank_words):
        intent = "Thank You"
    elif any(w in combined for w in meeting_words):
        intent = "Meeting"
    else:
        intent = "Information"

    positive_words = ["thank", "great", "excellent", "wonderful", "happy", "pleased", "appreciate", "good", "love"]
    negative_words = ["bad", "terrible", "awful", "hate", "angry", "frustrated", "disappointed", "unacceptable", "worst"]
    neutral_words = ["okay", "fine", "alright", "noted", "received", "regarding"]

    pos_count = sum(1 for w in positive_words if w in combined)
    neg_count = sum(1 for w in negative_words if w in combined)

    if pos_count > neg_count:
        sentiment = "Positive"
    elif neg_count > pos_count:
        sentiment = "Negative"
    else:
        sentiment = "Neutral"

    stop_words = {"the", "a", "an", "is", "are", "was", "were", "be", "been", "being", "have", "has", "had",
                  "do", "does", "did", "will", "would", "could", "should", "may", "might", "shall", "can",
                  "to", "of", "in", "for", "on", "with", "at", "by", "from", "as", "into", "through",
                  "during", "before", "after", "above", "below", "between", "and", "but", "or", "nor",
                  "not", "no", "so", "very", "too", "also", "just", "than", "that", "this", "these",
                  "those", "it", "its", "i", "me", "my", "we", "our", "you", "your", "he", "him",
                  "his", "she", "her", "they", "them", "their", "what", "which", "who", "whom",
                  "when", "where", "why", "how", "all", "each", "every", "both", "few", "more",
                  "most", "other", "some", "such", "only", "same", "own", "then"}

    words = re.findall(r'\b[a-zA-Z]{3,}\b', combined)
    word_freq = {}
    for word in words:
        if word.lower() not in stop_words:
            word_freq[word.lower()] = word_freq.get(word.lower(), 0) + 1

    sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
    keywords = [w[0] for w in sorted_words[:5]]

    return {
        "priority": priority,
        "intent": intent,
        "sentiment": sentiment,
        "is_spam": is_spam,
        "keywords": keywords
    }


def generate_auto_reply(sender: str, subject: str, body: str, analysis: dict) -> str:
    intent = analysis["intent"]
    sentiment = analysis["sentiment"]
    priority = analysis["priority"]

    greeting = f"Dear {sender.split('@')[0].replace('.', ' ').replace('_', ' ').title()},"
    closing = "\n\nBest regards,\nAI Email Assistant"

    if sentiment == "Negative":
        body_reply = (
            f"Thank you for reaching out regarding \"{subject}\". "
            "We sincerely apologize for any inconvenience you have experienced. "
            "Your concerns are important to us, and we are committed to resolving this matter promptly.\n\n"
            "Our team has been notified and will investigate this issue immediately. "
            "We will get back to you within 24 hours with a detailed response and resolution plan.\n\n"
            "If you have any additional information to share, please do not hesitate to reply to this email."
        )
    elif intent == "Complaint":
        body_reply = (
            f"We have received your complaint regarding \"{subject}\" and take this matter very seriously. "
            "We want to assure you that your feedback is valuable and will be thoroughly reviewed.\n\n"
            "A dedicated team member has been assigned to your case and will contact you within 24 hours "
            "with an update. We are committed to finding a satisfactory resolution."
        )
    elif intent == "Inquiry":
        body_reply = (
            f"Thank you for your inquiry regarding \"{subject}\". "
            "We have received your question and our team is currently preparing a detailed response.\n\n"
            "You can expect to receive a comprehensive answer within 24 hours. "
            "If your matter is urgent, please call our support line for immediate assistance."
        )
    elif intent == "Request":
        body_reply = (
            f"Thank you for your request regarding \"{subject}\". "
            "We have logged your request and it is being processed by our team.\n\n"
            "You will receive a confirmation email once your request has been reviewed. "
            "Please allow up to 48 hours for processing. For urgent requests, please contact us directly."
        )
    elif intent == "Thank You":
        body_reply = (
            f"We appreciate your kind words regarding \"{subject}\". "
            "It is always rewarding to know that our efforts are making a positive impact.\n\n"
            "Thank you for taking the time to write to us. We look forward to continuing to serve you."
        )
    elif intent == "Meeting":
        body_reply = (
            f"Thank you for your message regarding \"{subject}\". "
            "We have noted your interest in scheduling a meeting.\n\n"
            "Our team will review available time slots and send you a calendar invite shortly. "
            "Please let us know if you have any preferred dates or times."
        )
    else:
        body_reply = (
            f"Thank you for your email regarding \"{subject}\". "
            "We have received your message and appreciate you taking the time to write to us.\n\n"
            "Our team will review your email and respond within 24-48 hours. "
            "If you need immediate assistance, please do not hesitate to contact us."
        )

    if priority == "Urgent":
        body_reply += "\n\n[Note: This email has been flagged as URGENT and will be prioritized accordingly.]"

    return f"{greeting}\n\n{body_reply}{closing}"


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    user = get_current_user(request)
    if user:
        if user.get("is_admin"):
            return RedirectResponse(url="/admin/dashboard", status_code=302)
        return RedirectResponse(url="/dashboard", status_code=302)
    return templates.TemplateResponse("home.html", {"request": request, "user": None})


@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    user = get_current_user(request)
    if user:
        return RedirectResponse(url="/dashboard", status_code=302)
    return templates.TemplateResponse("register.html", {"request": request, "user": None, "error": None})


@app.post("/register", response_class=HTMLResponse)
async def register(request: Request, username: str = Form(...), email: str = Form(...),
                   full_name: str = Form(...), password: str = Form(...), confirm_password: str = Form(...)):
    if password != confirm_password:
        return templates.TemplateResponse("register.html", {
            "request": request, "user": None, "error": "Passwords do not match"
        })

    if len(password) < 6:
        return templates.TemplateResponse("register.html", {
            "request": request, "user": None, "error": "Password must be at least 6 characters"
        })

    user_id = db.create_user(username, email, full_name, password)
    if not user_id:
        return templates.TemplateResponse("register.html", {
            "request": request, "user": None, "error": "Username or email already exists"
        })

    token = create_token({"sub": str(user_id)})
    response = RedirectResponse(url="/dashboard", status_code=302)
    response.set_cookie("token", token, httponly=True)
    return response


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    user = get_current_user(request)
    if user:
        if user.get("is_admin"):
            return RedirectResponse(url="/admin/dashboard", status_code=302)
        return RedirectResponse(url="/dashboard", status_code=302)
    return templates.TemplateResponse("login.html", {"request": request, "user": None, "error": None})


@app.post("/login", response_class=HTMLResponse)
async def login(request: Request, username: str = Form(...), password: str = Form(...)):
    user = db.authenticate_user(username, password)
    if not user:
        return templates.TemplateResponse("login.html", {
            "request": request, "user": None, "error": "Invalid username or password"
        })

    if user.get("is_admin"):
        return RedirectResponse(url="/admin/login", status_code=302)

    token = create_token({"sub": str(user["id"])})
    response = RedirectResponse(url="/dashboard", status_code=302)
    response.set_cookie("token", token, httponly=True)
    return response


@app.get("/logout")
async def logout():
    response = RedirectResponse(url="/", status_code=302)
    response.delete_cookie("token")
    return response


@app.get("/dashboard", response_class=HTMLResponse)
async def user_dashboard(request: Request):
    user = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=302)

    emails = db.get_user_emails(user["id"])
    total = len(emails)
    priorities = {}
    sentiments = {}
    for e in emails:
        p = e.get("priority", "Unknown")
        s = e.get("sentiment", "Unknown")
        priorities[p] = priorities.get(p, 0) + 1
        sentiments[s] = sentiments.get(s, 0) + 1

    return templates.TemplateResponse("dashboard.html", {
        "request": request, "user": user, "total_emails": total,
        "priorities": priorities, "sentiments": sentiments
    })


@app.get("/profile", response_class=HTMLResponse)
async def profile_page(request: Request):
    user = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=302)
    return templates.TemplateResponse("profile.html", {"request": request, "user": user})


@app.get("/analyze", response_class=HTMLResponse)
async def analyze_page(request: Request):
    user = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=302)
    return templates.TemplateResponse("analyze.html", {"request": request, "user": user, "result": None})


@app.post("/analyze", response_class=HTMLResponse)
async def analyze_email(request: Request, sender: str = Form(...), subject: str = Form(...), body: str = Form(...)):
    user = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=302)

    analysis = analyze_email_content(sender, subject, body)

    reply_response = await auto_reply_api(sender, subject, body, analysis)
    auto_reply = reply_response.get("auto_reply", "")

    email_id = db.save_email(
        user["id"], sender, subject, body,
        analysis["priority"], analysis["intent"], analysis["sentiment"], analysis.get("is_spam", "Not Spam"),
        json.dumps(analysis["keywords"]), auto_reply
    )

    return templates.TemplateResponse("analyze.html", {
        "request": request, "user": user,
        "result": {**analysis, "auto_reply": auto_reply, "email_id": email_id,
                   "sender": sender, "subject": subject, "body": body}
    })


@app.get("/history", response_class=HTMLResponse)
async def email_history(request: Request):
    user = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=302)

    emails = db.get_user_emails(user["id"])
    return templates.TemplateResponse("history.html", {
        "request": request, "user": user, "emails": emails
    })


@app.get("/history/{email_id}", response_class=HTMLResponse)
async def email_detail(request: Request, email_id: int):
    user = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=302)

    email = db.get_email_by_id(email_id)
    if not email or email["user_id"] != user["id"]:
        return RedirectResponse(url="/history", status_code=302)

    if email["keywords"]:
        email["keywords"] = json.loads(email["keywords"])

    return templates.TemplateResponse("email_detail.html", {
        "request": request, "user": user, "email": email
    })


@app.post("/api/auto-reply")
async def auto_reply_api(sender: str, subject: str, body: str, analysis: dict = None):
    if analysis is None:
        analysis = analyze_email_content(sender, subject, body)

    reply = generate_auto_reply(sender, subject, body, analysis)
    return {"auto_reply": reply, "analysis": analysis}


@app.get("/admin/login", response_class=HTMLResponse)
async def admin_login_page(request: Request):
    user = get_current_user(request)
    if user and user.get("is_admin"):
        return RedirectResponse(url="/admin/dashboard", status_code=302)
    return templates.TemplateResponse("admin/login.html", {"request": request, "user": None, "error": None})


@app.post("/admin/login", response_class=HTMLResponse)
async def admin_login(request: Request, username: str = Form(...), password: str = Form(...)):
    user = db.authenticate_user(username, password)
    if not user or not user.get("is_admin"):
        return templates.TemplateResponse("admin/login.html", {
            "request": request, "user": None, "error": "Invalid admin credentials"
        })

    token = create_token({"sub": str(user["id"])})
    response = RedirectResponse(url="/admin/dashboard", status_code=302)
    response.set_cookie("token", token, httponly=True)
    return response


@app.get("/admin/dashboard", response_class=HTMLResponse)
async def admin_dashboard(request: Request):
    user = get_current_user(request)
    if not user or not user.get("is_admin"):
        return RedirectResponse(url="/admin/login", status_code=302)

    total_users = db.get_total_users()
    total_emails = db.get_total_emails()
    priorities = db.get_priority_stats()
    sentiments = db.get_sentiment_stats()
    users = db.get_all_users()
    emails = db.get_all_emails()

    return templates.TemplateResponse("admin/dashboard.html", {
        "request": request, "user": user,
        "total_users": total_users, "total_emails": total_emails,
        "priorities": priorities, "sentiments": sentiments,
        "users": users, "emails": emails
    })


@app.get("/admin/users", response_class=HTMLResponse)
async def admin_users(request: Request):
    user = get_current_user(request)
    if not user or not user.get("is_admin"):
        return RedirectResponse(url="/admin/login", status_code=302)

    users = db.get_all_users()
    return templates.TemplateResponse("admin/users.html", {
        "request": request, "user": user, "users": users
    })


@app.post("/admin/users/delete/{user_id}")
async def admin_delete_user(request: Request, user_id: int):
    user = get_current_user(request)
    if not user or not user.get("is_admin"):
        return RedirectResponse(url="/admin/login", status_code=302)

    db.delete_user(user_id)
    return RedirectResponse(url="/admin/users", status_code=302)


@app.get("/admin/emails", response_class=HTMLResponse)
async def admin_emails(request: Request):
    user = get_current_user(request)
    if not user or not user.get("is_admin"):
        return RedirectResponse(url="/admin/login", status_code=302)

    emails = db.get_all_emails()
    return templates.TemplateResponse("admin/emails.html", {
        "request": request, "user": user, "emails": emails
    })


@app.get("/admin/emails/{email_id}", response_class=HTMLResponse)
async def admin_email_detail(request: Request, email_id: int):
    user = get_current_user(request)
    if not user or not user.get("is_admin"):
        return RedirectResponse(url="/admin/login", status_code=302)

    email = db.get_email_by_id(email_id)
    if not email:
        return RedirectResponse(url="/admin/emails", status_code=302)

    if email["keywords"]:
        email["keywords"] = json.loads(email["keywords"])

    return templates.TemplateResponse("admin/email_detail.html", {
        "request": request, "user": user, "email": email
    })


@app.post("/admin/emails/delete/{email_id}")
async def admin_delete_email(request: Request, email_id: int):
    user = get_current_user(request)
    if not user or not user.get("is_admin"):
        return RedirectResponse(url="/admin/login", status_code=302)

    db.delete_email(email_id)
    return RedirectResponse(url="/admin/emails", status_code=302)


@app.get("/admin/database", response_class=HTMLResponse)
async def admin_database(request: Request):
    user = get_current_user(request)
    if not user or not user.get("is_admin"):
        return RedirectResponse(url="/admin/login", status_code=302)

    total_users = db.get_total_users()
    total_emails = db.get_total_emails()
    total_admins = len([u for u in db.get_all_users() if u.get("is_admin")])
    priorities = db.get_priority_stats()
    sentiments = db.get_sentiment_stats()

    return templates.TemplateResponse("admin/database.html", {
        "request": request, "user": user,
        "total_users": total_users, "total_emails": total_emails,
        "total_admins": total_admins,
        "priorities": priorities, "sentiments": sentiments
    })


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
