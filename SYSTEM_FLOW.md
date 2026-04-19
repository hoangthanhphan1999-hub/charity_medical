# 🔄 System Flow Diagram & Architecture

## 📊 Complete System Flow

### 🔐 Authentication Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                        User Opens Browser                        │
│                     http://localhost:5000                        │
└───────────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
                    ┌───────────────────────┐
                    │   app.py: index()     │
                    │   Check session       │
                    └───────────┬───────────┘
                                │
                    ┌───────────┴───────────┐
                    │                       │
            ┌───────▼──────┐        ┌──────▼──────┐
            │ Has session? │        │ No session? │
            │   user_id    │        │             │
            └───────┬──────┘        └──────┬──────┘
                    │                      │
                    │                      ▼
                    │         ┌────────────────────────┐
                    │         │ Redirect to /login     │
                    │         │ routes/auth.py:        │
                    │         │ login_page()           │
                    │         └────────┬───────────────┘
                    │                  │
                    │                  ▼
                    │         ┌────────────────────────┐
                    │         │ templates/login.html   │
                    │         │ - Username input       │
                    │         │ - Password input       │
                    │         │ - Submit button        │
                    │         └────────┬───────────────┘
                    │                  │
                    │                  ▼
                    │         ┌────────────────────────┐
                    │         │ POST /api/login        │
                    │         │ routes/auth.py:        │
                    │         │ login()                │
                    │         └────────┬───────────────┘
                    │                  │
                    │                  ▼
                    │         ┌────────────────────────┐
                    │         │ models/user.py:        │
                    │         │ User.authenticate()    │
                    │         │ - Check password       │
                    │         │ - Verify active        │
                    │         └────────┬───────────────┘
                    │                  │
                    │         ┌────────┴────────┐
                    │         │                 │
                    │    ┌────▼────┐      ┌────▼─────┐
                    │    │ Success │      │  Failed  │
                    │    └────┬────┘      └────┬─────┘
                    │         │                │
                    │         ▼                ▼
                    │    ┌─────────────┐  ┌──────────────┐
                    │    │ Set session │  │ Return 401   │
                    │    │ - user_id   │  │ "Invalid     │
                    │    │ - username  │  │ credentials" │
                    │    │ - role      │  └──────────────┘
                    │    │ - full_name │
                    │    └─────┬───────┘
                    │          │
                    └──────────┘
                            │
                            ▼
                ┌───────────────────────┐
                │ Redirect based on     │
                │ user role             │
                └───────┬───────────────┘
                        │
        ┌───────────────┼───────────────┬──────────────┬─────────────┐
        │               │               │              │             │
    ┌───▼────┐   ┌──────▼──────┐  ┌────▼─────┐  ┌────▼────┐  ┌────▼────┐
    │ admin  │   │ receptionist│  │  doctor  │  │pharmacy │  │ultrasound│
    └───┬────┘   └──────┬──────┘  └────┬─────┘  └────┬────┘  └────┬────┘
        │               │               │             │            │
        ▼               ▼               ▼             ▼            ▼
/admin/dashboard  /receptionist    /doctor      /pharmacy    /ultrasound
```

### 🛡️ Protected Route Flow

```
User tries to access /doctor
        │
        ▼
┌────────────────────┐
│ @login_required    │
│ decorator checks   │
└────────┬───────────┘
         │
    ┌────┴─────┐
    │          │
┌───▼────┐ ┌──▼───────┐
│Has     │ │No        │
│session?│ │session?  │
└───┬────┘ └──┬───────┘
    │         │
    │         ▼
    │    ┌────────────────┐
    │    │Redirect /login │
    │    └────────────────┘
    │
    ▼
┌─────────────────────┐
│ @role_required      │
│ ('admin', 'doctor') │
└────────┬────────────┘
         │
    ┌────┴─────┐
    │          │
┌───▼──────┐ ┌▼────────┐
│Role      │ │Wrong    │
│matches?  │ │role?    │
└───┬──────┘ └┬────────┘
    │         │
    │         ▼
    │    ┌────────────┐
    │    │Return 403  │
    │    │"Forbidden" │
    │    └────────────┘
    │
    ▼
