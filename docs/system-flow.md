# Charity Medical System - Complete Flow Architecture

## Overview

The system follows an **umbrella pattern** where:
- **Admin** creates and configures **Events**
- Each **Event** is a self-contained entity with its own doctors, tables, rooms, staff, medicines, and patients
- All data (queues, prescriptions, results) is scoped to an `event_id`

```
ADMIN (umbrella)
  |
  +-- Event: "March 2026 Screening"
  |     |-- Doctors: [Dr. David Kim, Dr. Nguyen]
  |     |-- Doctor Tables: [T1 -> Dr. Kim, T2 -> Dr. Nguyen]
  |     |-- Ultrasound Rooms: [US-1 (Dr. Kim + Staff Hoang)]
  |     |-- Staff: [Hoang Phan, Jane Doe]
  |     |-- Medicine Cabinet: [Paracetamol x500, Ibuprofen x200]
  |     |-- Patients: [Robert Johnson, Maria Garcia, ...]
  |     +-- All queues, prescriptions, results scoped here
  |
  +-- Event: "April 2026 Rural Clinic"
        |-- Doctors: [Dr. Tran, Dr. Le]
        |-- Doctor Tables: [T1 -> Dr. Tran]
        |-- Ultrasound Rooms: [US-1 (Dr. Le + Staff Mai)]
        |-- ...completely independent data
```

---

## Event Context: How Everything Gets Scoped

Every API call in the system calls `get_user_event_id()` (from `utils/event.py`) to determine which event the user is working in:

1. Checks `session['event_id']` (cached from previous selection)
2. Auto-detects: queries `event_users` table for the logged-in user -> if they belong to exactly **one** active event, selects it
3. Fallback: picks the most recent active event from `event_configuration`

This `event_id` is then used to filter **all queries** -- patients, queues, medicines, prescriptions, etc.

---

## Complete Patient Journey

### Registration (Receptionist)

**Page:** `/receptionist` | **API:** `POST /api/register-patient`

The receptionist enters: national ID, name, date of birth, gender, phone.

```
Receptionist fills form -> POST /api/register-patient
  |
  |  1. Create patient record (linked to event_id)
  |  2. Calculate age from date_of_birth
  |  3. Route by age:
  |
  +-- Age >= threshold (default 40) --> ULTRASOUND first
  |     auto_assign_ultrasound_room(event_id)
  |     -> picks room with fewest waiting patients
  |     -> patient status: "In Ultrasound Queue"
  |
  +-- Age < threshold --> DOCTOR directly
        auto_assign_doctor_table(event_id)
        -> picks table with fewest waiting patients
        -> also gets the doctor assigned to that table
        -> patient status: "In Doctor Queue"
```

**Key point:** The patient is assigned to a **table** (not directly to a doctor). The doctor comes from whoever is assigned to that table in the event setup.

---

### Path A: Senior Patient (Ultrasound First)

```
1. ULTRASOUND ROOM
   Page: /ultrasound
   Doctor performs scan, staff records findings
   |
   |  Staff clicks patient -> status: "In Ultrasound"
   |  Staff types findings -> POST /api/ultrasound/create
   |  Staff clicks "Complete" -> POST /api/ultrasound/{id}/complete
   |
   |  *** AUTOMATIC TRANSITION ***
   |  System calls auto_assign_doctor_table(event_id)
   |  Patient moved to Doctor queue automatically
   |  Status: "In Doctor Queue"
   v

2. DOCTOR TABLE
   (continues same as Path B below)
```

### Path B: Young Patient (Doctor Directly)

```
2. DOCTOR TABLE
   Page: /doctor
   Doctor sees patient in their queue (auto-filtered to their table)
   |
   |  Doctor clicks patient -> status: "With Doctor"
   |  Doctor can view ultrasound results (if any)
   |  Doctor examines patient
   |
   |  Doctor has 3 options:
   |
   +-- Option 1: PRESCRIBE MEDICINES
   |     POST /api/prescription/create
   |     - Reserves stock (soft lock, doesn't deduct yet)
   |     - Creates pharmacy queue entry
   |     - Status: "In Pharmacy Queue"
   |     - Doctor queue marked "Completed"
   |     |
   |     v
   |   3. PHARMACY
   |      Page: /pharmacy
   |      Pharmacist sees prescription in queue
   |      POST /api/pharmacy/dispense/{prescription_id}
   |      - Converts reservation to actual stock deduction
   |      - Status: "Completed"  <-- PATIENT DONE
   |
   +-- Option 2: ORDER BLOOD TEST
   |     POST /api/blood-test/order
   |     - Removes patient from Doctor queue
   |     - Creates blood test order
   |     - Status: in Blood Test queue
   |     |
   |     v
   |   BLOOD TEST LAB
   |      Page: /blood-test
   |      Technician processes samples, enters results
   |      Marks order "Completed"
   |      *** AUTOMATIC: Patient re-queued to SAME doctor ***
   |      -> back to Doctor Table (step 2)
   |
   +-- Option 3: SEND TO ULTRASOUND
         POST /api/queue/add (queue_type: 'Ultrasound')
         - Removes patient from Doctor queue
         - Auto-assigns ultrasound room
         -> goes to Ultrasound (step 1), then back to Doctor
```

---

## Status Lifecycle

| Status | Set When | Set Where |
|---|---|---|
| `Registered` | Patient created | `Patient.create()` |
| `In Ultrasound Queue` | Assigned to ultrasound | `Queue.assign_to_queue('Ultrasound')` |
| `In Ultrasound` | Tech starts working | `Queue.update_status('In Progress')` |
| `In Doctor Queue` | Assigned to doctor table | `Queue.assign_to_queue('Doctor')` |
| `With Doctor` | Doctor starts consultation | `Queue.update_status('In Progress')` |
| `In Pharmacy Queue` | Prescription created | `Prescription.create()` |
| `Completed` | Pharmacy dispenses | `dispense_prescription()` |

