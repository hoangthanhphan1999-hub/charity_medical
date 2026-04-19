# Organization & Medicine Cabinet Architecture

## Overview

Organizations (Red Cross, Lions Club, local charities) sponsor medical screening events. Each organization owns a **persistent medicine cabinet** that travels with them from event to event. When an admin assigns an organization to an event, that event uses the org's cabinet directly — no copying, no separate event stock.

```
  ORGANIZATION (Red Cross)
  ┌──────────────────────────────────┐
  │  Medicine Cabinet (org_medicines) │
  │  ┌─────────────────────────────┐ │
  │  │ Paracetamol:   500 units   │ │
  │  │ Amoxicillin:   200 units   │ │
  │  │ Ibuprofen:     300 units   │ │
  │  └─────────────────────────────┘ │
  └──────────┬───────────────────────┘
             │  assigned to
             ▼
  ┌──────────────────────┐      ┌──────────────────────┐
  │  Event: Hanoi Feb    │      │  Event: HCMC Apr     │
  │  org_id = 1          │      │  org_id = 1          │
  │  (uses org's cabinet │      │  (same cabinet, but  │
  │   directly)          │      │   refilled by then)  │
  └──────────────────────┘      └──────────────────────┘
         (runs first)                (runs later)
```

**Key constraint:** An organization runs only **one event at a time**. This means there's no conflict — only one event is reading/writing the org's stock at any moment.

---

## Database Tables

### Complete Table Diagram

```
┌─────────────────────────────┐
│      organizations          │
├─────────────────────────────┤
│ org_id        SERIAL PK     │
│ org_name      VARCHAR UNIQUE│
│ description   TEXT          │
│ contact_person VARCHAR      │
│ contact_phone  VARCHAR      │
│ contact_email  VARCHAR      │
│ is_active     BOOLEAN       │
│ created_at    TIMESTAMP     │
│ updated_at    TIMESTAMP     │
└──────────┬──────────────────┘
           │ 1
           │
           │ has many
           ▼ N
┌─────────────────────────────┐       ┌─────────────────────────────┐
│      org_medicines          │       │        medicines            │
├─────────────────────────────┤       ├─────────────────────────────┤
│ id            SERIAL PK     │       │ medicine_id   SERIAL PK     │
│ org_id        FK→organizations│  N←──│ medicine_name VARCHAR       │
│ medicine_id   FK→medicines  │───1──→│ description   TEXT          │
│ stock_quantity INTEGER      │       │ unit          VARCHAR       │
│ reserved_quantity INTEGER   │       │ stock_quantity INTEGER      │
│ is_active     BOOLEAN       │       │ expiry_date   DATE         │
│ created_at    TIMESTAMP     │       └─────────────────────────────┘
│ updated_at    TIMESTAMP     │                (master catalog)
│ UNIQUE(org_id, medicine_id) │
└─────────────────────────────┘
       (org's persistent cabinet)


┌─────────────────────────────┐
│    event_configuration      │
├─────────────────────────────┤
│ config_id     SERIAL PK     │
│ event_name    VARCHAR       │
│ event_date    DATE          │
│ location      VARCHAR       │
│ org_id        FK→organizations│ ← NEW: links event to org
│ is_active     BOOLEAN       │
│ status        VARCHAR       │
│ age_threshold INTEGER       │
│ created_at    TIMESTAMP     │
└─────────────────────────────┘

┌─────────────────────────────┐
│    users                    │
├─────────────────────────────┤
│ user_id       SERIAL PK     │
│ username      VARCHAR       │
│ role          VARCHAR       │  ← includes 'org_manager'
│ org_id        FK→organizations│ ← links user to their org
│ full_name     VARCHAR       │
│ ...                         │
└─────────────────────────────┘

┌─────────────────────────────┐
│    medicine_stock_log       │
├─────────────────────────────┤
│ log_id        SERIAL PK     │
│ medicine_id   FK→medicines  │
│ change_amount INTEGER       │
│ reason        TEXT          │
│ performed_by  VARCHAR       │
│ event_id      FK→event_config│
│ org_id        FK→organizations│ ← NEW: tracks which org's stock changed
│ prescription_id FK          │
│ created_at    TIMESTAMP     │
└─────────────────────────────┘
```

### Stock Table Decision Logic

The system has three possible stock locations:

