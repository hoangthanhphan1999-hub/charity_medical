# Medicine Stock Concurrency Control & Version History

## Overview

This system implements **database-level concurrency control** to prevent race conditions when multiple pharmacists access medicine stock simultaneously, along with complete **version history tracking** for audit trails.

---

## 🎯 Problems Solved

### Problem 1: Race Conditions (Concurrent Access)

**Scenario:**
```
Time    Pharmacist A              Pharmacist B
----    ----------------          ----------------
10:00   Reads: Stock = 10
10:01                             Reads: Stock = 10
10:02   Dispenses 8 pills
10:03   Updates: Stock = 2
10:04                             Dispenses 7 pills
10:05                             Updates: Stock = 3  ❌ WRONG!
```

**Result:** Stock shows 3, but actually -5 (10 - 8 - 7). System allowed overdispensing!

**Solution:** Row-level locking + optimistic locking prevents this completely.

---

### Problem 2: Version History & Audit Trail

**Requirements:**
- ✅ Track every stock change with before/after quantities
- ✅ Record who made changes and why
- ✅ Link changes to prescriptions
- ✅ View current stock vs historical snapshots
- ✅ Reconstruct stock at any point in time

**Solution:** Complete audit logging with running totals and version numbers.

---

## 🔧 Implementation Details

### 1. Row-Level Locking (Pessimistic Locking)

**What it does:** Locks a specific medicine row when one user is updating it, forcing others to wait.

**How it works:**
```sql
SELECT stock_quantity, version
FROM medicines
WHERE medicine_id = 1
FOR UPDATE;  -- This line creates the lock
```

**Result:** Only ONE pharmacist can update a specific medicine at a time.

**Real-world analogy:** Like a bathroom door lock - only one person can use it at a time, others must wait.

---

### 2. Optimistic Locking (Version Numbers)

**What it does:** Detects if stock changed between when you read it and when you update it.

**How it works:**
1. User reads medicine with version #5
2. User calculates new stock
3. User submits update expecting version #5
4. If version is now #6, reject update (someone else changed it)

**Example:**
```python
# Step 1: Get current stock
medicine = MedicineSafe.get_current_stock(medicine_id=1)
# Returns: stock=10, version=5

# User takes time to review...

# Step 2: Try to deduct with version check
result = MedicineSafe.deduct_stock_safe(
    medicine_id=1,
    quantity=8,
    expected_version=5  # Must match current version
)

if not result['success']:
    print(result['error_message'])
    # "Stock was modified by another user. Please refresh."
```

**Real-world analogy:** Like editing a Wikipedia page - if someone edited it while you were typing, you get a conflict warning.

---

### 3. Database-Level Check Constraint

**What it does:** Prevents negative stock at the database level.

```sql
ALTER TABLE medicines
ADD CONSTRAINT medicines_stock_check
CHECK (stock_quantity >= 0);
```

**Result:** Even if application code has bugs, database REFUSES to allow negative stock.

---

### 4. Complete Audit Trail

**Stock Log Table Enhanced:**
```sql
CREATE TABLE medicine_stock_log (
    log_id SERIAL PRIMARY KEY,
    medicine_id INTEGER,
    change_amount INTEGER,           -- +100 or -5
    previous_quantity INTEGER,       -- Stock before change
    new_quantity INTEGER,            -- Stock after change
    reason VARCHAR(255),
    prescription_id INTEGER,
    performed_by VARCHAR(100),
    created_at TIMESTAMP
);
```

**What this enables:**
- Track exact stock at any point in time
- Reconstruct how stock got to current state
- Identify who made errors
- Generate compliance reports
- Detect patterns (theft, waste, etc.)

---

## 📋 Usage Examples

### Example 1: Simple Stock Deduction (Safe)

```python
from models.medicine_safe import MedicineSafe

# Dispense medicine for a prescription
result = MedicineSafe.deduct_stock_safe(
    medicine_id=1,
    quantity=5,
    prescription_id=123,
    performed_by='pharmacist_jane'
)

if result['success']:
    print(f"Success! New stock: {result['new_stock']}")
    print(f"New version: {result['new_version']}")
else:
    print(f"Failed: {result['error_message']}")
    # Possible errors:
    # - "Insufficient stock. Available: 3, Required: 5"
    # - "Medicine not found"
```

