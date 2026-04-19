#!/bin/bash

echo "================================================"
echo "Setting Up Charity Medical System in WSL"
echo "================================================"
echo ""

# Navigate to project directory
cd ~/charity-medical-system || exit 1

echo "Step 1: Installing Python dependencies (pip, venv)..."
sudo apt update
sudo apt install -y python3-pip python3-venv

echo ""
echo "Step 2: Removing old venv if exists..."
rm -rf venv

echo ""
echo "Step 3: Creating Python virtual environment..."
python3 -m venv venv

echo ""
echo "Step 4: Activating virtual environment..."
source venv/bin/activate

echo ""
echo "Step 5: Installing Python packages..."
pip install --upgrade pip
pip install -r requirements.txt

echo ""
echo "================================================"
echo "Setup Complete!"
echo "================================================"
echo ""
echo "To start the application:"
echo "  1. cd ~/charity-medical-system"
echo "  2. source venv/bin/activate"
echo "  3. python app.py"
echo ""
echo "Or simply run: ./run_wsl.sh"
echo ""
echo "Access at: http://localhost:5000"
echo "Login: admin / admin123"
echo "================================================"
