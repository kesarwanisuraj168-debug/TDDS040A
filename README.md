# AI Email Assistant

A smart email analysis tool built with **FastAPI**, **SQLite**, **HTML/CSS/JavaScript**.

Repository: TDDS040A

## Features

### User Panel
- Register and Login
- Dashboard with statistics
- **Analyze Email** - Detect priority, intent, sentiment, and keywords
- **Auto-Generated Reply** - Professional email reply using `/api/auto-reply`
- **Email History** - View all analyzed emails with full details
- Profile page

### Admin Panel
- Admin Login (default: `admin` / `admin123`)
- Dashboard with user and email statistics
- Manage Users - View and delete users
- Manage Emails - View and delete all analyzed emails
- Database Statistics - Full database overview

## AI Analysis

The analyzer detects:
- **Priority**: Urgent, High, Medium, Low
- **Intent**: Inquiry, Request, Complaint, Thank You, Meeting, Information
- **Sentiment**: Positive, Negative, Neutral
- **Keywords**: Top 5 relevant keywords extracted from the email

## Quick Start

### Windows (Recommended)
Double-click `run.bat` to set up and start the server.

### Manual Setup
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn main:app --reload
```

Then open **http://127.0.0.1:8000**

## Default Admin Account
- Username: `admin`
- Password: `admin123`

## Tech Stack
- Backend: Python FastAPI
- Database: SQLite
- Frontend: HTML, CSS, JavaScript
- Authentication: JWT (python-jose)
- Password Hashing: bcrypt

## API Endpoint
```
POST /api/auto-reply
Body: sender, subject, body, analysis
Response: { auto_reply, analysis }
```