---

### Example 2: Stock Deduction with Version Check (Optimistic Locking)

```python
# Step 1: Get current stock (e.g., displayed on screen)
medicine = MedicineSafe.get_current_stock(medicine_id=1)
print(f"Stock: {medicine['stock_quantity']}")  # 10
print(f"Version: {medicine['version']}")       # 5

# User reviews, decides to dispense 8 pills
# (Meanwhile, another pharmacist might dispense 3 pills, changing version to 6)

# Step 2: Attempt deduction with version check
result = MedicineSafe.deduct_stock_safe(
    medicine_id=1,
    quantity=8,
    expected_version=medicine['version'],  # 5
    prescription_id=124,
    performed_by='pharmacist_john'
)

if not result['success']:
    # Stock was changed by someone else!
    print("⚠️ Stock was modified. Refreshing...")
    # Reload page with current stock
```

---

### Example 3: Add Stock (Receiving Inventory)

```python
# Receiving new shipment
result = MedicineSafe.add_stock_safe(
    medicine_id=1,
    quantity=500,
    reason='New shipment from supplier - Invoice #INV-2024-001',
    performed_by='admin_sarah'
)

if result['success']:
    print(f"Added 500 units. New stock: {result['new_stock']}")
```

---

### Example 4: Batch Dispensing (Prescription with Multiple Medicines)

```python
# Dispense entire prescription atomically
# All-or-nothing: if ANY medicine fails, NONE are dispensed

items = [
    {'medicine_id': 1, 'quantity': 5},
    {'medicine_id': 2, 'quantity': 10},
    {'medicine_id': 3, 'quantity': 2}
]

result = MedicineSafe.batch_deduct_stocks(
    items=items,
    prescription_id=125,
    performed_by='pharmacist_mike'
)

if result['success']:
    print("All medicines dispensed successfully!")
    for item in result['results']:
        print(f"Medicine {item['medicine_id']}: New stock = {item['new_stock']}")
else:
    print(f"Transaction failed: {result['error_message']}")
    # Example: "Failed on medicine 3: Insufficient stock"
    # Result: NONE of the medicines are dispensed
```

---

### Example 5: View Stock History (Audit Trail)

```python
# Get complete history for a medicine
history = MedicineSafe.get_stock_history(medicine_id=1, limit=50)

for entry in history:
    print(f"{entry['created_at']}: {entry['change_amount']:+d} units")
    print(f"  Before: {entry['previous_quantity']}, After: {entry['new_quantity']}")
    print(f"  Reason: {entry['reason']}")
    print(f"  By: {entry['performed_by']}")
    print(f"  Running Total: {entry['running_total']}")
    print()

# Output example:
# 2024-02-01 14:30:00: -5 units
#   Before: 100, After: 95
#   Reason: Dispensed for prescription #123
#   By: pharmacist_jane
#   Running Total: 95
#
# 2024-02-01 10:00:00: +100 units
#   Before: 0, After: 100
#   Reason: New shipment - Invoice #INV-001
#   By: admin_sarah
#   Running Total: 100
```

---

### Example 6: View Current Stock with Last Change

```python
# Get current stock with information about last change
stock_info = MedicineSafe.get_stock_with_last_change(medicine_id=1)

print(f"Medicine: {stock_info['medicine_name']}")
print(f"Current Stock: {stock_info['current_stock']}")
print(f"Version: {stock_info['version']}")
print(f"Last Change: {stock_info['last_change']:+d} units")
print(f"Reason: {stock_info['last_change_reason']}")
print(f"By: {stock_info['last_changed_by']}")
print(f"When: {stock_info['last_change_time']}")

# Output:
# Medicine: Paracetamol 500mg
# Current Stock: 95
# Version: 12
# Last Change: -5 units
# Reason: Dispensed for prescription #123
# By: pharmacist_jane
# When: 2024-02-01 14:30:00
```

---

## 🚀 Installation

### Step 1: Apply Database Migration

```bash
# From WSL/Linux terminal
cd /mnt/c/Users/hoang/charity-medical-system

# Apply the migration (make sure Docker is running first!)
docker exec -i charity_medical_db psql -U charity_user -d charity_medical_db < database/medicine_concurrency_fix.sql
```

