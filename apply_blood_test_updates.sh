#!/bin/bash

echo "================================================"
echo "Applying Blood Test System Updates"
echo "================================================"
echo ""

cd ~/charity-medical-system || exit 1

echo "Step 1: Copying new files from Windows..."
cp /mnt/c/Users/hoang/charity-medical-system/models/blood_test.py ~/charity-medical-system/models/
cp /mnt/c/Users/hoang/charity-medical-system/models/user.py ~/charity-medical-system/models/
cp /mnt/c/Users/hoang/charity-medical-system/routes/blood_test.py ~/charity-medical-system/routes/
cp /mnt/c/Users/hoang/charity-medical-system/templates/blood_test.html ~/charity-medical-system/templates/
cp /mnt/c/Users/hoang/charity-medical-system/templates/base.html ~/charity-medical-system/templates/
cp /mnt/c/Users/hoang/charity-medical-system/app.py ~/charity-medical-system/
cp /mnt/c/Users/hoang/charity-medical-system/routes/auth.py ~/charity-medical-system/routes/
echo "✓ Files copied"

echo ""
echo "Step 2: Creating blood test technician user..."
source venv/bin/activate
python3 << 'EOF'
from models.user import User

if not User.get_by_username('blood_test_tech'):
    user_id = User.create('blood_test_tech', 'bloodtest123', 'Blood Test Technician', 'blood_test_tech')
    print(f'✓ Created blood test technician user (ID: {user_id})')
else:
    print('✓ Blood test technician user already exists')
EOF

echo ""
echo "================================================"
echo "Updates Applied Successfully!"
echo "================================================"
echo ""
echo "New Login Credentials:"
echo "  Username: blood_test_tech"
echo "  Password: bloodtest123"
echo ""
echo "Next: Restart the Flask app with ./run_wsl.sh"
echo "================================================"