---

## Auto-Assignment: How It Works

All three use the **least-loaded strategy**: pick the resource with the fewest waiting patients.

| Resource | Table Queried | Returns |
|---|---|---|
| Doctor Table | `event_doctor_tables` LEFT JOIN `patient_queue` | `(table_id, assigned_doctor_id)` |
| Ultrasound Room | `event_ultrasound_rooms` LEFT JOIN `patient_queue` | `room_id` |
| Doctor (standalone) | `event_doctors` LEFT JOIN `patient_queue` | `doctor_id` |

**Important:** During registration, the system assigns to a **table** (not a doctor directly). The doctor comes from the table's `assigned_doctor_id`. This is why a doctor must be assigned to a table in event setup to receive patients.

---

## Role-Based Page Access

| Role | Page | What They See |
|---|---|---|
| `admin` | `/admin/dashboard` | Everything -- manage events, users, doctors, medicines |
| `receptionist` | `/receptionist` | Patient registration form |
| `doctor` | `/doctor` | Their assigned table's queue, patient details, prescribe |
| `ultrasound_tech` | `/ultrasound` | Their assigned room's queue, record findings |
| `pharmacist` | `/pharmacy` | Prescription queue, dispense medicines |
| `blood_test_tech` | `/blood-test` | Blood test orders, enter results |
| `manager` | Reports | Organization-level reports |

Admin can access ALL pages via the navigation bar.

---

## Medicine Stock Architecture

Three tiers, checked in order:

```
1. org_medicines    -- if event belongs to an organization
2. event_medicines  -- if event has its own cabinet
3. medicines        -- global fallback
```

**Soft reservation system:**
- Doctor prescribes -> `reserved_quantity` increases (stock unchanged)
- Available = `stock_quantity - reserved_quantity`
- Pharmacist dispenses -> `stock_quantity` decreases AND `reserved_quantity` decreases
- If cancelled -> only `reserved_quantity` decreases (stock freed back up)

This prevents two doctors from prescribing the same medicine to different patients when stock is low.

---

## Database: Event-Scoped Tables

### Master Tables (shared across events)
- `master_patients` -- **global patient registry**, unique by `national_id`, demographics stored once
- `doctors` -- doctor profiles
- `users` -- login accounts
- `medicines` -- global medicine catalog
- `organizations` -- org profiles

### Junction Tables (link masters to events)
- `event_doctors` -- which doctors work at this event
- `event_doctor_tables` -- tables at this event (with `assigned_doctor_id`)
- `event_ultrasound_rooms` -- rooms at this event (with `assigned_doctor_id`, `assigned_staff_id`)
- `event_users` -- which staff/users work at this event
- `event_medicines` -- event-specific medicine stock

### Event-Scoped Data
- `patients` -- has `event_id` AND `master_patient_id` (FK to `master_patients`). Same person can have one row per event.
- `patient_queue` -- has `event_id`, `assigned_doctor_id`, `assigned_table_id`, `assigned_room_id`
- `prescriptions` -- has `event_id`
- `prescription_items` -- with `reservation_status`
- `pharmacy_print_queue` -- has `event_id`
- `ultrasound_results` -- has `event_id`
- `blood_test_orders` -- has `event_id`
- `blood_test_results` -- linked to orders

### Patient Registration Flow (Master + Event)

```
Receptionist registers national_id "123456":
  1. Check master_patients for national_id "123456"
     -> EXISTS: update demographics, get master_patient_id
     -> NOT EXISTS: create master record, get master_patient_id
  2. Check patients for national_id "123456" + event_id
     -> EXISTS at this event: return existing patient_id (don't duplicate)
     -> NOT EXISTS at this event: create new patients row with master_patient_id
  3. Route to queue based on age
```

---

## Navigation Flow (Who Goes Where)

```
Login -> role check -> redirect:

  admin        -> /admin/dashboard (can navigate to any page)
  receptionist -> /receptionist
  doctor       -> /doctor (auto-detects assigned table)
  ultrasound   -> /ultrasound (auto-detects assigned room)
  pharmacist   -> /pharmacy
  blood_test   -> /blood-test
```

### Auto-Detection on Login

- **Doctor page:** System checks `event_doctor_tables` for a table where `assigned_doctor_id` matches `session['doctor_id']`. If found, locks to that table and shows only its queue.

- **Ultrasound page:** System checks `event_ultrasound_rooms` for a room where `assigned_doctor_id` matches `session['doctor_id']` OR `assigned_staff_id` matches `session['user_id']`. If found, locks to that room.

- **Admin** always sees the dropdown to switch between tables/rooms.

---

## Does the Current System Follow the Umbrella Pattern?

**Yes.** Here's the evidence:

| Requirement | Status |
|---|---|
| Event has its own doctors | event_doctors junction table |
| Event has its own tables | event_doctor_tables (created per-event) |
| Event has its own rooms | event_ultrasound_rooms (created per-event) |
| Event has its own patients | patients.event_id |
| Event has its own queues | patient_queue.event_id |
| Event has its own medicines | event_medicines or org_medicines |
| Event has its own prescriptions | prescriptions.event_id |
| Event has its own ultrasound results | ultrasound_results.event_id |
| Event has its own blood tests | blood_test_orders.event_id |
| Event has its own pharmacy queue | pharmacy_print_queue.event_id |
| Events are independent | All queries filter by event_id |
| Admin manages everything | Admin can create/configure events, assign resources |

The admin creates the event, assigns doctors/staff/tables/rooms/medicines, activates it, and then each role works within that event's scope.