Or using Python:

```python
# From Python shell
python3 -c "
from models.database import get_db_connection, close_db_connection

conn = get_db_connection()
cursor = conn.cursor()

with open('database/medicine_concurrency_fix.sql', 'r') as f:
    cursor.execute(f.read())

conn.commit()
cursor.close()
close_db_connection(conn)
print('Migration applied successfully!')
"
```

---

### Step 2: Update Your Routes to Use MedicineSafe

Replace old code in `routes/pharmacy.py`:

**Before (NOT thread-safe):**
```python
from models.medicine import Medicine

# Old way - has race conditions!
Medicine.deduct_stock(medicine_id, quantity, prescription_id, username)
```

**After (Thread-safe):**
```python
from models.medicine_safe import MedicineSafe

# New way - safe for concurrent access
result = MedicineSafe.deduct_stock_safe(
    medicine_id=medicine_id,
    quantity=quantity,
    prescription_id=prescription_id,
    performed_by=username
)

if not result['success']:
    return jsonify({
        'success': False,
        'error': result['error_message']
    }), 400

# Continue with success...
```

---

### Step 3: Update Frontend to Handle Version Conflicts

In your pharmacy interface JavaScript:

```javascript
async function dispenseMedicine(medicineId, quantity, prescriptionId) {
    // Get current stock with version
    const stockInfo = await apiRequest(`/api/medicine/${medicineId}/stock`);

    // Submit with version check
    const response = await apiRequest('/api/pharmacy/dispense', {
        method: 'POST',
        body: JSON.stringify({
            medicine_id: medicineId,
            quantity: quantity,
            prescription_id: prescriptionId,
            expected_version: stockInfo.version  // Include version
        })
    });

    if (!response.success) {
        if (response.error.includes('modified by another user')) {
            // Stock changed - reload and show warning
            showAlert('Stock was updated by another user. Please review and try again.', 'warning');
            await reloadStockInfo();
        } else {
            showAlert(response.error, 'error');
        }
    }
}
```

---

## 📊 Database Views Created

### 1. `medicine_stock_current`

Shows current stock with last change information:

```sql
SELECT * FROM medicine_stock_current WHERE medicine_id = 1;
```

Columns:
- `medicine_id`, `medicine_name`, `current_stock`, `version`
- `last_change`, `last_change_reason`, `last_changed_by`, `last_change_time`

---

### 2. `medicine_stock_history`

Shows complete history with running totals:

```sql
SELECT * FROM medicine_stock_history WHERE medicine_id = 1 ORDER BY created_at DESC;
```

Columns:
- All stock log fields
- `running_total` - Stock quantity after each change

---

## 🧪 Testing Concurrency

### Test Race Condition Protection

Open two terminal windows and run simultaneously:

**Terminal 1:**
```sql
BEGIN;
SELECT * FROM update_medicine_stock_safe(1, -5, 'Test 1', NULL, 'user1');
-- Wait 10 seconds
SELECT pg_sleep(10);
COMMIT;
```

**Terminal 2:** (immediately after starting Terminal 1)
```sql
BEGIN;
SELECT * FROM update_medicine_stock_safe(1, -3, 'Test 2', NULL, 'user2');
-- This will WAIT for Terminal 1 to finish due to row lock
COMMIT;
```

**Expected Result:** Terminal 2 waits for Terminal 1, ensuring stock is updated correctly.

---

### Test Insufficient Stock Protection

```sql
-- Set stock to 5
UPDATE medicines SET stock_quantity = 5 WHERE medicine_id = 1;

-- Try to deduct 10 (should fail)
SELECT * FROM update_medicine_stock_safe(1, -10, 'Test', NULL, 'user1');

-- Result: success=false, error='Insufficient stock. Available: 5, Required: 10'
```

---

### Test Version Conflict Detection

```sql
-- Get current version
SELECT stock_quantity, version FROM medicines WHERE medicine_id = 1;
-- Returns: stock=10, version=5

-- Update with correct version (should succeed)
SELECT * FROM update_medicine_stock_safe(1, -2, 'Test', NULL, 'user1', 5);
-- Returns: success=true, new_version=6

-- Try to update with old version (should fail)
SELECT * FROM update_medicine_stock_safe(1, -2, 'Test', NULL, 'user2', 5);
-- Returns: success=false, error='Stock was modified by another user...'
```