┌──────────────────┐
│Allow access      │
│Render doctor.html│
└──────────────────┘
```

---

## 📁 File Structure & Responsibilities

### **Routes Layer** (Handles HTTP requests)

```
routes/
├── auth.py              ← Login/Logout
│   ├── GET  /login                    → Render login page
│   ├── POST /api/login                → Authenticate user
│   ├── POST /api/logout               → Clear session
│   ├── GET  /api/me                   → Get current user
│   └── POST /api/change-password      → Change password
│
├── admin.py             ← Admin Features
│   ├── GET  /admin/dashboard          → Admin dashboard page
│   ├── GET  /admin/users              → User management page
│   ├── GET  /admin/medicines          → Medicine management page
│   ├── GET  /admin/qr-codes           → QR generator page
│   ├── GET  /admin/api/users          → List users
│   ├── POST /admin/api/users          → Create user
│   ├── PUT  /admin/api/users/<id>     → Update user
│   ├── DELETE /admin/api/users/<id>   → Delete user
│   ├── GET  /admin/api/medicines      → List medicines
│   ├── POST /admin/api/medicines      → Create medicine
│   ├── POST /admin/api/medicines/<id>/stock → Adjust stock
│   ├── POST /admin/api/qr-codes/bulk-generate → Generate QR codes
│   ├── POST /admin/api/qr-codes/generate-pdf  → Download PDF
│   └── GET  /admin/api/activity-log   → View logs
│
└── patient.py, doctor.py, pharmacy.py, ultrasound.py, dashboard.py
    (Existing routes - need @login_required decorator)
```

### **Models Layer** (Database operations)

```
models/
├── user.py              ← User Authentication
│   ├── create()         → Create new user with hashed password
│   ├── authenticate()   → Verify username/password
│   ├── get_by_id()      → Get user by ID
│   ├── get_all()        → List all users
│   ├── update()         → Update user fields
│   └── delete()         → Soft delete user
│
├── activity_log.py      ← Audit Logging
│   ├── log_action()     → Record user action
│   ├── get_recent()     → Get recent logs
│   └── get_by_user()    → Get logs for specific user
│
└── qr_code.py           ← QR Code Generation
    ├── QRCodeInventory:
    │   ├── generate_bulk()      → Create N QR codes
    │   ├── get_available()      → List available codes
    │   └── get_statistics()     → Count by status
    └── QRCodeGenerator:
        ├── generate_image()     → Create QR image (base64)
        └── generate_pdf_sheet() → Create PDF with QR grid
```

### **Utils Layer** (Helpers)

```
utils/
└── auth.py              ← Security Decorators
    ├── @login_required         → Require authentication
    ├── @role_required(roles)   → Require specific role
    ├── get_current_user()      → Get session user info
    └── log_activity()          → Helper to log actions
```

### **Templates Layer** (Frontend)

```
templates/
├── base.html            ← Base template (navigation, logout)
├── login.html           ← Login page
├── admin/
│   ├── dashboard.html   → Admin overview
│   ├── users.html       → User CRUD interface
│   ├── medicines.html   → Medicine inventory UI
│   └── qr_generator.html→ QR bulk generator UI
└── (existing templates need to extend base.html)
```

---

## 🔄 Common Workflows

### 1️⃣ **Create New User**

```
Admin logs in
    ↓
Visit /admin/users
    ↓
Click "Create New User"
    ↓
Fill form (username, password, role)
    ↓
POST /admin/api/users
    ↓
models/user.py: User.create()
    ↓
Hash password (werkzeug)
    ↓
INSERT into users table
    ↓
Log action to activity_log
    ↓
Return user_id
    ↓
Refresh user list
```

### 2️⃣ **Doctor Login & See Queue**

```
Doctor visits http://localhost:5000
    ↓
No session → Redirect /login
    ↓
Enter credentials (dr_sarah / password)
    ↓
POST /api/login
    ↓
User.authenticate() succeeds
    ↓
Set session:
    - user_id: 2
    - username: dr_sarah
    - role: doctor
    - doctor_id: 1 (auto-detected from doctors table)
    ↓
Redirect to /doctor
    ↓
@login_required passes ✓
@role_required('doctor') passes ✓
    ↓
Render doctor.html
    ↓
Frontend calls GET /api/doctor-queue?doctor_id=1
    ↓
Backend auto-filters by session['doctor_id']
    ↓
