# Multi-Event Architecture Guide

## Why So Many Changes?

The system was originally built as a **single-event system**. Every query used `DATE(created_at) = CURRENT_DATE` to filter "today's data" — which effectively meant "this event's data" since events ran one day at a time. There was no concept of assigning specific doctors, medicines, or rooms to a specific event.

To support multiple events (each with its own staff, medicine cabinet, and rooms), we needed to:
1. **Tag every piece of data with an `event_id`** — so we know which event it belongs to
2. **Create junction tables** — so each event can pick which doctors/medicines/rooms it uses
3. **Update every query** — to filter by `event_id` instead of `DATE()`

This is a **cross-cutting concern** — it touches everything, which is why so many files changed.

---

## The Big Picture

```
                    MASTER CATALOG (reusable across events)
                    ┌──────────────────────────────────────┐
                    │  doctors    medicines    rooms tables │
                    │  (Dr. Vu)  (Paracetamol) (Room 1)   │
                    └──────────┬───────────────────────────┘
                               │
                    JUNCTION TABLES (per-event links)
           ┌───────────────────┼───────────────────────┐
           ▼                   ▼                       ▼
    ┌─────────────┐   ┌──────────────┐        ┌─────────────┐
    │   Event A   │   │   Event B    │        │   Event C   │
    │ (Hanoi Feb) │   │ (HCMC Mar)   │        │ (Danang Apr)│
    ├─────────────┤   ├──────────────┤        ├─────────────┤
    │ Doctors:    │   │ Doctors:     │        │ Doctors:    │
    │  Dr. Vu     │   │  Dr. Vu      │        │  Dr. Tran   │
    │  Dr. Tran   │   │  Dr. Nguyen  │        │             │
    │ Medicines:  │   │ Medicines:   │        │ Medicines:  │
    │  500 Para.  │   │  300 Para.   │        │  200 Para.  │
    │  200 Amox.  │   │  100 Ibu.    │        │  150 Amox.  │
    │ Rooms: 1,2  │   │ Rooms: 1     │        │ Rooms: 1    │
    │ Tables: 1-4 │   │ Tables: 1-3  │        │ Tables: 1-2 │
    └─────────────┘   └──────────────┘        └─────────────┘
```

**Key idea:** Dr. Vu is ONE record in the `doctors` table, but can work at Event A AND Event B. Each event has its own medicine stock — Event A's 500 Paracetamol is completely separate from Event B's 300.

---

## Database Structure

### Before (single-event)
```
patients          → filtered by DATE(created_at) = CURRENT_DATE
patient_queue     → filtered by DATE(created_at) = CURRENT_DATE
prescriptions     → filtered by DATE(created_at) = CURRENT_DATE
medicines         → global stock (one number for all events)
doctors           → all doctors available everywhere
```

### After (multi-event)
```
patients          → has event_id column → filtered by WHERE event_id = ?
patient_queue     → has event_id column → filtered by WHERE event_id = ?
prescriptions     → has event_id column → filtered by WHERE event_id = ?

event_medicines   → per-event stock (each event has its own stock numbers)
event_doctors     → links doctors to specific events
event_rooms       → links ultrasound rooms to specific events
event_tables      → links doctor tables to specific events
event_users       → links staff to specific events

medicines         → now just a CATALOG (name, unit, description)
doctors           → now just a CATALOG (reusable across events)
```

---

## How It Works: Step by Step

### 1. Admin Creates an Event

**Admin Dashboard → Manage Events → Create Event**

```
Event Name: "Hanoi Community Health Feb 2026"
Date: 2026-02-20
Location: "Hanoi Community Center"
Age Threshold: 6  (kids ≤6 go to pediatric queue)
```

This creates a row in `event_configuration`. Status starts as "Draft".

### 2. Admin Assigns Resources

Still on the Event Setup page, the admin:

- **Picks doctors** from the master list → creates rows in `event_doctors`
- **Picks medicines** and sets stock quantities → creates rows in `event_medicines`
- **Picks ultrasound rooms** → creates rows in `event_ultrasound_rooms`
- **Picks doctor tables** and assigns a doctor to each → creates rows in `event_doctor_tables`
- **Picks staff** (receptionists, pharmacists, techs) → creates rows in `event_users`

### 3. Admin Activates the Event

Click "Activate" → sets `is_active = TRUE` and `status = 'Active'`.