| Table | Used when | Purpose |
|-------|-----------|---------|
| `org_medicines` | Event has `org_id` | Org's persistent cabinet — survives between events |
| `event_medicines` | Event has no `org_id` | Standalone event stock — created per event |
| `medicines` | No event context | Global/legacy stock (fallback) |

**Priority:** `org_id` > `event_id` > global

```python
# This pattern appears in Medicine.get_all(), Medicine.deduct_stock(), etc.
if org_id:
    # Use org_medicines table
elif event_id:
    # Use event_medicines table
else:
    # Use global medicines table
```

---

## How It All Works Together

### Flow 1: Admin Creates an Organization

```
Admin Dashboard → Manage Organizations → Create
   ↓
   organizations table: new row
   (org_name: "Red Cross", contact_person: "Dr. Nguyen", ...)
   ↓
Admin adds medicines to org's cabinet
   ↓
   org_medicines table: rows created
   (org_id=1, medicine_id=5, stock_quantity=500)
   (org_id=1, medicine_id=12, stock_quantity=200)
```

**Route:** `POST /org/api/organizations` → creates org
**Route:** `POST /org/api/{org_id}/medicines` → adds medicines to cabinet

### Flow 2: Admin Creates an Event with Organization

```
Admin → Manage Events → Create New Event
   ↓
   Fills in: name, date, location
   Selects: Organization = "Red Cross"
   ↓
   event_configuration table: new row with org_id = 1
   ↓
Admin clicks "Setup" on the event
   ↓
   Assigns doctors, tables, rooms, staff (as normal)
   Medicine Cabinet section shows "from organization" label
   Stock shown is the org's live cabinet — not a copy!
```

**Route:** `POST /admin/api/events` with `org_id` in body

### Flow 3: During the Event (Doctor Prescribes)

```
Doctor writes prescription for patient
   ↓
   System resolves: event → org_id (via get_event_org_id())
   ↓
   Stock check: SELECT stock_quantity FROM org_medicines
                WHERE org_id = 1 AND medicine_id = 5
   ↓
   Reserve: UPDATE org_medicines SET reserved_quantity += 3
            WHERE org_id = 1 AND medicine_id = 5
   ↓
   prescription created with event_id
   ↓
   medicine_stock_log: change_amount=-3, org_id=1, event_id=7
```

### Flow 4: Pharmacist Dispenses

```
Pharmacist dispenses the prescription
   ↓
   System resolves: event → org_id
   ↓
   Deduct: UPDATE org_medicines SET stock_quantity -= 3,
                                    reserved_quantity -= 3
           WHERE org_id = 1 AND medicine_id = 5
   ↓
   medicine_stock_log: records the deduction with org_id
```

### Flow 5: After the Event — Org Manager Refills

```
Org manager logs in (role: org_manager, org_id: 1)
   ↓
   Redirected to /org/dashboard
   ↓
   Sees their cabinet: Paracetamol = 350 remaining (was 500, used 150)
   ↓
   Enters refill: +200 Paracetamol, reason: "Purchased from supplier"
   ↓
   UPDATE org_medicines SET stock_quantity += 200
   WHERE org_id = 1 AND medicine_id = 5
   ↓
   Stock is now 550 — ready for next event
```

**Route:** `PUT /org/api/my-cabinet/{medicine_id}/refill`

---

## The org_id Resolution Chain

When a doctor/pharmacist performs a stock operation during an event, the system needs to know: "Should I use org_medicines or event_medicines?"

```python
# utils/event.py
def get_event_org_id(event_id):
    """Check if this event belongs to an organization."""
    # Check session cache first
    cached = session.get('event_org_id')
    if cached is not None:
        return cached if cached != 0 else None

    # Query the database
    result = execute_query(
        "SELECT org_id FROM event_configuration WHERE config_id = %s",
        (event_id,), fetch_one=True
    )
    org_id = result['org_id'] if result and result.get('org_id') else None

    # Cache in session (0 means "no org" to distinguish from "not checked")
    session['event_org_id'] = org_id or 0
    return org_id
```

This is called in:
- `models/prescription.py` → when reserving stock during prescription
- `routes/pharmacy.py` → when dispensing medicines
- `routes/doctor.py` → when showing available medicines to the doctor

---

## Roles and Access