---

## 🔍 Audit & Compliance Queries

### Find who dispensed a medicine on a specific date

```sql
SELECT
    created_at,
    change_amount,
    previous_quantity,
    new_quantity,
    reason,
    performed_by
FROM medicine_stock_log
WHERE medicine_id = 1
  AND DATE(created_at) = '2024-02-01'
  AND change_amount < 0  -- Only deductions
ORDER BY created_at;
```

---

### Reconstruct stock at a specific point in time

```sql
-- What was the stock at 2024-02-01 12:00:00?
SELECT
    medicine_name,
    SUM(change_amount) as stock_at_time
FROM medicine_stock_log msl
JOIN medicines m ON msl.medicine_id = m.medicine_id
WHERE msl.medicine_id = 1
  AND msl.created_at <= '2024-02-01 12:00:00'
GROUP BY medicine_name;
```

---

### Find suspicious patterns (large deductions)

```sql
SELECT
    m.medicine_name,
    msl.change_amount,
    msl.reason,
    msl.performed_by,
    msl.created_at
FROM medicine_stock_log msl
JOIN medicines m ON msl.medicine_id = m.medicine_id
WHERE msl.change_amount < -50  -- Deducted more than 50 units
ORDER BY msl.created_at DESC;
```

---

### Daily stock movement report

```sql
SELECT
    DATE(created_at) as date,
    medicine_name,
    SUM(CASE WHEN change_amount > 0 THEN change_amount ELSE 0 END) as additions,
    SUM(CASE WHEN change_amount < 0 THEN ABS(change_amount) ELSE 0 END) as deductions,
    SUM(change_amount) as net_change
FROM medicine_stock_log msl
JOIN medicines m ON msl.medicine_id = m.medicine_id
WHERE DATE(created_at) >= CURRENT_DATE - INTERVAL '7 days'
GROUP BY DATE(created_at), medicine_name
ORDER BY date DESC, medicine_name;
```

---

## ⚡ Performance Considerations

### Row-Level Locking Impact

- **Locks only the specific medicine** being updated
- Other medicines can be updated concurrently
- Lock is released as soon as transaction commits (milliseconds)
- **No impact on read operations** (SELECT queries)

### When Pharmacist Might Wait

Only when **two pharmacists update the SAME medicine at the EXACT same time**. In practice:
- Wait time: < 100ms (time to complete transaction)
- Probability: Very low (different medicines, different timings)
- User experience: Seamless (happens too fast to notice)

---

## 🎓 Summary

| Feature | Old System | New System |
|---------|-----------|------------|
| **Race Conditions** | ❌ Possible | ✅ Prevented |
| **Negative Stock** | ❌ Possible | ✅ Prevented |
| **Version History** | ⚠️ Basic logging | ✅ Complete audit trail |
| **Stock at Point in Time** | ❌ No | ✅ Yes |
| **Who Changed What** | ⚠️ Partial | ✅ Complete |
| **Concurrent Updates** | ❌ Unsafe | ✅ Safe |
| **Performance** | ⚡ Fast | ⚡ Fast (minimal overhead) |

---

## 📚 Additional Resources

- [PostgreSQL SELECT FOR UPDATE Documentation](https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE)
- [Optimistic vs Pessimistic Locking](https://stackoverflow.com/questions/129329/optimistic-vs-pessimistic-locking)
- [Database Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html)

---

## 🆘 Troubleshooting

### "Direct stock updates not allowed"

If you enabled the trigger (commented out by default), you must use the safe function:

```python
# Don't do this:
execute_query("UPDATE medicines SET stock_quantity = 100 WHERE medicine_id = 1")

# Do this instead:
MedicineSafe.update_stock_safe(1, 100 - current_stock, 'Reason', None, 'admin')
```

---

### "Deadlock detected"

Very rare. Happens if two transactions update multiple medicines in different orders:
- Transaction 1: Updates Medicine A, then B
- Transaction 2: Updates Medicine B, then A

**Solution:** Always update medicines in consistent order (e.g., by medicine_id ascending).

---

Need help? Check the logs or contact your system administrator.
