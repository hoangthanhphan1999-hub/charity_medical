@echo off
echo ================================================
echo  Charity Medical System - Starting Application
echo ================================================
echo.

echo Activating virtual environment...
call venv\Scripts\activate

echo.
echo Starting Flask application...
echo.
echo Access the application at: http://localhost:5000
echo.
echo Default login:
echo   Username: admin
echo   Password: admin123
echo.
echo Press Ctrl+C to stop the server
echo ================================================
echo.

python app.py
