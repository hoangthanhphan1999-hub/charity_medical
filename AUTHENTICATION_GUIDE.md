# Authentication & Admin System - Complete Guide

## 🎯 Overview

Your Charity Medical System now has **full authentication**, **role-based access control**, **admin interface**, and **QR code generation** capabilities!

## 📋 Table of Contents

1. [Quick Start](#quick-start)
2. [System Architecture](#system-architecture)
3. [User Roles](#user-roles)
4. [Features Overview](#features-overview)
5. [How to Use](#how-to-use)
6. [Making Modifications](#making-modifications)
7. [Troubleshooting](#troubleshooting)

---

## 🚀 Quick Start

### 1. Start the Application

```bash
# Make sure Docker is running with PostgreSQL
docker-compose up -d

# Start Flask application
python app.py
```

### 2. First Login

1. Open your browser: `http://localhost:5000`
2. You'll be redirected to the login page
3. **Default Admin Credentials:**
   - Username: `admin`
   - Password: `admin123`
4. After login, you'll be directed to the Admin Dashboard

### 3. What You Can Do Now

- ✅ **Login/Logout** - Secure authentication system
- ✅ **Create Users** - Add doctors, pharmacists, receptionists, etc.
- ✅ **Manage Medicines** - Add medicines, adjust stock, track changes
- ✅ **Generate QR Codes** - Bulk generate QR codes for patient distribution
- ✅ **View Activity Logs** - See who did what and when
- ✅ **Role-Based Access** - Each role only sees what they need

---

## 🏗️ System Architecture

### Authentication Flow

```
User visits http://localhost:5000
        ↓
    Not logged in?
        ↓
Redirect to /login
        ↓
Enter username/password
        ↓
POST /api/login
        ↓
Verify credentials (models/user.py)
        ↓
Create session (Flask session)
        ↓
Redirect based on role:
    - admin → /admin/dashboard
    - receptionist → /receptionist
    - doctor → /doctor
    - pharmacist → /pharmacy
    - ultrasound_tech → /ultrasound
    - manager → /dashboard
```

### Directory Structure

```
charity-medical-system/
├── database/
│   ├── schema.sql          # Original tables
│   ├── auth_schema.sql     # NEW: Authentication tables
│   └── seed.sql            # Sample data
├── models/
│   ├── user.py            # NEW: User authentication
│   ├── activity_log.py    # NEW: Audit logging
│   ├── qr_code.py         # NEW: QR generation
│   └── ... (existing)
├── routes/
│   ├── auth.py            # NEW: Login/logout
│   ├── admin.py           # NEW: Admin endpoints
│   └── ... (existing)
├── templates/
│   ├── base.html          # NEW: Base template with navigation
│   ├── login.html         # NEW: Login page
│   ├── admin/             # NEW: Admin templates
│   │   ├── dashboard.html
│   │   ├── users.html
│   │   ├── medicines.html
│   │   └── qr_generator.html
│   └── ... (existing)
├── utils/
│   └── auth.py            # NEW: Decorators
└── app.py                 # MODIFIED: Added auth
```

### Database Tables (New)

1. **users** - User accounts
   - user_id, username, password_hash, full_name, email
   - role (admin/doctor/pharmacist/receptionist/ultrasound_tech/manager)
   - is_active, must_change_password, last_login

2. **activity_log** - Audit trail
   - log_id, user_id, action, entity_type, entity_id
   - details, ip_address, created_at

3. **qr_code_inventory** - Pre-generated QR codes
   - qr_id, qr_code_data, status (Available/Assigned/Used)
   - assigned_to_patient_id, generated_by, generated_at

4. **Modified Tables:**
   - doctors → added `user_id` (link doctor to user account)
   - medicine_stock_log → added `user_id` (track who changed stock)
   - prescriptions → added `created_by_user_id` (track who created)

---

## 👥 User Roles

### 1. **Admin** 🔐
**Full system access**

**Can Access:**
- ✅ Admin Dashboard (`/admin/dashboard`)
- ✅ User Management (`/admin/users`)
- ✅ Medicine Management (`/admin/medicines`)
- ✅ QR Code Generator (`/admin/qr-codes`)
- ✅ All other interfaces (receptionist, doctor, pharmacy, ultrasound, dashboard)

**Responsibilities:**
- Create and manage user accounts
- Link doctors to user accounts
- Add and manage medicines
- Generate QR codes for distribution
- View system activity logs
- Configure system settings

### 2. **Manager** 📊
**Read-only oversight**

**Can Access:**
- ✅ Admin Dashboard (view-only)
- ✅ Activity Logs
- ✅ Reports and Statistics
- ⚠️ Cannot create/edit users or medicines

### 3. **Doctor** 👨‍⚕️
**Medical consultation**

**Can Access:**
- ✅ Doctor Interface (`/doctor`)
- ✅ Dashboard (view stats)
- 🔒 Only sees their own queue (auto-assigned)

**What Happens:**
- When doctor logs in, system auto-detects their doctor_id
- Queue automatically filters to show only their patients
- Prescriptions auto-assign their doctor_id

### 4. **Pharmacist** 💊
**Medicine dispensing**

**Can Access:**
- ✅ Pharmacy Interface (`/pharmacy`)
- ✅ Dashboard (view stats)
- ⚠️ Can adjust medicine stock (with reason tracking)

### 5. **Receptionist** 📝
**Patient registration**

**Can Access:**
- ✅ Receptionist Interface (`/receptionist`)
- ✅ Dashboard (view stats)
- 📷 QR code scanner integration

### 6. **Ultrasound Technician** 🔬
**Ultrasound imaging**

**Can Access:**
- ✅ Ultrasound Interface (`/ultrasound`)
- ✅ Dashboard (view stats)

---

## ✨ Features Overview

### 🔐 Authentication

**Login System:**
- Secure password hashing (werkzeug + bcrypt)
- Session-based authentication (24-hour timeout)
- HTTP-only cookies (XSS protection)
- Auto-redirect based on role

**Files Involved:**
- `routes/auth.py` - Login/logout endpoints
- `models/user.py` - User management
- `templates/login.html` - Login page
- `utils/auth.py` - Decorators (@login_required, @role_required)

### 👥 User Management

**Create Users:**
1. Login as admin
2. Go to `/admin/users`
3. Click "Create New User"
4. Fill in:
   - Username
   - Password
   - Full Name
   - Role
   - Email (optional)
   - Link to Doctor (if role = doctor)

**User CRUD:**
- Create: `/admin/api/users` POST
- Read: `/admin/api/users` GET
- Update: `/admin/api/users/<id>` PUT
- Deactivate: `/admin/api/users/<id>` DELETE

**Files Involved:**
- `routes/admin.py` - User management endpoints
- `models/user.py` - User CRUD operations
- `templates/admin/users.html` - User management UI

### 💊 Medicine Management

**Add Medicines:**
1. Login as admin
2. Go to `/admin/medicines`
3. Click "Add New Medicine"
4. Fill in details (name, stock, unit, expiry)

**Adjust Stock:**
1. Click "Adjust Stock" on any medicine
2. Enter amount (+500 to add, -50 to reduce)
3. Provide reason (e.g., "Restock from supplier")
4. System logs who made the change

**Low Stock Alerts:**
- Automatically highlights medicines < 100 units
- Shows warning banner with count

**Files Involved:**
- `routes/admin.py` - Medicine endpoints
- `templates/admin/medicines.html` - Medicine management UI
- `models/database.py` - Medicine queries

### 🔲 QR Code Generation

**Bulk Generate:**
1. Login as admin
2. Go to `/admin/qr-codes`
3. Enter quantity (1-1000)
4. Click "Generate QR Codes"
5. Click "Download PDF for Printing"

**QR Code Format:**
- Pattern: `CMS-{12_CHAR_UUID}`
- Example: `CMS-A1B2C3D4E5F6`

**PDF Output:**
- A4 page size
- 4 QR codes per row
- QR code + text label
- Ready to print and cut

**Files Involved:**
- `routes/admin.py` - QR generation endpoints
- `models/qr_code.py` - QR code logic (qrcode + reportlab)
- `templates/admin/qr_generator.html` - QR generator UI

### 📜 Activity Logs

**What Gets Logged:**
- User login/logout
- User creation/updates
- Patient registration
- Medicine stock changes
- Prescription creation
- QR code generation

**View Logs:**
1. Login as admin/manager
2. Go to `/admin/dashboard`
3. Scroll to "Recent Activity"
4. Or call: `GET /admin/api/activity-log?limit=100`

**Files Involved:**
- `models/activity_log.py` - Logging operations
- `utils/auth.py` - log_activity() helper

---

## 📖 How to Use

### Scenario 1: Setting Up New Users

**Goal:** Create accounts for your medical team

1. **Login as Admin:**
   - http://localhost:5000
   - Username: `admin`, Password: `admin123`

2. **Create a Doctor User:**
   - Go to `/admin/users`
   - Click "Create New User"
   - Fill in:
     - Username: `dr_sarah`
     - Password: `temp123`
     - Full Name: `Dr. Sarah Johnson`
     - Role: `doctor`
     - Link to Doctor: Select "Dr. Sarah Johnson" from dropdown
   - Click "Create User"

3. **Create Other Staff:**
   - Repeat for pharmacists, receptionists, etc.
   - **Tip:** Ask them to change password on first login

### Scenario 2: Managing Medicine Inventory

**Goal:** Add new medicines and track stock

1. **Add New Medicine:**
   - Go to `/admin/medicines`
   - Click "Add New Medicine"
   - Fill in:
     - Name: `Amoxicillin 500mg`
     - Description: `Antibiotic`
     - Stock: `5000`
     - Unit: `capsules`
     - Expiry: `2027-12-31`
   - Click "Add Medicine"

2. **Restock Existing Medicine:**
   - Find medicine in table
   - Click "Adjust Stock"
   - Enter: `+1000` (to add 1000 units)
   - Reason: `Restock from pharmacy supplier`
   - Click "Adjust Stock"
   - **Result:** Stock updated, change logged with your user_id

3. **View Low Stock:**
   - Low stock alert shows automatically
   - Medicines with < 100 units highlighted in yellow

### Scenario 3: Generating QR Codes for Event

**Goal:** Print 200 QR codes to distribute to patients

1. **Generate QR Codes:**
   - Go to `/admin/qr-codes`
   - Enter Quantity: `200`
   - Click "Generate QR Codes"
   - Wait 2-3 seconds (generates 200 unique codes)

2. **Download PDF:**
   - Click "Download PDF for Printing"
   - Save file: `qr_codes_200.pdf`

3. **Print:**
   - Open PDF
   - Print on adhesive label sheets (4 per page)
   - Cut and distribute to patients

4. **Patient Registration:**
   - Receptionist scans QR code (receptionist interface)
   - System looks up patient or pre-fills national ID
   - Faster registration process

### Scenario 4: Doctor Workflow

**Goal:** Doctor logs in and sees their own queue

1. **Doctor Login:**
   - Username: `dr_sarah`
   - Password: (their password)

2. **Auto-Redirect:**
   - System redirects to `/doctor`
   - Queue **automatically filtered** to Dr. Sarah's patients only

3. **Create Prescription:**
   - Click on patient in queue
   - Fill in diagnosis, medicines
   - Click "Submit Prescription"
   - **Result:** Prescription auto-assigned to Dr. Sarah's doctor_id

4. **Activity Logged:**
   - Action: `prescription_created`
   - User: Dr. Sarah's user_id
   - Details: Patient ID, prescription details

---

## 🔧 Making Modifications

### Adding a New User Role

**Example:** Add "nurse" role

1. **Update Database Constraint:**
   ```sql
   ALTER TABLE users DROP CONSTRAINT users_role_check;
   ALTER TABLE users ADD CONSTRAINT users_role_check
       CHECK (role IN ('admin', 'doctor', 'pharmacist', 'receptionist', 'ultrasound_tech', 'manager', 'nurse'));
   ```

2. **Update routes/auth.py:**
   ```python
   # In login() function, add redirect case
   elif role == 'nurse':
       return redirect('/nurse')
   ```

3. **Create Route in app.py:**
   ```python
   @app.route('/nurse')
   @login_required
   @role_required('admin', 'nurse')
   def nurse():
       return render_template('nurse.html')
   ```

4. **Add to Base Template:**
   ```html
   {% if session.role in ['nurse', 'admin'] %}
       <a href="/nurse" class="nav-link">Nurse</a>
   {% endif %}
   ```

### Adding a New Admin Feature

**Example:** Add "Backup Database" button

1. **Add Route in routes/admin.py:**
   ```python
   @admin_bp.route('/api/backup-database', methods=['POST'])
   @login_required
   @role_required('admin')
   def backup_database():
       import subprocess
       from datetime import datetime

       filename = f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.sql"
       subprocess.run([
           'docker', 'exec', 'charity_medical_db',
           'pg_dump', '-U', 'postgres', 'charity_medical',
           '-f', f'/tmp/{filename}'
       ])

       log_activity('database_backup', 'system', None, f'Backup created: {filename}')
       return jsonify({'success': True, 'filename': filename}), 200
   ```

2. **Add Button in templates/admin/dashboard.html:**
   ```html
   <button onclick="backupDatabase()" class="btn btn-warning">Backup Database</button>

   <script>
   async function backupDatabase() {
       if (confirm('Create database backup?')) {
           const response = await apiRequest('/admin/api/backup-database', {
               method: 'POST'
           });
           if (response.success) {
               alert('Backup created: ' + response.filename);
           }
       }
   }
   </script>
   ```

### Customizing Password Requirements

**File:** `config.py`

```python
# Current
PASSWORD_MIN_LENGTH = 6

# Change to
PASSWORD_MIN_LENGTH = 8
```

**Add Validation in models/user.py:**

```python
from config import Config

@staticmethod
def create(username, password, full_name, role, email=None):
    if len(password) < Config.PASSWORD_MIN_LENGTH:
        raise ValueError(f"Password must be at least {Config.PASSWORD_MIN_LENGTH} characters")

    # ... rest of code
```

### Adding Email Notifications

**Example:** Email when user is created

1. **Install Package:**
   ```bash
   pip install Flask-Mail
   ```

2. **Add to config.py:**
   ```python
   MAIL_SERVER = 'smtp.gmail.com'
   MAIL_PORT = 587
   MAIL_USE_TLS = True
   MAIL_USERNAME = os.getenv('MAIL_USERNAME')
   MAIL_PASSWORD = os.getenv('MAIL_PASSWORD')
   ```

3. **In routes/admin.py:**
   ```python
   from flask_mail import Mail, Message

   mail = Mail(app)

   @admin_bp.route('/api/users', methods=['POST'])
   def create_user():
       # ... create user ...

       # Send email
       if data.get('email'):
           msg = Message(
               'Your Account Has Been Created',
               sender='noreply@charity-medical.org',
               recipients=[data['email']]
           )
           msg.body = f"""
           Your account has been created:
           Username: {data['username']}
           Password: {data['password']}
           Please change your password after first login.
           """
           mail.send(msg)
   ```

---

## 🐛 Troubleshooting

### Cannot Login - "Invalid credentials"

**Check:**
1. Is admin user created?
   ```bash
   docker exec -it charity_medical_db psql -U postgres -d charity_medical -c "SELECT * FROM users WHERE username='admin';"
   ```

2. If no results, create admin:
   ```bash
   python -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('admin123'))"
   # Copy the hash

   docker exec -it charity_medical_db psql -U postgres -d charity_medical
   INSERT INTO users (username, password_hash, full_name, role, is_active)
   VALUES ('admin', 'PASTE_HASH_HERE', 'Admin', 'admin', TRUE);
   ```

3. Or use CLI command:
   ```bash
   flask create-admin
   ```

### "Table does not exist" Error

**Solution:** Apply auth schema

```bash
docker exec -i charity_medical_db psql -U postgres -d charity_medical < database/auth_schema.sql
```

### Session Not Persisting

**Check SECRET_KEY in .env:**

```env
SECRET_KEY=your-very-long-random-secret-key-here
```

Generate new one:
```python
import secrets
print(secrets.token_hex(32))
```

### Cannot Access Admin Pages

**Check session in browser:**
1. Open DevTools (F12)
2. Application → Cookies
3. Look for `charity_medical_session`
4. If missing, login again

**Check role:**
```python
# In Python shell
from models.user import User
user = User.get_by_username('admin')
print(user['role'])  # Should be 'admin'
```

### QR Code PDF Not Generating

**Check reportlab installed:**
```bash
pip list | findstr reportlab
```

If missing:
```bash
pip install reportlab==4.0.7
```

### Activity Log Not Recording

**Check user_id in session:**
```python
# Add to any route
from flask import session
print("Session:", session)
```

Should see:
```
Session: {'user_id': 1, 'username': 'admin', 'role': 'admin', ...}
```

---

## 📚 Key Files Reference

### Authentication Files
- `routes/auth.py` - Login/logout endpoints
- `models/user.py` - User CRUD with password hashing
- `utils/auth.py` - Decorators (@login_required, @role_required)
- `templates/login.html` - Login page
- `templates/base.html` - Base template with navigation

### Admin Files
- `routes/admin.py` - All admin API endpoints
- `templates/admin/dashboard.html` - Admin dashboard
- `templates/admin/users.html` - User management
- `templates/admin/medicines.html` - Medicine management
- `templates/admin/qr_generator.html` - QR code generator

### QR Code Files
- `models/qr_code.py` - QR generation logic
- `database/auth_schema.sql` - qr_code_inventory table

### Activity Log Files
- `models/activity_log.py` - Activity logging
- `database/auth_schema.sql` - activity_log table

### Configuration
- `config.py` - Session settings, password requirements
- `app.py` - Blueprint registration, route protection
- `.env` - SECRET_KEY, database credentials

---

## 🎓 Next Steps

1. **Change Default Password:**
   - Login as admin
   - Go to profile (add this feature if needed)
   - Change password

2. **Create Your Team:**
   - Add all doctors, pharmacists, staff
   - Link doctors to existing doctor records

3. **Generate QR Codes:**
   - Generate enough for your event
   - Print and distribute

4. **Test Each Role:**
   - Login as doctor, pharmacist, receptionist
   - Verify they only see their interfaces

5. **Monitor Activity:**
   - Check activity logs regularly
   - Watch for unauthorized access

6. **Backup Database:**
   - Set up regular backups
   - Test restore process

---

## 💡 Tips

- **Development:** Use DEBUG=True in .env
- **Production:** Set DEBUG=False, use strong SECRET_KEY
- **Security:** Change default admin password immediately
- **Passwords:** Use strong passwords for production
- **Backups:** Automate database backups
- **Logs:** Review activity logs weekly
- **Updates:** Keep dependencies updated

---

**You're all set! 🎉**

Your system now has enterprise-grade authentication and admin features. If you need help making modifications or adding features, refer to the "Making Modifications" section above.
