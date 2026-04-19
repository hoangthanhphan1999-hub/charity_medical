@echo off
echo ================================================
echo Charity Medical System - Authentication Setup
echo ================================================
echo.

echo Step 1: Activating virtual environment...
call venv\Scripts\activate
echo.

echo Step 2: Installing dependencies...
pip install -r requirements.txt
echo.

echo Step 3: Database already configured!
echo - Users table created
echo - Activity log created
echo - QR code inventory created
echo - Default admin user created (admin/admin123)
echo.

echo ================================================
echo Setup Complete!
echo ================================================
echo.
echo To start the application:
echo   1. Make sure Docker is running: docker-compose up -d
echo   2. Run: python app.py
echo   3. Open browser: http://localhost:5000
echo   4. Login with: admin / admin123
echo.
echo Admin Features:
echo   - User Management: /admin/users
echo   - Medicine Management: /admin/medicines
echo   - QR Code Generator: /admin/qr-codes
echo.
echo Read AUTHENTICATION_GUIDE.md for complete documentation
echo ================================================
pause
