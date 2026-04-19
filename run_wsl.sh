#!/bin/bash

echo "================================================"
echo " Charity Medical System - Starting Application"
echo "================================================"
echo ""

cd ~/charity-medical-system || exit 1

echo "Activating virtual environment..."
source venv/Scripts/activate 2>/dev/null || echo "Note: Using system Python"

echo ""
echo "Starting Flask application..."
echo ""
echo "Access the application at: http://localhost:5000"
echo ""
echo "Default login:"
echo "   Username: admin"
echo "   Password: admin123"
echo ""
echo "Press Ctrl+C to stop the server"
echo "================================================"
echo ""

/c/Users/hoang/AppData/Local/Programs/Python/Python312/python app.py
