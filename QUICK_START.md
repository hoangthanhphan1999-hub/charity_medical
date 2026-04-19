# Quick Start Guide - Charity Medical Screening System

Get up and running in minutes!

## 🚀 **Local Development Setup**

### Prerequisites
- Python 3.11+ installed
- **Docker Desktop** installed (recommended) OR PostgreSQL 15+ installed
- Git installed

### Choose Your Database Setup

**Option A: Docker (Recommended for Windows/WSL)**
- Easiest setup with Docker Desktop
- No manual PostgreSQL installation needed
- Consistent across all platforms
- Jump to [Docker Setup](#docker-setup-recommended) below

**Option B: Native PostgreSQL**
- Manual PostgreSQL installation required
- Follow traditional setup at [Traditional Setup](#traditional-postgresql-setup)

---

## 🐳 **Docker Setup (Recommended)**

### Prerequisites
1. **Install Docker Desktop for Windows**
   - Download from: https://www.docker.com/products/docker-desktop
   - Install and restart your computer
   - Docker Desktop will automatically integrate with WSL2

2. **Verify Installation**
   ```bash
   docker --version
   docker-compose --version
   ```

### Quick Start with Docker

```bash
# 1. Navigate to project directory
cd charity-medical-system

# 2. Start PostgreSQL container
docker-compose up -d

# 3. Wait for database to be ready (about 10-15 seconds)
# The database will automatically:
# - Create the 'charity_medical' database
# - Run schema.sql to create tables
# - Run seed.sql to add sample data

# 4. Verify PostgreSQL is running
docker ps

# You should see 'charity_medical_db' container running

# 5. Create virtual environment
python -m venv venv

# 6. Activate virtual environment
# On Windows CMD:
venv\Scripts\activate
# On Windows PowerShell:
venv\Scripts\Activate.ps1
# On WSL/Ubuntu:
source venv/bin/activate

# 7. Install dependencies
pip install -r requirements.txt

# 8. Set up environment variables
cp .env.example .env

# 9. Edit .env file (important!)
# Update these values:
# DATABASE_HOST=localhost
# DATABASE_PORT=5432
# DATABASE_NAME=charity_medical
# DATABASE_USER=postgres
# DATABASE_PASSWORD=postgres

# 10. Run the application
python app.py
```

**Access the application at:** http://localhost:5000

### Docker Management Commands

```bash
# Start PostgreSQL
docker-compose up -d

# Stop PostgreSQL
docker-compose down

# View logs
docker-compose logs -f

# Connect to PostgreSQL CLI
docker exec -it charity_medical_db psql -U postgres -d charity_medical

# Reset database (WARNING: deletes all data)
docker-compose down -v
docker-compose up -d

# Backup database
docker exec charity_medical_db pg_dump -U postgres charity_medical > backup.sql

# Restore database
docker exec -i charity_medical_db psql -U postgres charity_medical < backup.sql
```

---

## 🔧 **Traditional PostgreSQL Setup**

If you prefer installing PostgreSQL natively instead of Docker:

### 5-Minute Setup

```bash
# 1. Navigate to project directory
cd charity-medical-system

# 2. Create virtual environment
python3.11 -m venv venv

# 3. Activate virtual environment
# On macOS/Linux:
source venv/bin/activate
# On Windows:
venv\Scripts\activate

# 4. Install dependencies
pip install -r requirements.txt

# 5. Set up environment variables
cp .env.example .env

# 6. Edit .env with your database credentials
# Use notepad, nano, or your favorite editor:
nano .env

# Required settings:
# DATABASE_HOST=localhost (or your PostgreSQL host)
# DATABASE_PORT=5432
# DATABASE_NAME=charity_medical
# DATABASE_USER=postgres (or your username)
# DATABASE_PASSWORD=your_password

# 7. Create database
# Connect to PostgreSQL and create database:
psql -U postgres
CREATE DATABASE charity_medical;
\q

# 8. Initialize database schema
flask init-db

# 9. Load sample data (optional but recommended for testing)
flask seed-db

# 10. Run the application
python app.py
```

**Access the application at:** http://localhost:5000

---

## 🖥️ **Interface URLs**

- **Dashboard**: http://localhost:5000/dashboard
- **Receptionist**: http://localhost:5000/receptionist
- **Doctor**: http://localhost:5000/doctor
- **Ultrasound**: http://localhost:5000/ultrasound
- **Pharmacy**: http://localhost:5000/pharmacy

## 🧪 **Test the System**

### Quick Test Workflow

1. **Register a Young Patient** (age < 40)
   - Go to: http://localhost:5000/receptionist
   - Fill in form:
     - National ID: 1111111111
     - Name: Test Patient One
     - DOB: 1995-01-01 (age 29)
     - Gender: Male
   - Click "Register Patient"
   - ✅ Should be assigned to **Doctor Queue**

2. **Create Prescription**
   - Go to: http://localhost:5000/doctor
   - Select any doctor from dropdown
   - Click on "Test Patient One" in queue
   - Fill in:
     - Chief Complaint: "Headache and fever"
     - Diagnosis: "Common cold"
     - Select medicines (e.g., Paracetamol 500mg)
     - Add dosage/frequency
   - Click "Submit Prescription"
   - ✅ Should send to **Pharmacy Queue**

3. **Dispense Medicine**
   - Go to: http://localhost:5000/pharmacy
   - Click "Pending" tab
   - Find prescription for "Test Patient One"
   - Click "View Details"
   - Click "Print & Dispense"
   - Enter pharmacist name
   - Click "Dispense"
   - ✅ Patient status: **Completed**

4. **Check Dashboard**
   - Go to: http://localhost:5000/dashboard
   - ✅ See statistics updated:
     - 1 patient registered today
     - 1 prescription created
     - 1 prescription dispensed

### Test Senior Patient Workflow

1. **Register a Senior Patient** (age ≥ 40)
   - Go to: http://localhost:5000/receptionist
   - Fill in form:
     - National ID: 2222222222
     - Name: Test Patient Two
     - DOB: 1970-01-01 (age 54)
     - Gender: Female
   - Click "Register Patient"
   - ✅ Should be assigned to **Ultrasound Queue**

2. **Complete Ultrasound**
   - Go to: http://localhost:5000/ultrasound
   - Select any ultrasound room
   - Click on "Test Patient Two"
   - Enter findings: "Normal liver, kidneys, and gallbladder"
   - Click "Complete & Send to Doctor"
   - ✅ Should move to **Doctor Queue**

3. **Review Ultrasound Results & Create Prescription**
   - Go to: http://localhost:5000/doctor
   - Select a doctor
   - Click on "Test Patient Two"
   - ✅ See ultrasound results in **yellow box**
   - Create prescription as before
   - ✅ Should send to **Pharmacy Queue**

4. **Dispense Medicine**
   - Go to: http://localhost:5000/pharmacy
   - Dispense as before
   - ✅ Patient status: **Completed**

## 🗄️ **Sample Data Overview**

After running `flask seed-db`, you'll have:

- **5 Doctors**:
  - Dr. Sarah Johnson (General Medicine)
  - Dr. Michael Chen (Internal Medicine)
  - Dr. Emily Rodriguez (Family Medicine)
  - Dr. David Kim (General Practice)
  - Dr. Lisa Patel (Internal Medicine)

- **5 Ultrasound Rooms**: US-1 through US-5

- **50 Medicines** including:
  - Pain relief (Paracetamol, Ibuprofen, etc.)
  - Antibiotics (Amoxicillin, Azithromycin, etc.)
  - Vitamins (Vitamin C, B Complex, D3, etc.)
  - And many more...

- **10 Sample Patients** (4 young, 6 senior)

- **Active Event Configuration**:
  - Name: "Charity Medical Screening 2026"
  - Age threshold: 40 years

## ⚙️ **Configuration**

### Change Age Threshold

Go to Dashboard → Configuration panel → Update "Age Threshold" → Click "Update Configuration"

### Add More Medicines

Use the pharmacy interface or directly insert into database:

```sql
INSERT INTO medicines (medicine_name, description, stock_quantity, unit, expiry_date)
VALUES ('Medicine Name', 'Description', 1000, 'tablets', '2027-12-31');
```

### Add More Doctors

```sql
INSERT INTO doctors (doctor_name, specialty, phone_number, is_active)
VALUES ('Dr. John Doe', 'Cardiology', '555-0100', TRUE);
```

## 🔧 **Common Commands**

### Application Management

```bash
# Start application (development mode)
python app.py

# Start application (production mode with Gunicorn)
gunicorn --bind 0.0.0.0:5000 --workers 3 app:app

# Initialize database
flask init-db

# Seed sample data
flask seed-db

# Check Python version
python --version  # Should be 3.11+

# List installed packages
pip list
```

### Database Management

```bash
# Connect to database
psql -U postgres -d charity_medical

# Run schema manually
psql -U postgres -d charity_medical -f database/schema.sql

# Run seed data manually
psql -U postgres -d charity_medical -f database/seed.sql

# Backup database (manual)
pg_dump -U postgres charity_medical > backup.sql

# Restore database
psql -U postgres charity_medical < backup.sql
```

## 🐛 **Troubleshooting**

### "Database connection failed"

✅ Check PostgreSQL is running:
```bash
# On macOS:
brew services list | grep postgresql

# On Linux:
sudo systemctl status postgresql

# On Windows:
Check Services app for PostgreSQL service
```

✅ Verify credentials in `.env` file

✅ Test connection:
```bash
psql -h localhost -U postgres -d charity_medical
```

### "ModuleNotFoundError"

✅ Make sure virtual environment is activated:
```bash
source venv/bin/activate  # macOS/Linux
venv\Scripts\activate     # Windows
```

✅ Reinstall dependencies:
```bash
pip install -r requirements.txt
```

### "Port 5000 already in use"

✅ Change port in `.env`:
```
PORT=5001
```

Or kill the process using port 5000:
```bash
# macOS/Linux:
lsof -ti:5000 | xargs kill -9

# Windows:
netstat -ano | findstr :5000
taskkill /PID <PID> /F
```

### "Table does not exist"

✅ Reinitialize database:
```bash
flask init-db
flask seed-db
```

## 📱 **Mobile Testing**

The application is mobile-responsive. To test on your phone:

1. Find your computer's local IP:
   ```bash
   # macOS/Linux:
   ifconfig | grep inet

   # Windows:
   ipconfig
   ```

2. Run application on all interfaces:
   ```bash
   python app.py  # Already set to 0.0.0.0:5000
   ```

3. On your phone (same WiFi network):
   - Open browser
   - Go to: `http://YOUR_IP:5000`
   - Example: `http://192.168.1.100:5000`

## 🎯 **Next Steps**

Once you've tested locally:

1. **Read Full Documentation**: See [README.md](README.md) for comprehensive guide
2. **Deploy to Production**: Follow [scripts/setup.sh](scripts/setup.sh) for AWS EC2 deployment
3. **Customize**: Modify templates, add your logo, adjust styling
4. **Add Real Data**: Replace sample data with actual event data
5. **Configure Backups**: Set up automated backups with cron

## 💡 **Tips**

- **Auto-Refresh**: All interfaces auto-refresh every 10-30 seconds
- **Search**: Use patient search in receptionist interface for quick lookup
- **Low Stock**: Pharmacy interface shows low stock alerts automatically
- **Reports**: Download CSV reports from dashboard
- **Queue Numbers**: Queue numbers reset daily
- **Medicine Stock**: Stock automatically decreases when prescriptions are dispensed

## 📞 **Need Help?**

- Check [PROJECT_SUMMARY.md](PROJECT_SUMMARY.md) for complete system overview
- Review [README.md](README.md) for detailed documentation
- Check application logs for errors
- Verify database connections and data integrity

---

**You're all set! Start testing the system! 🎉**