| Role | Can do | Org-related access |
|------|--------|-------------------|
| `admin` | Everything | Create/edit orgs, manage any cabinet, assign orgs to events |
| `org_manager` | Manage own org | View own cabinet, refill stock, view stock history |
| `doctor` | Prescribe | Sees medicines from org cabinet (if event has org) |
| `pharmacist` | Dispense | Deducts from org cabinet (if event has org) |

### Session Variables

When an `org_manager` logs in:
```python
session['user_id'] = user['user_id']
session['role'] = 'org_manager'
session['org_id'] = user['org_id']  # ← their organization
```

When any user works in an org-backed event:
```python
session['event_id'] = 7
session['event_org_id'] = 1  # ← cached by get_event_org_id()
```

---

## API Reference

### Admin: Organization Management

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/org/api/organizations` | List all orgs |
| POST | `/org/api/organizations` | Create org |
| GET | `/org/api/organizations/{id}` | Get org details |
| PUT | `/org/api/organizations/{id}` | Update org |
| DELETE | `/org/api/organizations/{id}` | Deactivate org |

### Admin: Organization Cabinet

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/org/api/{org_id}/medicines` | Get org's cabinet |
| POST | `/org/api/{org_id}/medicines` | Add medicines to cabinet (bulk) |
| PUT | `/org/api/{org_id}/medicines/{med_id}/stock` | Update stock (absolute or relative) |
| DELETE | `/org/api/{org_id}/medicines/{med_id}` | Remove medicine from cabinet |
| GET | `/org/api/{org_id}/stock-log` | Stock change history |

### Org Manager: Self-Service

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/org/api/my-cabinet` | View own cabinet + org info |
| PUT | `/org/api/my-cabinet/{med_id}/refill` | Refill a medicine |

### Master Catalog

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/org/api/master/medicines` | All medicines (for adding to cabinet) |

---

## Pages

| URL | Role | Description |
|-----|------|-------------|
| `/admin/organizations` | admin | Full org management: CRUD orgs, manage cabinets, view stock logs |
| `/org/dashboard` | org_manager | View own cabinet, refill stock, see recent stock changes |
| `/admin/events` | admin | Event setup — now includes Organization dropdown |

---

## File Map

### New Files

| File | Purpose |
|------|---------|
| `database/migration_organizations.sql` | Creates tables + alters existing ones |
| `models/organization.py` | Organization model: CRUD + cabinet operations |
| `routes/organization.py` | All org-related API endpoints + page routes |
| `templates/admin/organizations.html` | Admin org management UI |
| `templates/org/dashboard.html` | Org manager self-service UI |

### Modified Files

| File | What changed |
|------|-------------|
| `models/medicine.py` | `org_id` parameter added to: get_all, search, add_stock, deduct_stock, get_low_stock |
| `models/prescription.py` | Stock reservation uses org_medicines when event has org |
| `models/user.py` | Added `org_manager` to valid_roles |
| `routes/pharmacy.py` | Dispensing uses org_medicines when event has org |
| `routes/doctor.py` | Medicine list uses org_medicines when event has org |
| `routes/admin.py` | Event create/update accepts org_id; org_manager in valid_roles |
| `routes/auth.py` | Sets session['org_id']; org_manager redirect |
| `app.py` | Registers org_bp; org_manager redirect |
| `utils/event.py` | Added get_event_org_id() helper with session caching |
| `templates/admin/event_setup.html` | Org dropdown in event form; shows org cabinet in setup |
| `templates/admin/dashboard.html` | "Manage Organizations" button |

---

## Common Scenarios

### "We have a new organization that wants to join"
1. Admin → Manage Organizations → Create Organization
2. Fill in name, contact info
3. Add medicines from the master catalog to their cabinet (set initial stock quantities)

### "This org is running an event next week"
1. Admin → Manage Events → Create Event
2. Select the organization from the dropdown
3. Assign doctors, tables, rooms, staff as normal
4. The medicine cabinet automatically uses the org's cabinet — no need to add medicines separately

### "The event ended, stock is low"
1. Org manager logs in → sees their dashboard
2. Reviews current stock (reduced from the event)
3. Enters refill quantities + reason ("Purchased from supplier")
4. Stock updated — ready for next event

### "I want to see what medicines were used at a specific event"
The `medicine_stock_log` table records every change with both `org_id` and `event_id`. Admin can filter the stock log by event to see exactly what was consumed.

### "An event doesn't belong to any organization"
That's fine — the system falls back to `event_medicines` (the per-event stock table). The Organization dropdown in event setup is optional.