Multiple events can be active simultaneously (e.g., two events in different cities on the same day).

### 4. Staff Logs In

When a user logs in:
1. System checks `event_users` — which active events is this user assigned to?
2. **If only 1 event** → auto-selects it, stores `event_id` in session
3. **If multiple events** → user sees a selection screen to pick which event to work on
4. The event name appears in the header bar

### 5. Patient Flow (All Scoped to Event)

```
Receptionist registers patient
    → patient.event_id = current event
    → patient added to queue with event_id
    → auto-assigned to a doctor TABLE from this event's tables

Doctor sees their queue
    → only patients from this event
    → prescribes medicine from this event's cabinet (event_medicines)
    → stock reserved from event_medicines, not global medicines

Pharmacist dispenses
    → stock deducted from event_medicines
    → prescription marked dispensed

Ultrasound tech
    → only sees rooms assigned to this event
    → only sees patients from this event's queue
```

### 6. Event Completes

Admin marks event as "Completed". Data is preserved forever — you can run reports filtered by any past event.

---

## File-by-File Explanation

### New Files

| File | What it does |
|------|-------------|
| `utils/event.py` | **Central helper** — every route calls `get_user_event_id()` to know which event the current user is working in. Also handles auto-detection, caching, and the `require_event` decorator. |
| `database/migration_multi_event.sql` | Adds `event_id` columns + creates 5 junction tables + backfills existing data |
| `database/fix_backfill.sql` | Run this if the main migration failed at the backfill step |
| `templates/admin/event_setup.html` | Admin UI to create events and assign resources |

### Modified Models (the "query layer")

| File | What changed | Why |
|------|-------------|-----|
| `models/queue.py` | Every method takes `event_id` param. Auto-assign queries use junction tables. | Queue is the core of patient flow — must know which event's doctors/tables/rooms to assign to |
| `models/patient.py` | `create()` stores `event_id`. Count/list queries filter by event. | Patients belong to an event |
| `models/medicine.py` | Stock operations read/write `event_medicines` instead of `medicines` | Each event has its own medicine cabinet |
| `models/prescription.py` | Prescriptions tagged with `event_id`. Stock reservations use `event_medicines`. | Prescriptions consume from the event's cabinet |
| `models/blood_test.py` | Orders/results tagged with `event_id`. Queue filtered by event. | Blood tests belong to an event |

### Modified Routes (the "API layer")

Every route file does the same pattern:
```python
from utils.event import get_user_event_id

def some_endpoint():
    event_id = get_user_event_id()  # Get current event from session
    result = SomeModel.some_method(event_id=event_id)  # Pass to model
```

| File | What changed |
|------|-------------|
| `routes/patient.py` | Passes event_id when registering patients |
| `routes/doctor.py` | Filters doctors/tables/medicines by event. Added event selection endpoints. |
| `routes/ultrasound.py` | Filters rooms and queue by event |
| `routes/pharmacy.py` | Dispenses from event-specific stock |
| `routes/blood_test.py` | Tags orders/results with event_id |
| `routes/dashboard.py` | All stats/reports filtered by event |
| `routes/admin.py` | New CRUD endpoints for event management |

### Modified Templates

| File | What changed |
|------|-------------|
| `templates/base.html` | Shows active event name in the header |
| `templates/admin/dashboard.html` | Added "Manage Events" button |

---

## Backward Compatibility

Every query has a fallback:
```python
if event_id:
    # New behavior: filter by event
    WHERE event_id = %s
else:
    # Old behavior: filter by date (still works if no event is set up)
    WHERE DATE(created_at) = CURRENT_DATE
```

This means the system works even if you haven't run the migration or set up any events — it just falls back to the old date-based filtering.

---

## Common Scenarios

### "I want to run a new event"
1. Admin → Manage Events → Create Event (name, date, location)
2. Assign doctors, set up medicine cabinet with stock, assign rooms/tables
3. Activate
4. Staff logs in → auto-assigned to the event → starts working

### "A doctor works at two events"
The doctor is ONE record in the `doctors` master table. They appear in `event_doctors` for both events. When they log in, they pick which event to work on.

### "I want to see data from a past event"
Dashboard reports accept an `event_id` parameter. Admin can filter reports by any event, past or present.

### "Two events happen on the same day in different cities"
Each has its own event_id, its own medicine stock, its own staff assignments. They're completely independent. Staff assigned to Event A only see Event A's data.
