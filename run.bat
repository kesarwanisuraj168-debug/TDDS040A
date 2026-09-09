@echo off
echo ============================================
echo   AI Email Assistant - Setup and Run
echo ============================================
echo.

if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
    echo Virtual environment created!
    echo.
)

echo Activating virtual environment...
call venv\Scripts\activate

echo Installing dependencies...
pip install -r requirements.txt
echo.

echo Starting AI Email Assistant...
echo Open http://127.0.0.1:8000 in your browser
echo.
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