Returns only Dr. Sarah's patients
```

### 3️⃣ **Adjust Medicine Stock**

```
Admin visits /admin/medicines
    ↓
Click "Adjust Stock" on Aspirin
    ↓
Enter: +1000, Reason: "Restock from supplier"
    ↓
POST /admin/api/medicines/5/stock
    ↓
{
  "change_amount": 1000,
  "reason": "Restock from supplier"
}
    ↓
UPDATE medicines SET stock_quantity = stock_quantity + 1000
    ↓
INSERT into medicine_stock_log
    - medicine_id: 5
    - change_amount: 1000
    - user_id: 1 (admin)
    - reason: "Restock from supplier"
    ↓
Log activity: "medicine_stock_adjusted"
    ↓
Return updated medicine
```

### 4️⃣ **Generate QR Codes**

```
Admin visits /admin/qr-codes
    ↓
Enter quantity: 100
    ↓
Click "Generate QR Codes"
    ↓
POST /admin/api/qr-codes/bulk-generate
    ↓
models/qr_code.py: QRCodeInventory.generate_bulk(100, user_id=1)
    ↓
For i in range(100):
    - Generate unique code: CMS-{UUID}
    - INSERT into qr_code_inventory
    ↓
Return list of 100 codes
    ↓
Click "Download PDF"
    ↓
POST /admin/api/qr-codes/generate-pdf
    ↓
QRCodeGenerator.generate_pdf_sheet(codes)
    ↓
For each code:
    - Generate QR image (qrcode library)
    - Add to PDF (reportlab)
    ↓
Return PDF file
    ↓
Browser downloads qr_codes_100.pdf
```

---

## 🗂️ Database Schema

### **New Tables**

```sql
users
├── user_id (PK)
├── username (UNIQUE)
├── password_hash
├── full_name
├── email
├── role (admin/doctor/pharmacist/receptionist/ultrasound_tech/manager)
├── is_active
├── must_change_password
├── last_login
└── created_at

activity_log
├── log_id (PK)
├── user_id (FK → users)
├── action
├── entity_type
├── entity_id
├── details
├── ip_address
└── created_at

qr_code_inventory
├── qr_id (PK)
├── qr_code_data (UNIQUE)
├── status (Available/Assigned/Used)
├── assigned_to_patient_id (FK → patients)
├── generated_by (FK → users)
├── generated_at
└── assigned_at
```

### **Modified Tables**

```sql
doctors
└── + user_id (FK → users) -- Links doctor to login account

medicine_stock_log
└── + user_id (FK → users) -- Tracks who changed stock

prescriptions
└── + created_by_user_id (FK → users) -- Tracks who created prescription
```

---

## 🎯 Quick Reference

### **Login Credentials**
- Username: `admin`
- Password: `admin123`

### **Important URLs**
- Login: http://localhost:5000/login
- Admin Dashboard: http://localhost:5000/admin/dashboard
- User Management: http://localhost:5000/admin/users
- Medicine Management: http://localhost:5000/admin/medicines
- QR Generator: http://localhost:5000/admin/qr-codes

### **Key Files for Modifications**
- **Add new route:** `routes/admin.py` or create new blueprint
- **Add new model:** `models/` directory
- **Add new template:** `templates/admin/` directory
- **Change auth logic:** `utils/auth.py`
- **Change password rules:** `config.py` + `models/user.py`

### **Testing Endpoints**
```bash
# Test login
curl -X POST http://localhost:5000/api/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}'

# Test create user (need session cookie)
curl -X POST http://localhost:5000/admin/api/users \
  -H "Content-Type: application/json" \
  -H "Cookie: charity_medical_session=<session_cookie>" \
  -d '{"username":"test","password":"test123","full_name":"Test User","role":"receptionist"}'
```

---

## 📚 Documentation Files

1. **[START_HERE.md](START_HERE.md)** ← **Read this first!**
2. **[AUTHENTICATION_GUIDE.md](AUTHENTICATION_GUIDE.md)** ← Complete guide
3. **[IMPLEMENTATION_COMPLETE.md](IMPLEMENTATION_COMPLETE.md)** ← Technical details
4. **[SYSTEM_FLOW.md](SYSTEM_FLOW.md)** ← This file (flow diagrams)

---

**This file shows you HOW everything connects and flows through the system!** 🚀
