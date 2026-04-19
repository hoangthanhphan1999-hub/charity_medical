# ⚡ Quick Reference Card

## 🚀 To Start the Application

### Option 1: Use the Batch File (Easy)
```
Double-click: RUN_APP.bat
```

### Option 2: Manual (Command Line)
```bash
# 1. Make sure Docker is running
docker ps

# 2. Start database if needed
docker-compose up -d

# 3. Activate environment and run
venv\Scripts\activate
python app.py
```

---

## 🔑 Login

- **URL:** http://localhost:5000
- **Username:** `admin`
- **Password:** `admin123`

---

## 📍 Important URLs

| URL | Description |
|-----|-------------|
| http://localhost:5000 | Home (redirects to login) |
| http://localhost:5000/login | Login page |
| http://localhost:5000/admin/dashboard | Admin dashboard |
| http://localhost:5000/admin/users | User management |
| http://localhost:5000/admin/medicines | Medicine inventory |
| http://localhost:5000/admin/qr-codes | QR code generator |
| http://localhost:5000/receptionist | Receptionist interface |
| http://localhost:5000/doctor | Doctor interface |
| http://localhost:5000/pharmacy | Pharmacy interface |
| http://localhost:5000/ultrasound | Ultrasound interface |
| http://localhost:5000/dashboard | General dashboard |

---

## 📚 Documentation Files

| File | When to Read |
|------|--------------|
| **[START_HERE.md](START_HERE.md)** | **Read first!** Quick start guide |
| **[AUTHENTICATION_GUIDE.md](AUTHENTICATION_GUIDE.md)** | Complete user guide with examples |
| **[SYSTEM_FLOW.md](SYSTEM_FLOW.md)** | Flow diagrams and architecture |
| **[IMPLEMENTATION_COMPLETE.md](IMPLEMENTATION_COMPLETE.md)** | What was implemented |
| **[QUICK_REFERENCE.md](QUICK_REFERENCE.md)** | This file - quick tips |

---

## 🎯 Common Tasks

### Create a New User
1. Login as admin
2. Visit http://localhost:5000/admin/users
3. Click "Create New User"
4. Fill form and submit

### Add Medicine
1. Login as admin
2. Visit http://localhost:5000/admin/medicines
3. Click "Add New Medicine"
4. Fill details and submit

### Generate QR Codes
1. Login as admin
2. Visit http://localhost:5000/admin/qr-codes
3. Enter quantity
4. Click "Generate QR Codes"
5. Click "Download PDF"

### Adjust Medicine Stock
1. Visit http://localhost:5000/admin/medicines
2. Find medicine, click "Adjust Stock"
3. Enter amount (+500 to add, -50 to reduce)
4. Provide reason
5. Submit

---

## 👥 User Roles

| Role | Username Example | Can Access |
|------|------------------|------------|
| Admin | `admin` | Everything |
| Doctor | `dr_sarah` | Doctor interface (own queue) |
| Pharmacist | `pharmacist` | Pharmacy interface |
| Receptionist | `receptionist` | Receptionist interface |
| Ultrasound Tech | `tech` | Ultrasound interface |
| Manager | `manager` | Dashboard, reports (read-only) |

---

## 🐛 Troubleshooting

### "Cannot login"
```bash
# Check database
docker ps

# Check if admin user exists
docker exec -it charity_medical_db psql -U postgres -d charity_medical -c "SELECT username, role FROM users;"

# If no users, apply schema
docker exec -i charity_medical_db psql -U postgres -d charity_medical < database/auth_schema.sql
```

### "Module not found"
```bash
# Activate environment
venv\Scripts\activate

# Reinstall
pip install -r requirements.txt
```

### "Endpoint not found"
```bash
# Restart Flask app
# Press Ctrl+C in terminal
# Run: python app.py
```

### Database errors
```bash
# Restart Docker
docker-compose down
docker-compose up -d

# Wait 10 seconds for PostgreSQL to start
```

---

## 🔧 Making Changes

### Add a New Admin Feature
1. **Add route** in `routes/admin.py`
2. **Add button** in `templates/admin/dashboard.html`
3. **Add JavaScript** to call the API
4. **Test** in browser

### Add a New User Role
1. Update database constraint in `database/auth_schema.sql`
2. Add redirect case in `routes/auth.py`
3. Create route in `app.py`
4. Create template in `templates/`

### Change Password Requirements
1. Edit `config.py`: `PASSWORD_MIN_LENGTH`
2. Add validation in `models/user.py: create()`

---

## 📝 File Locations

### **Important Code Files**
- `app.py` - Main application
- `config.py` - Configuration
- `routes/auth.py` - Login/logout
- `routes/admin.py` - Admin features
- `models/user.py` - User management
- `utils/auth.py` - Security decorators

### **Templates**
- `templates/login.html` - Login page
- `templates/base.html` - Base template
- `templates/admin/` - Admin templates

### **Database**
- `database/auth_schema.sql` - Authentication tables
- `.env` - Environment variables

---

## ⚙️ Environment Variables (.env)

```env
# Database
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_NAME=charity_medical
DATABASE_USER=postgres
DATABASE_PASSWORD=postgres

# Security (CHANGE IN PRODUCTION!)
SECRET_KEY=your-secret-key-change-in-production
DEBUG=False
PORT=5000
```

---

## 🔒 Security Checklist

Before going to production:

- [ ] Change default admin password
- [ ] Generate new SECRET_KEY in .env
- [ ] Set DEBUG=False in .env
- [ ] Enable HTTPS
- [ ] Set strong passwords for all users
- [ ] Review activity logs regularly
- [ ] Set up database backups

---

## 💡 Pro Tips

1. **Use RUN_APP.bat** - Easiest way to start
2. **Read AUTHENTICATION_GUIDE.md** - Has everything
3. **Check activity logs** - Admin dashboard → Recent Activity
4. **Test before event** - Create test users for each role
5. **Keep backups** - Use `docker exec charity_medical_db pg_dump`
6. **Monitor low stock** - Check medicines page daily

---

## 🆘 Quick Help

**Can't login?**
→ See [AUTHENTICATION_GUIDE.md](AUTHENTICATION_GUIDE.md) → Troubleshooting

**Need to understand the system?**
→ See [SYSTEM_FLOW.md](SYSTEM_FLOW.md) for flow diagrams

**Want to make changes?**
→ See [AUTHENTICATION_GUIDE.md](AUTHENTICATION_GUIDE.md) → Making Modifications

**What was implemented?**
→ See [IMPLEMENTATION_COMPLETE.md](IMPLEMENTATION_COMPLETE.md)

---

## 📞 Support

Check the documentation files - they answer almost everything!

**Documentation Priority:**
1. START_HERE.md (overview)
2. QUICK_REFERENCE.md (this file)
3. AUTHENTICATION_GUIDE.md (detailed guide)
4. SYSTEM_FLOW.md (architecture)

---

**Keep this file handy for quick reference!** 🚀
