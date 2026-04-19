# Charity Medical Screening System

A comprehensive web application for managing charity medical screening events, built with Python Flask and PostgreSQL.

## 🎯 Overview

This system facilitates medical screening events for underserved communities, handling 100-500 patients per day across multi-day events. It manages patient registration, ultrasound examinations, doctor consultations, prescriptions, and pharmacy dispensing through specialized interfaces for each role.

### Key Features

- **Age-Based Patient Routing**: Automatically routes patients based on configurable age threshold (default 40 years)
  - Patients < 40: Direct to doctor queue
  - Patients ≥ 40: Ultrasound first, then doctor queue
- **Real-Time Queue Management**: Live updates across all interfaces
- **Medicine Inventory Tracking**: Automatic stock deduction and low-stock alerts
- **Multi-Interface System**: Dedicated interfaces for receptionist, doctor, ultrasound technician, pharmacist, and dashboard
- **Mobile-Responsive Design**: Optimized for tablets and mobile devices
- **Comprehensive Reporting**: Event reports with statistics and export capabilities

## 📋 Table of Contents

- [System Requirements](#system-requirements)
- [Installation](#installation)
- [Configuration](#configuration)
- [Database Setup](#database-setup)
- [Running the Application](#running-the-application)
- [User Interfaces](#user-interfaces)
- [API Documentation](#api-documentation)
- [Deployment](#deployment)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)

## 💻 System Requirements

### Server Requirements (AWS EC2)
- **Instance Type**: t3.medium or higher
- **OS**: Ubuntu 22.04 LTS
- **Memory**: 4GB RAM minimum
- **Storage**: 20GB SSD
- **Database**: AWS RDS PostgreSQL 15+

### Software Requirements
- Python 3.11+
- PostgreSQL 15+
- Nginx
- Gunicorn

## 🚀 Installation

### Option 1: Automated Setup (Recommended)

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd charity-medical-system
   ```

2. **Make setup script executable**:
   ```bash
   chmod +x scripts/setup.sh
   ```

3. **Run setup script**:
   ```bash
   sudo ./scripts/setup.sh
   ```

4. **Configure database credentials**:
   ```bash
   sudo nano /var/www/charity-medical/.env
   ```

5. **Initialize database**:
   ```bash
   cd /var/www/charity-medical
   source venv/bin/activate
   flask init-db
   flask seed-db  # Optional: Add sample data
   ```

6. **Start services**:
   ```bash
   sudo systemctl start charity-medical
   sudo systemctl enable charity-medical
   sudo systemctl start nginx
   sudo systemctl enable nginx
   ```

### Option 2: Manual Setup

#### 1. Install System Dependencies

```bash
sudo apt-get update
sudo apt-get install -y python3.11 python3.11-venv python3-pip
sudo apt-get install -y postgresql-client libpq-dev nginx
```

#### 2. Create Application Directory

```bash
sudo mkdir -p /var/www/charity-medical
sudo chown -R $USER:$USER /var/www/charity-medical
```

#### 3. Set Up Python Environment

```bash
cd /var/www/charity-medical
python3.11 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

#### 4. Configure Environment Variables

```bash
cp .env.example .env
nano .env
```

Edit the following variables:
```env
DATABASE_HOST=your-rds-endpoint.rds.amazonaws.com
DATABASE_PORT=5432
DATABASE_NAME=charity_medical
DATABASE_USER=postgres
DATABASE_PASSWORD=your-password
SECRET_KEY=your-secret-key-change-in-production
```

## ⚙️ Configuration

### Database Configuration

The system requires a PostgreSQL database. For AWS RDS:

1. Create an RDS PostgreSQL instance
2. Note the endpoint, port, and credentials
3. Update `.env` file with connection details

### Event Configuration

Configure event-specific settings in the database or via the Dashboard interface:

- **Event Name**: Name of the medical screening event
- **Age Threshold**: Age cutoff for ultrasound requirement (default: 40)
- **Number of Doctors**: Active doctors at the event
- **Number of Ultrasound Rooms**: Available ultrasound examination rooms

### Application Settings

Edit `config.py` for advanced configuration:
- Session timeout
- File upload limits
- Security settings

## 🗄️ Database Setup

### Initialize Database Schema

```bash
cd /var/www/charity-medical
source venv/bin/activate
flask init-db
```

This creates all 11 database tables:
- event_configuration
- patients
- doctors
- ultrasound_rooms
- patient_queue
- ultrasound_results
- prescriptions
- medicines
- prescription_items
- pharmacy_print_queue
- medicine_stock_log

### Seed Sample Data

```bash
flask seed-db
```

This populates the database with:
- 5 doctors
- 5 ultrasound rooms
- 50 common medicines
- 10 sample patients
- 1 active event configuration

### Manual Database Setup

Alternatively, run SQL scripts directly:

```bash
psql -h $DATABASE_HOST -U $DATABASE_USER -d $DATABASE_NAME -f database/schema.sql
psql -h $DATABASE_HOST -U $DATABASE_USER -d $DATABASE_NAME -f database/seed.sql
```

## 🏃 Running the Application

### Development Mode

```bash
cd /var/www/charity-medical
source venv/bin/activate
python app.py
```

Access at: `http://localhost:5000`

### Production Mode (with Gunicorn)

```bash
gunicorn --bind 0.0.0.0:5000 --workers 3 app:app
```

### As a System Service

```bash
sudo systemctl start charity-medical
sudo systemctl status charity-medical
sudo systemctl enable charity-medical  # Auto-start on boot
```

View logs:
```bash
sudo journalctl -u charity-medical -f
```

## 🖥️ User Interfaces

### 1. Receptionist Interface (`/receptionist`)

**Purpose**: Patient registration and check-in

**Features**:
- QR code scanning for returning patients
- Manual patient registration form
- Auto-calculation of age from date of birth
- Patient search functionality
- View today's registered patients
- Automatic queue assignment based on age

**Workflow**:
1. Scan QR code or enter patient information
2. System calculates age
3. Patient automatically assigned to appropriate queue:
   - Age < 40: Doctor queue
   - Age ≥ 40: Ultrasound queue
4. Patient receives queue number

### 2. Doctor Interface (`/doctor`)

**Purpose**: Patient consultation and prescription creation

**Features**:
- Doctor selection
- View assigned patient queue
- Patient details and medical history
- Ultrasound results display (for patients ≥ 40)
- Create prescriptions with multiple medicines
- Medicine search and selection
- Dosage, frequency, and duration specification

**Workflow**:
1. Select doctor from dropdown
2. View waiting patients in queue
3. Select patient to begin consultation
4. Review ultrasound results (if available)
5. Enter chief complaint and diagnosis
6. Add medicines to prescription
7. Submit prescription (automatically sent to pharmacy)

### 3. Ultrasound Interface (`/ultrasound`)

**Purpose**: Ultrasound examination and results entry

**Features**:
- Ultrasound room selection
- View room-specific patient queue
- Enter examination findings
- Add technician notes
- Optional image upload
- Send patient to doctor queue

**Workflow**:
1. Select ultrasound room
2. View waiting patients
3. Select patient
4. Perform ultrasound examination
5. Enter findings and notes
6. Complete exam (patient auto-assigned to doctor)

### 4. Pharmacy Interface (`/pharmacy`)

**Purpose**: Prescription fulfillment and medicine dispensing

**Features**:
- View prescription print queue
- Filter by status (Pending/Printed/All)
- View full prescription details
- Low stock medicine alerts
- Mark prescriptions as dispensed
- Track dispensing pharmacist

**Workflow**:
1. View pending prescriptions
2. Select prescription to view details
3. Print prescription label
4. Dispense medicines
5. Mark as dispensed
6. Patient marked as completed

### 5. Dashboard (`/dashboard`)

**Purpose**: Real-time monitoring and reporting

**Features**:
- Real-time statistics:
  - Patients registered today
  - Queue counts (doctor/ultrasound)
  - Prescriptions created/dispensed
  - Ultrasounds completed
- Patient status visualization
- Prescriptions by doctor chart
- Event report generation (JSON/CSV)
- Configuration management

**Use Cases**:
- Monitor event progress
- Identify bottlenecks
- Generate end-of-day reports
- Adjust system configuration

## 📚 API Documentation

See [API_DOCUMENTATION.md](API_DOCUMENTATION.md) for detailed API reference.

### Quick Reference

#### Patient Management
- `POST /api/register-patient` - Register new patient
- `GET /api/patient/<id>` - Get patient details
- `GET /api/search-patient?q=<query>` - Search patients
- `GET /api/patient/<id>/history` - Get medical history

#### Queue Management
- `GET /api/doctor-queue?doctor_id=<id>` - Get doctor queue
- `GET /api/ultrasound-queue?room_id=<id>` - Get ultrasound queue
- `PUT /api/queue/<id>/status` - Update queue status

#### Prescriptions
- `POST /api/prescription/create` - Create prescription
- `GET /api/prescription/<id>` - Get prescription details
- `GET /api/medicines` - Get available medicines

#### Pharmacy
- `GET /api/pharmacy-queue?status=<status>` - Get pharmacy queue
- `POST /api/pharmacy/dispense/<id>` - Dispense prescription
- `PUT /api/medicine/<id>/stock` - Update medicine stock

#### Dashboard
- `GET /api/dashboard/stats` - Get real-time statistics
- `GET /api/dashboard/report` - Generate event report

## 🚢 Deployment

### AWS EC2 Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for comprehensive deployment guide.

**Quick Steps**:

1. **Launch EC2 Instance**:
   - AMI: Ubuntu 22.04 LTS
   - Instance Type: t3.medium
   - Security Group: Allow ports 22, 80, 443

2. **Set Up RDS Database**:
   - Engine: PostgreSQL 15
   - Instance: db.t3.micro (minimum)
   - Note endpoint and credentials

3. **Deploy Application**:
   ```bash
   scp -r . ubuntu@<ec2-ip>:~/charity-medical-system
   ssh ubuntu@<ec2-ip>
   cd charity-medical-system
   sudo ./scripts/setup.sh
   ```

4. **Configure SSL** (Optional but recommended):
   ```bash
   sudo apt-get install certbot python3-certbot-nginx
   sudo certbot --nginx -d your-domain.com
   ```

### Updates and Maintenance

**Deploy Updates**:
```bash
sudo ./scripts/deploy.sh
```

**Backup Database**:
```bash
sudo ./scripts/backup.sh
```

**View Logs**:
```bash
# Application logs
sudo journalctl -u charity-medical -f

# Nginx logs
sudo tail -f /var/log/nginx/charity-medical_error.log
```

## 🔧 Troubleshooting

### Common Issues

#### Database Connection Failed

**Symptoms**: Application won't start, database errors

**Solutions**:
1. Check `.env` file credentials
2. Verify RDS security group allows EC2 instance
3. Test connection:
   ```bash
   psql -h $DATABASE_HOST -U $DATABASE_USER -d $DATABASE_NAME
   ```

#### Application Won't Start

**Symptoms**: Service fails to start

**Solutions**:
1. Check logs: `sudo journalctl -u charity-medical -n 50`
2. Verify Python dependencies: `pip install -r requirements.txt`
3. Check file permissions: `sudo chown -R charity-medical:charity-medical /var/www/charity-medical`

#### Nginx 502 Bad Gateway

**Symptoms**: Can't access application via browser

**Solutions**:
1. Verify application is running: `sudo systemctl status charity-medical`
2. Check Gunicorn binding: Should be `127.0.0.1:5000`
3. Review Nginx config: `sudo nginx -t`

#### Medicine Stock Errors

**Symptoms**: Can't create prescription, insufficient stock

**Solutions**:
1. Check medicine quantities in pharmacy interface
2. Update stock via API or database
3. Review stock log: `SELECT * FROM medicine_stock_log ORDER BY created_at DESC LIMIT 20;`

### Getting Help

- Check application logs
- Review database for data inconsistencies
- Verify API endpoints with curl or Postman
- Consult [USER_GUIDE.md](USER_GUIDE.md) for workflow details

## 📊 Database Backup and Restore

### Automated Backups

Set up daily backups with cron:

```bash
sudo crontab -e
```

Add line:
```
0 2 * * * /var/www/charity-medical/scripts/backup.sh >> /var/log/charity-medical/backup.log 2>&1
```

### Manual Backup

```bash
sudo /var/www/charity-medical/scripts/backup.sh
```

Backups stored in: `/var/backups/charity-medical/`

### Restore from Backup

```bash
gunzip -c /var/backups/charity-medical/backup_YYYYMMDD_HHMMSS.sql.gz | \
  pg_restore -h $DATABASE_HOST -U $DATABASE_USER -d $DATABASE_NAME
```

## 🔒 Security Considerations

1. **Change Default Credentials**: Update SECRET_KEY in production
2. **Enable HTTPS**: Use Let's Encrypt SSL certificate
3. **Database Security**: Use strong passwords, restrict access
4. **Regular Updates**: Keep system packages and dependencies updated
5. **Firewall**: Limit open ports to necessary services only
6. **Backup Strategy**: Regular automated backups with offsite storage

## 📝 License

[Add your license information here]

## 👥 Contributors

[Add contributor information here]

## 📞 Support

For issues, questions, or contributions, please contact [your contact information].

---

**Built with ❤️ for charity medical screening events**
