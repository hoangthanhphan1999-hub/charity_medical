# Complete Blood Test System - Installation & Testing Guide

## What Was Implemented

A complete workflow system where:
1. **Doctors** can send patients for blood tests or ultrasounds
2. **Blood Test Technicians** perform tests and enter results
3. **Patients** return to doctor queue with results
4. **Doctors** review results and prescribe medication

---

## Files Created/Modified

### New Files Created
1. ✅ `database/blood_test_schema.sql` - Database schema (APPLIED ✓)
2. ✅ `models/blood_test.py` - Blood test models
3. ✅ `routes/blood_test.py` - Blood test API routes
4. ✅ `templates/blood_test.html` - Blood test technician interface

### Files Modified
1. ✅ `models/user.py` - Added blood_test_tech role
2. ⏳ `app.py` - Need to register blood_test_bp blueprint
3. ⏳ `routes/auth.py` - Need to add blood_test_tech redirect
4. ⏳ `templates/base.html` - Need to add Blood Test navigation
5. ⏳ `templates/doctor.html` - Need to add test ordering buttons

---

## Step-by-Step Installation

### Step 1: Copy New Files to WSL

```bash
# In WSL terminal
cd ~/charity-medical-system

# Copy new files
cp /mnt/c/Users/hoang/charity-medical-system/database/blood_test_schema.sql ~/charity-medical-system/database/
cp /mnt/c/Users/hoang/charity-medical-system/models/blood_test.py ~/charity-medical-system/models/
cp /mnt/c/Users/hoang/charity-medical-system/models/user.py ~/charity-medical-system/models/
cp /mnt/c/Users/hoang/charity-medical-system/routes/blood_test.py ~/charity-medical-system/routes/
cp /mnt/c/Users/hoang/charity-medical-system/templates/blood_test.html ~/charity-medical-system/templates/
```

### Step 2: Update app.py

Add these lines to `app.py`:

**After line 32 (after `from routes.admin import admin_bp`):**
```python
from routes.blood_test import blood_test_bp
```

**After line 40 (after `app.register_blueprint(admin_bp)`):**
```python
app.register_blueprint(blood_test_bp)
```

**After line 67 (in the index() function redirects):**
```python
    elif role == 'blood_test_tech':
        return redirect('/blood-test')
```

**After line 106 (after the dashboard route):**
```python
@app.route('/blood-test')
@login_required
@role_required('admin', 'blood_test_tech')
def blood_test():
    """Blood test interface"""
    return render_template('blood_test.html')
```

### Step 3: Update routes/auth.py

In `routes/auth.py`, add blood_test_tech redirect in `login_page()` function:

**After line 33:**
```python
        elif role == 'blood_test_tech':
            return redirect('/blood-test')
```

### Step 4: Update templates/base.html

Add Blood Test navigation link. After line 33 (after Pharmacy link):

```html
            {% if session.role in ['blood_test_tech', 'admin'] %}
                <a href="/blood-test" class="nav-link">Blood Test</a>
            {% endif %}
```

### Step 5: Create Blood Test Technician User

```bash
# In WSL, with venv activated
cd ~/charity-medical-system
source venv/bin/activate

python3 << 'EOF'
from models.user import User

if not User.get_by_username('blood_test_tech'):
    user_id = User.create('blood_test_tech', 'bloodtest123', 'Blood Test Technician', 'blood_test_tech')
    print(f'Created blood test technician user (ID: {user_id})')
else:
    print('Blood test technician user already exists')
EOF
```

### Step 6: Update Doctor Interface (Add Test Ordering Buttons)

I'll create a separate patch file for this...

---

## Quick Manual Updates (Copy-Paste Method)

Since we have many files to update, here's the fastest way:

### Update 1: app.py

**Find this section (around line 32):**
```python
from routes.admin import admin_bp
```

**Add below it:**
```python
from routes.blood_test import blood_test_bp
```

**Find this section (around line 40):**
```python
app.register_blueprint(admin_bp)
```

**Add below it:**
```python
app.register_blueprint(blood_test_bp)
```

**Find this section (around line 65-67):**
```python
    elif role == 'ultrasound_tech':
        return redirect('/ultrasound')
    else:
        return redirect('/dashboard')
```

**Change to:**
```python
    elif role == 'ultrasound_tech':
        return redirect('/ultrasound')
    elif role == 'blood_test_tech':
        return redirect('/blood-test')
    else:
        return redirect('/dashboard')
```

