@echo off
REM TrustCart AI Service - Windows Startup Script

echo Starting TrustCart AI Service...

REM Check if virtual environment exists
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat

REM Install dependencies
echo Installing dependencies...
pip install -r requirements.txt

REM Check if .env exists
if not exist ".env" (
    echo .env file not found!
    echo Creating .env from template...
    copy env.example .env
    echo Please edit .env with your credentials before continuing
    exit /b 1
)

REM Start the service
echo Starting FastAPI server...
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

pause