**Find this section (around line 106, after dashboard route):**
```python
@app.route('/dashboard')
@login_required
def dashboard():
    """Dashboard interface"""
    return render_template('dashboard.html')
```

**Add after it:**
```python


@app.route('/blood-test')
@login_required
@role_required('admin', 'blood_test_tech')
def blood_test():
    """Blood test interface"""
    return render_template('blood_test.html')
```

### Update 2: routes/auth.py

**Find this section (around line 32-34):**
```python
        elif role == 'ultrasound_tech':
            return redirect('/ultrasound')
        else:
            return redirect('/dashboard')
```

**Change to:**
```python
        elif role == 'ultrasound_tech':
            return redirect('/ultrasound')
        elif role == 'blood_test_tech':
            return redirect('/blood-test')
        else:
            return redirect('/dashboard')
```

### Update 3: templates/base.html

**Find this section (around line 31-33):**
```html
            {% if session.role in ['pharmacist', 'admin'] %}
                <a href="/pharmacy" class="nav-link">Pharmacy</a>
            {% endif %}
```

**Add after it:**
```html
            {% if session.role in ['blood_test_tech', 'admin'] %}
                <a href="/blood-test" class="nav-link">Blood Test</a>
            {% endif %}
```

---

## Testing the System

### Test 1: Blood Test Technician Login

1. **Restart Flask app** in WSL:
   ```bash
   # Press Ctrl+C
   ./run_wsl.sh
   ```

2. **Clear browser cookies** or use incognito

3. **Login:**
   - Username: `blood_test_tech`
   - Password: `bloodtest123`

4. **Expected Result:**
   - Should redirect to Blood Test interface
   - Should see "Blood Test Laboratory" page
   - Should see empty queue (no orders yet)

### Test 2: Doctor Ordering Blood Test (Manual Testing)

Since we haven't updated the doctor interface yet with buttons, you can test the API directly:

**In browser console (F12):**
```javascript
// First login as dr_sarah
// Then run this:
fetch('/api/blood-test/order', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
        patient_id: 1,  // Use a valid patient ID
        test_types: ['CBC', 'Metabolic Panel'],
        priority: 'Normal',
        notes: 'Test order'
    })
}).then(r => r.json()).then(console.log);
```

### Test 3: Complete Workflow (After Doctor Interface Update)

1. **Login as doctor** (dr_sarah / doctor123)
2. Click on a patient in queue
3. Click "Send to Blood Test" button
4. **Logout, Login as blood_test_tech**
5. See patient in blood test queue
6. Click patient, enter test results
7. Click "Save All Results"
8. **Logout, Login as doctor again**
9. See patient back in queue
10. Click patient - should see blood test results
11. Create prescription

---

## New User Credentials

| Username | Password | Role | Access |
|----------|----------|------|--------|
| `blood_test_tech` | `bloodtest123` | Blood Test Tech | Blood test interface only |

**All other credentials:** See [USER_CREDENTIALS.md](USER_CREDENTIALS.md)

---

## What's Next

I still need to update the doctor interface (`templates/doctor.html`) to add:
1. **"Send to Blood Test"** button
2. **"Send to Ultrasound"** button
3. **"Give Prescription"** button
4. **Display blood test results** section
5. **Display ultrasound results** section

Should I create the doctor interface updates now?

---

## Troubleshooting

**Error: Module 'blood_test' not found**
- Make sure you copied `models/blood_test.py` and `routes/blood_test.py` to WSL
- Restart Flask app

**Error: blood_test_orders table doesn't exist**
- Run: `docker exec -i charity_medical_db psql -U postgres -d charity_medical < database/blood_test_schema.sql`

**Can't login as blood_test_tech**
- Run the user creation script in Step 5 again
- Check: `docker exec charity_medical_db psql -U postgres -d charity_medical -c "SELECT * FROM users WHERE role='blood_test_tech';"`

**Blood Test tab not showing**
- Make sure you updated `templates/base.html`
- Clear browser cache
- Restart Flask app

---

## Summary

✅ Blood test database tables created (19 common tests pre-loaded)
✅ Blood test models created
✅ Blood test API routes created
✅ Blood test technician interface created
✅ Blood test technician role added
⏳ Need manual updates to app.py, auth.py, base.html (instructions above)
⏳ Need to update doctor interface (next step)

Follow the manual updates above, restart the app, and test! Let me know if you want me to create the doctor interface updates next.
