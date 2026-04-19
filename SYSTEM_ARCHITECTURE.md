# Charity Medical System - Architecture & Flow Documentation

## Table of Contents
1. [System Overview](#system-overview)
2. [Architecture Diagram](#architecture-diagram)
3. [Patient Flow Diagram](#patient-flow-diagram)
4. [Authentication Flow](#authentication-flow)
5. [Medicine Reservation System](#medicine-reservation-system)
6. [API Endpoints](#api-endpoints)
7. [Database Schema](#database-schema)
8. [User Roles & Permissions](#user-roles--permissions)

---

## System Overview

This is a Flask-based web application for managing charity medical events. It handles:
- Patient registration and routing based on age
- Multi-station workflow (Receptionist → Ultrasound → Doctor → Pharmacy)
- Medicine inventory with soft reservation system
- Blood test ordering and results
- Real-time dashboard and reporting

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           CHARITY MEDICAL SYSTEM                             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                         PRESENTATION LAYER                            │   │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────────────┐ │   │
│  │  │ Login   │ │Reception│ │ Doctor  │ │Pharmacy │ │ Ultrasound/     │ │   │
│  │  │  Page   │ │  Page   │ │  Page   │ │  Page   │ │ Blood Test Page │ │   │
│  │  └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘ └───────┬─────────┘ │   │
│  │       │           │           │           │               │           │   │
│  │       └───────────┴───────────┴───────────┴───────────────┘           │   │
│  │                               │                                        │   │
│  │                    JavaScript (static/js/common.js)                    │   │
│  │                    CSS (static/css/style.css)                          │   │
│  └──────────────────────────────┬───────────────────────────────────────┘   │
│                                  │ HTTP/JSON                                 │
│  ┌──────────────────────────────┴───────────────────────────────────────┐   │
│  │                         APPLICATION LAYER                             │   │
│  │                           (Flask - app.py)                            │   │
│  │                                                                        │   │
│  │  ┌──────────────────────────────────────────────────────────────┐    │   │
│  │  │                      ROUTES (routes/)                         │    │   │
│  │  │  ┌─────────┐ ┌─────────┐ ┌──────────┐ ┌─────────┐ ┌────────┐│    │   │
│  │  │  │ auth.py │ │patient. │ │ doctor.  │ │pharmacy.│ │ admin. ││    │   │
│  │  │  │         │ │   py    │ │    py    │ │   py    │ │   py   ││    │   │
│  │  │  └─────────┘ └─────────┘ └──────────┘ └─────────┘ └────────┘│    │   │
│  │  │  ┌───────────┐ ┌─────────────┐ ┌────────────────────────────┐│    │   │
│  │  │  │ultrasound.│ │ blood_test. │ │       dashboard.py         ││    │   │
│  │  │  │    py     │ │     py      │ │                            ││    │   │
│  │  │  └───────────┘ └─────────────┘ └────────────────────────────┘│    │   │
│  │  └──────────────────────────────────────────────────────────────┘    │   │
│  │                                                                        │   │
│  │  ┌──────────────────────────────────────────────────────────────┐    │   │
│  │  │                    UTILITIES (utils/)                         │    │   │
│  │  │        auth.py - @login_required, @role_required              │    │   │
│  │  └──────────────────────────────────────────────────────────────┘    │   │
│  └──────────────────────────────┬───────────────────────────────────────┘   │
│                                  │                                           │
│  ┌──────────────────────────────┴───────────────────────────────────────┐   │
│  │                         DATA ACCESS LAYER                             │   │
│  │                           (models/)                                   │   │
│  │  ┌─────────┐ ┌─────────┐ ┌──────────────┐ ┌─────────┐ ┌───────────┐ │   │
│  │  │database.│ │ user.py │ │ patient.py   │ │medicine.│ │prescription│ │   │
│  │  │   py    │ │         │ │              │ │   py    │ │    .py    │ │   │
│  │  └─────────┘ └─────────┘ └──────────────┘ └─────────┘ └───────────┘ │   │
│  │  ┌─────────┐ ┌─────────────────┐ ┌────────────┐ ┌─────────────────┐ │   │
│  │  │queue.py │ │medicine_reserva-│ │blood_test. │ │ activity_log.py │ │   │
│  │  │         │ │    tion.py      │ │    py      │ │                 │ │   │
│  │  └─────────┘ └─────────────────┘ └────────────┘ └─────────────────┘ │   │
│  └──────────────────────────────┬───────────────────────────────────────┘   │
│                                  │ psycopg2                                  │
│  ┌──────────────────────────────┴───────────────────────────────────────┐   │
│  │                         DATABASE LAYER                                │   │
│  │                         (PostgreSQL)                                  │   │
│  │                                                                        │   │
│  │  ┌─────────────────────────────────────────────────────────────────┐ │   │
│  │  │  TABLES:                                                         │ │   │
│  │  │  • users              • patients           • patient_queue       │ │   │
│  │  │  • doctors            • prescriptions      • prescription_items  │ │   │
│  │  │  • medicines          • ultrasound_rooms   • ultrasound_results  │ │   │
│  │  │  • blood_test_orders  • blood_test_results • blood_test_types    │ │   │
│  │  │  • pharmacy_print_queue • activity_log    • event_configuration  │ │   │
│  │  │  • qr_code_inventory  • medicine_stock_log                       │ │   │
│  │  └─────────────────────────────────────────────────────────────────┘ │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Patient Flow Diagram

```
                                    ┌─────────────────┐
                                    │     PATIENT     │
                                    │    ARRIVES      │
                                    └────────┬────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────┐
│                            RECEPTIONIST STATION                             │
│  ┌────────────────────────────────────────────────────────────────────┐   │
│  │  1. Scan/Enter National ID                                          │   │
│  │  2. Collect patient info (name, DOB, gender, contact)              │   │
│  │  3. System calculates age automatically                             │   │
│  │  4. Generate QR Code for patient                                    │   │
│  │  API: POST /api/register-patient                                    │   │
│  └────────────────────────────────────────────────────────────────────┘   │
└────────────────────────────────────────┬───────────────────────────────────┘
                                         │
                                         ▼
                              ┌──────────────────────┐
                              │   AGE-BASED ROUTING  │
                              │   (Configurable)     │
                              │   Default: Age 40    │
                              └──────────┬───────────┘
                                         │
                    ┌────────────────────┴────────────────────┐
                    │                                         │
                    ▼                                         ▼
        ┌───────────────────┐                     ┌───────────────────┐
        │   Age < 40 Years  │                     │   Age ≥ 40 Years  │
        │   Skip Ultrasound │                     │  Requires Ultras- │
        │                   │                     │  ound Screening   │
        └─────────┬─────────┘                     └─────────┬─────────┘
                  │                                         │
                  │                                         ▼
                  │               ┌─────────────────────────────────────────┐
                  │               │         ULTRASOUND STATION              │
                  │               │  ┌───────────────────────────────────┐ │
                  │               │  │  1. Auto-assigned to next room    │ │
                  │               │  │  2. Tech performs ultrasound      │ │
                  │               │  │  3. Record findings in system     │ │
                  │               │  │  4. Mark as completed             │ │
                  │               │  │  API: POST /api/ultrasound/create │ │
                  │               │  │  API: POST /api/ultrasound/:id/   │ │
                  │               │  │        complete                   │ │
                  │               │  └───────────────────────────────────┘ │
                  │               └──────────────────┬──────────────────────┘
                  │                                  │
                  └──────────────────┬───────────────┘
                                     │
                                     ▼
┌────────────────────────────────────────────────────────────────────────────┐
│                             DOCTOR STATION                                  │
│  ┌────────────────────────────────────────────────────────────────────┐   │
│  │  1. View assigned patients in queue                                 │   │
│  │  2. View patient history & ultrasound results (if applicable)      │   │
│  │  3. Examine patient                                                 │   │
│  │  4. Options:                                                        │   │
│  │     a) Create prescription → Patient goes to PHARMACY              │   │
│  │     b) Order blood test → Patient goes to BLOOD TEST               │   │
│  │     c) Send for ultrasound → Patient goes to ULTRASOUND ★          │   │
│  │     d) Complete without treatment → Patient DISCHARGED             │   │
│  │                                                                     │   │
│  │  ★ Doctor can send ANY patient to ultrasound regardless of age     │   │
│  │    (e.g., younger patient with symptoms requiring imaging)         │   │
│  │    Patient returns to doctor queue after ultrasound completion     │   │
│  │                                                                     │   │
│  │  API: GET /api/doctor-queue                                         │   │
│  │  API: POST /api/prescription/create (RESERVES medicine stock)       │   │
│  │  API: POST /api/blood-test/order                                    │   │
│  │  API: POST /api/queue/add  ← Routes to Ultrasound OR Blood Test    │   │
│  └────────────────────────────────────────────────────────────────────┘   │
└──────────────────────────────────────┬─────────────────────────────────────┘
                                       │
         ┌─────────────────────────────┼─────────────────────────────┐
         │                             │                             │
         ▼                             │                             │
┌─────────────────────┐                │                             │
│  ULTRASOUND         │◄───────────────┘                             │
│  (Doctor-requested) │                                              │
│                     │                                              │
│ After completion,   │──────┐                                       │
│ returns to Doctor   │      │                                       │
└─────────────────────┘      │                                       │
                             │                                       │
              ┌──────────────┴─────────────┬─────────────────────────┤
              │                            │                         │
              ▼                            ▼                         ▼
┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────────┐
│   BLOOD TEST        │  │     PHARMACY        │  │     DISCHARGED      │
│   STATION           │  │     STATION         │  │                     │
│                     │  │                     │  │  Patient leaves     │
│ 1. Draw blood       │  │ 1. View pending Rx  │  │  event              │
│ 2. Run tests        │  │ 2. Verify patient   │  │                     │
│ 3. Record results   │  │ 3. Dispense meds    │  │                     │
│ 4. Return to Doctor │  │    (DEDUCTS stock)  │  │                     │
│    OR complete      │  │ 4. Print receipt    │  │                     │
│                     │  │ 5. Patient complete │  │                     │
│ API: POST /api/     │  │                     │  │                     │
│ blood-test/result   │  │ API: POST /api/     │  │                     │
│                     │  │ pharmacy/dispense   │  │                     │
└──────────┬──────────┘  └──────────┬──────────┘  └─────────────────────┘
           │                        │
           │                        ▼
           │             ┌─────────────────────┐
           │             │  PATIENT COMPLETED  │
           │             │                     │
           │             │  - Received meds    │
           │             │  - Event finished   │
           │             └─────────────────────┘
           │
           ▼
┌─────────────────────────────────────────────┐
│  RETURN TO DOCTOR (if follow-up needed)     │
│  OR                                         │
│  PATIENT COMPLETED                          │
└─────────────────────────────────────────────┘
```

---

## Authentication Flow

```
┌──────────────────────────────────────────────────────────────────────┐
│                        USER AUTHENTICATION FLOW                       │
└──────────────────────────────────────────────────────────────────────┘

┌─────────────┐     ┌─────────────┐     ┌─────────────────────────────┐
│   Browser   │────▶│  GET /      │────▶│  app.py: index()            │
│   Request   │     │             │     │  Check session['user_id']   │
└─────────────┘     └─────────────┘     └──────────────┬──────────────┘
                                                       │
                           ┌───────────────────────────┴───────────────┐
                           │                                           │
                           ▼                                           ▼
              ┌────────────────────────┐                ┌─────────────────────┐
              │  NO SESSION FOUND      │                │  SESSION EXISTS     │
              │  Redirect to /login    │                │  Redirect by role   │
              └───────────┬────────────┘                └──────────┬──────────┘
                          │                                        │
                          ▼                                        │
              ┌────────────────────────┐                           │
              │  LOGIN PAGE            │                           │
              │  templates/login.html  │                           │
              │                        │                           │
              │  ┌──────────────────┐  │                           │
              │  │ Username: [    ] │  │                           │
              │  │ Password: [    ] │  │                           │
              │  │ [ Login Button ] │  │                           │
              │  └──────────────────┘  │                           │
              └───────────┬────────────┘                           │
                          │                                        │
                          ▼                                        │
              ┌────────────────────────┐                           │
              │  POST /api/login       │                           │
              │  routes/auth.py        │                           │
              └───────────┬────────────┘                           │
                          │                                        │
                          ▼                                        │
              ┌────────────────────────┐                           │
              │  models/user.py        │                           │
              │  User.authenticate()   │                           │
              │                        │                           │
              │  • Query users table   │                           │
              │  • check_password_hash │                           │
              │  • Verify is_active    │                           │
              └───────────┬────────────┘                           │
                          │                                        │
            ┌─────────────┴─────────────┐                          │
            │                           │                          │
            ▼                           ▼                          │
┌───────────────────┐       ┌───────────────────────┐              │
│  AUTH FAILED      │       │  AUTH SUCCESS         │              │
│                   │       │                       │              │
│  Return error:    │       │  Set Flask Session:   │              │
│  "Invalid creds"  │       │  • user_id            │              │
│                   │       │  • username           │              │
│                   │       │  • role               │              │
│                   │       │  • full_name          │              │
│                   │       │  • doctor_id (if doc) │              │
└───────────────────┘       │                       │              │
                            │  Log activity         │              │
                            └───────────┬───────────┘              │
                                        │                          │
                                        ▼                          │
                            ┌───────────────────────────────────────┴──┐
                            │         ROLE-BASED REDIRECT              │
                            │                                          │
                            │  admin        ──▶  /admin/dashboard      │
                            │  receptionist ──▶  /receptionist         │
                            │  doctor       ──▶  /doctor               │
                            │  pharmacist   ──▶  /pharmacy             │
                            │  ultrasound_tech ──▶ /ultrasound         │
                            │  blood_test_tech ──▶ /blood-test         │
                            │  manager      ──▶  /admin/dashboard      │
                            └──────────────────────────────────────────┘


┌──────────────────────────────────────────────────────────────────────┐
│                      ROUTE PROTECTION                                 │
└──────────────────────────────────────────────────────────────────────┘

Each protected route uses decorators:

    @login_required           ─────▶  Checks session['user_id'] exists
                                      If not: redirect to /login

    @role_required('role1',   ─────▶  Checks session['role'] is allowed
                   'role2')           If not: return 403 Forbidden

Example:
┌─────────────────────────────────────────────────────────┐
│  @login_required                                        │
│  @role_required('doctor', 'admin')                      │
│  def doctor_page():                                     │
│      # Only doctors and admins can access this          │
│      return render_template('doctor.html')              │
└─────────────────────────────────────────────────────────┘
```

---

## Medicine Reservation System

```
┌──────────────────────────────────────────────────────────────────────────┐
│                    MEDICINE SOFT RESERVATION SYSTEM                       │
│                                                                           │
│  PURPOSE: Prevent race conditions between doctors viewing stock and       │
│           pharmacists dispensing medicines                                │
└──────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                           MEDICINE TABLE                                 │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │  medicine_id │ name      │ stock_quantity │ reserved_quantity │    │  │
│  │  ──────────────────────────────────────────────────────────────    │  │
│  │  1           │ Paracet.  │ 100            │ 20                │    │  │
│  │  2           │ Ibuprofen │ 50             │ 10                │    │  │
│  │                                                                    │  │
│  │  AVAILABLE = stock_quantity - reserved_quantity                   │  │
│  │  Paracetamol Available = 100 - 20 = 80                            │  │
│  │  Ibuprofen Available = 50 - 10 = 40                               │  │
│  └───────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘

FLOW:

  ┌─────────────────────────────────────────────────────────────────────┐
  │ STEP 1: DOCTOR VIEWS MEDICINES                                      │
  │ ─────────────────────────────────────────────────────────────────── │
  │ GET /api/medicines                                                  │
  │                                                                     │
  │ Doctor sees AVAILABLE quantity only:                                │
  │ ┌───────────────────────────────────────┐                          │
  │ │ Medicine     │ Available │            │                          │
  │ │ ────────────────────────────────────  │                          │
  │ │ Paracetamol  │ 80        │            │                          │
  │ │ Ibuprofen    │ 40        │            │                          │
  │ └───────────────────────────────────────┘                          │
  └─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
  ┌─────────────────────────────────────────────────────────────────────┐
  │ STEP 2: DOCTOR CREATES PRESCRIPTION                                 │
  │ ─────────────────────────────────────────────────────────────────── │
  │ POST /api/prescription/create                                       │
  │                                                                     │
  │ Request: {                                                          │
  │   "patient_id": 1,                                                  │
  │   "items": [                                                        │
  │     {"medicine_id": 1, "quantity": 10},  // Paracetamol             │
  │     {"medicine_id": 2, "quantity": 5}    // Ibuprofen               │
  │   ]                                                                 │
  │ }                                                                   │
  │                                                                     │
  │ SYSTEM ACTIONS:                                                     │
  │ ┌─────────────────────────────────────────────────────────────────┐│
  │ │ 1. Check available: 80 >= 10? ✓  40 >= 5? ✓                     ││
  │ │                                                                  ││
  │ │ 2. RESERVE (not deduct):                                         ││
  │ │    UPDATE medicines SET reserved_quantity = reserved_quantity +  ││
  │ │          quantity WHERE medicine_id = ?                          ││
  │ │                                                                  ││
  │ │    Paracetamol: reserved 20 + 10 = 30                           ││
  │ │    Ibuprofen:   reserved 10 + 5 = 15                            ││
  │ │                                                                  ││
  │ │ 3. INSERT prescription_items with reservation_status = 'Reserved'││
  │ │                                                                  ││
  │ │ 4. Add to pharmacy_print_queue                                   ││
  │ └─────────────────────────────────────────────────────────────────┘│
  │                                                                     │
  │ After reservation:                                                  │
  │ ┌───────────────────────────────────────────────────────────────┐  │
  │ │ medicine_id │ stock │ reserved │ AVAILABLE │                  │  │
  │ │ ──────────────────────────────────────────────────────────    │  │
  │ │ 1 (Parac.)  │ 100   │ 30       │ 70        │                  │  │
  │ │ 2 (Ibupro.) │ 50    │ 15       │ 35        │                  │  │
  │ └───────────────────────────────────────────────────────────────┘  │
  └─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
  ┌─────────────────────────────────────────────────────────────────────┐
  │ STEP 3: PHARMACIST VIEWS QUEUE                                      │
  │ ─────────────────────────────────────────────────────────────────── │
  │ GET /api/pharmacy-queue                                             │
  │ GET /api/medicines                                                  │
  │                                                                     │
  │ Pharmacist sees FULL details:                                       │
  │ ┌──────────────────────────────────────────────────────────────┐   │
  │ │ Medicine     │ Stock │ Reserved │ Available │                │   │
  │ │ ───────────────────────────────────────────────────────────  │   │
  │ │ Paracetamol  │ 100   │ 30       │ 70        │                │   │
  │ │ Ibuprofen    │ 50    │ 15       │ 35        │                │   │
  │ └──────────────────────────────────────────────────────────────┘   │
  │                                                                     │
  │ Prescriptions waiting:                                              │
  │ ┌──────────────────────────────────────────────────────────────┐   │
  │ │ Rx #1234 │ Patient: John Doe │ Items: Paracetamol (10), ... │   │
  │ └──────────────────────────────────────────────────────────────┘   │
  └─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
  ┌─────────────────────────────────────────────────────────────────────┐
  │ STEP 4: PHARMACIST DISPENSES                                        │
  │ ─────────────────────────────────────────────────────────────────── │
  │ POST /api/pharmacy/dispense/1234                                    │
  │                                                                     │
  │ SYSTEM ACTIONS:                                                     │
  │ ┌─────────────────────────────────────────────────────────────────┐│
  │ │ For each prescription_item with status = 'Reserved':             ││
  │ │                                                                  ││
  │ │ 1. DEDUCT from stock AND release reservation:                    ││
  │ │    UPDATE medicines SET                                          ││
  │ │      stock_quantity = stock_quantity - quantity,                 ││
  │ │      reserved_quantity = reserved_quantity - quantity            ││
  │ │    WHERE medicine_id = ?                                         ││
  │ │                                                                  ││
  │ │    Paracetamol: stock 100-10=90, reserved 30-10=20              ││
  │ │    Ibuprofen:   stock 50-5=45,   reserved 15-5=10               ││
  │ │                                                                  ││
  │ │ 2. UPDATE prescription_items SET reservation_status = 'Dispensed'││
  │ │                                                                  ││
  │ │ 3. UPDATE pharmacy_print_queue SET status = 'Printed'            ││
  │ │                                                                  ││
  │ │ 4. Log to medicine_stock_log                                     ││
  │ └─────────────────────────────────────────────────────────────────┘│
  │                                                                     │
  │ Final state:                                                        │
  │ ┌───────────────────────────────────────────────────────────────┐  │
  │ │ medicine_id │ stock │ reserved │ AVAILABLE │                  │  │
  │ │ ──────────────────────────────────────────────────────────    │  │
  │ │ 1 (Parac.)  │ 90    │ 20       │ 70        │                  │  │
  │ │ 2 (Ibupro.) │ 45    │ 10       │ 35        │                  │  │
  │ └───────────────────────────────────────────────────────────────┘  │
  └─────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────────┐
│                     RESERVATION EXPIRY (24 hours)                         │
│                                                                           │
│  If patient doesn't pick up prescription within 24 hours:                 │
│                                                                           │
│  MedicineReservation.expire_old_reservations(hours_old=24)                │
│                                                                           │
│  • Release reserved quantities back to available stock                    │
│  • Update prescription_items status to 'Expired'                          │
│  • Log the expiration event                                               │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## API Endpoints

### Authentication (`routes/auth.py`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/login` | Login page |
| POST | `/api/login` | Authenticate user |
| POST | `/api/logout` | Logout user |
| GET | `/api/me` | Get current user info |
| POST | `/api/change-password` | Change password |

### Patient Management (`routes/patient.py`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/register-patient` | Register new patient, auto-route by age |
| GET | `/api/patient/<id>` | Get patient details |
| GET | `/api/search-patient?q=...` | Search by name/ID/QR |
| GET | `/api/patient/<id>/history` | Get medical history |
| GET | `/api/patients/today` | All patients registered today |

### Doctor Interface (`routes/doctor.py`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/doctors` | List all active doctors |
| GET | `/api/doctor-queue` | Get doctor's patient queue |
| GET | `/api/medicines` | Get available medicines |
| GET | `/api/patient/<id>/ultrasound` | Get ultrasound results |
| POST | `/api/prescription/create` | Create prescription (reserves stock) |
| GET | `/api/prescription/<id>` | Get prescription details |
| PUT | `/api/queue/<id>/status` | Update queue status |
| POST | `/api/queue/add` | Add patient to queue |

### Ultrasound (`routes/ultrasound.py`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/ultrasound-rooms` | List ultrasound rooms |
| GET | `/api/ultrasound-queue` | Get ultrasound queue |
| POST | `/api/ultrasound/create` | Record ultrasound result |
| PUT | `/api/ultrasound/<id>` | Update result |
| POST | `/api/ultrasound/<id>/complete` | Mark done, route to doctor |

### Pharmacy (`routes/pharmacy.py`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/pharmacy-queue` | Get prescriptions waiting |
| POST | `/api/pharmacy/dispense/<id>` | Dispense (deducts stock) |

### Blood Tests (`routes/blood_test.py`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/blood-test/order` | Doctor orders blood test |
| GET | `/api/blood-test/queue` | Get blood test queue |
| POST | `/api/blood-test/result` | Record test results |

### Dashboard (`routes/dashboard.py`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/dashboard/stats` | Real-time statistics |
| GET | `/api/dashboard/report` | Generate report (JSON/CSV) |
| GET | `/api/config` | Get event configuration |
| PUT | `/api/config` | Update configuration |

### Admin (`routes/admin.py`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/users` | Get all users |
| POST | `/api/users` | Create new user |
| PUT | `/api/users/<id>` | Update user |
| DELETE | `/api/users/<id>` | Deactivate user |
| POST | `/api/medicines` | Add new medicine |
| PUT | `/api/medicines/<id>` | Update medicine stock |
| POST | `/api/qr-codes/generate` | Generate QR codes |

---

## Doctor-Initiated Routing Flow

Doctors can route patients to Ultrasound or Blood Test stations at any time, regardless of the patient's age. This allows clinical flexibility for:
- Younger patients who need imaging based on symptoms
- Follow-up ultrasounds after treatment
- Additional diagnostic tests during examination

```
┌──────────────────────────────────────────────────────────────────────────┐
│               DOCTOR-INITIATED ROUTING TO ULTRASOUND                     │
└──────────────────────────────────────────────────────────────────────────┘

  DOCTOR STATION                         ULTRASOUND STATION
  ┌─────────────────┐                    ┌─────────────────┐
  │                 │   POST /api/       │                 │
  │  Doctor decides │   queue/add        │  Tech performs  │
  │  patient needs  │ ──────────────────▶│  ultrasound     │
  │  ultrasound     │   {                │                 │
  │                 │     patient_id: 1, │                 │
  └─────────────────┘     queue_type:    └────────┬────────┘
                          "Ultrasound"            │
                        }                         │
                                                  │ POST /api/ultrasound/:id/complete
                                                  │
  ┌─────────────────┐                             │
  │                 │◀────────────────────────────┘
  │  Patient returns│   Auto-routes back to Doctor queue
  │  to Doctor      │   with ultrasound results available
  │                 │
  └─────────────────┘

  API CALL SEQUENCE:
  ─────────────────────────────────────────────────────────────────────────
  1. Doctor: POST /api/queue/add
     Body: { "patient_id": 1, "queue_type": "Ultrasound" }

     System actions:
     - Removes patient from current Doctor queue
     - Auto-assigns to next available ultrasound room
     - Adds to Ultrasound queue with status "Waiting"

  2. Ultrasound Tech: POST /api/ultrasound/create
     Body: { "patient_id": 1, "room_id": 2, "findings": "..." }

  3. Ultrasound Tech: POST /api/ultrasound/:id/complete

     System actions:
     - Marks ultrasound queue as "Completed"
     - Auto-routes patient back to Doctor queue
     - Assigns to original or next available doctor

  4. Doctor: GET /api/patient/:id/ultrasound
     - Views ultrasound results
     - Continues with examination/prescription
```

---

## Database Schema

```
┌──────────────────────────────────────────────────────────────────────────┐
│                         DATABASE RELATIONSHIPS                            │
└──────────────────────────────────────────────────────────────────────────┘

┌─────────────────┐         ┌─────────────────┐         ┌─────────────────┐
│     users       │         │     doctors     │         │    patients     │
├─────────────────┤         ├─────────────────┤         ├─────────────────┤
│ id (PK)         │◄───────▶│ id (PK)         │         │ id (PK)         │
│ username        │         │ user_id (FK)    │         │ national_id     │
│ password_hash   │         │ name            │         │ first_name      │
│ role            │         │ specialization  │         │ last_name       │
│ full_name       │         │ room_number     │         │ date_of_birth   │
│ is_active       │         │ is_active       │         │ gender          │
│ doctor_id (FK)  │─────────┘                 │         │ phone           │
│ created_at      │                           │         │ qr_code         │
└─────────────────┘                           │         │ created_at      │
        │                                     │         └────────┬────────┘
        │                                     │                  │
        ▼                                     │                  │
┌─────────────────┐                           │                  │
│  activity_log   │                           │                  │
├─────────────────┤                           │                  │
│ id (PK)         │                           │                  │
│ user_id (FK)    │                           │                  │
│ action          │                           │                  │
│ details         │                           │                  │
│ ip_address      │                           │                  │
│ timestamp       │                           │                  │
└─────────────────┘                           │                  │
                                              │                  │
┌─────────────────────────────────────────────┴──────────────────┴─────────┐
│                                                                           │
│  ┌─────────────────┐         ┌─────────────────┐         ┌─────────────┐ │
│  │  patient_queue  │         │  prescriptions  │         │  medicines  │ │
│  ├─────────────────┤         ├─────────────────┤         ├─────────────┤ │
│  │ id (PK)         │         │ id (PK)         │         │ id (PK)     │ │
│  │ patient_id (FK) │─────────│ patient_id (FK) │         │ name        │ │
│  │ queue_type      │         │ doctor_id (FK)  │────┐    │ stock_qty   │ │
│  │ queue_number    │         │ chief_complaint │    │    │ reserved_qty│ │
│  │ status          │         │ diagnosis       │    │    │ unit        │ │
│  │ doctor_id (FK)  │─────────│ notes           │    │    │ is_active   │ │
│  │ room_id (FK)    │         │ created_at      │    │    └──────┬──────┘ │
│  │ created_at      │         └────────┬────────┘    │           │        │
│  └─────────────────┘                  │             │           │        │
│           │                           │             │           │        │
│           │                           ▼             │           ▼        │
│           │              ┌────────────────────┐     │  ┌────────────────┐│
│           │              │ prescription_items │     │  │medicine_stock_ ││
│           │              ├────────────────────┤     │  │     log        ││
│           │              │ id (PK)            │     │  ├────────────────┤│
│           │              │ prescription_id(FK)│     │  │ id (PK)        ││
│           │              │ medicine_id (FK)   │─────┴──│ medicine_id(FK)││
│           │              │ quantity           │        │ change_amount  ││
│           │              │ dosage             │        │ reason         ││
│           │              │ frequency          │        │ user_id (FK)   ││
│           │              │ duration           │        │ timestamp      ││
│           │              │ reservation_status │        └────────────────┘│
│           │              │ dispensed_at       │                          │
│           │              │ dispensed_by       │                          │
│           │              └────────────────────┘                          │
│           │                                                              │
│           ▼                                                              │
│  ┌─────────────────────┐    ┌─────────────────────┐                     │
│  │  ultrasound_rooms   │    │  ultrasound_results │                     │
│  ├─────────────────────┤    ├─────────────────────┤                     │
│  │ id (PK)             │◄───│ id (PK)             │                     │
│  │ room_name           │    │ patient_id (FK)     │                     │
│  │ is_active           │    │ room_id (FK)        │                     │
│  └─────────────────────┘    │ findings            │                     │
│                             │ tech_id (FK)        │                     │
│                             │ created_at          │                     │
│                             └─────────────────────┘                     │
│                                                                          │
│  ┌─────────────────────┐    ┌─────────────────────┐                     │
│  │ blood_test_orders   │    │ blood_test_results  │                     │
│  ├─────────────────────┤    ├─────────────────────┤                     │
│  │ id (PK)             │◄───│ id (PK)             │                     │
│  │ patient_id (FK)     │    │ order_id (FK)       │                     │
│  │ doctor_id (FK)      │    │ test_type_id (FK)   │                     │
│  │ tests_ordered       │    │ result_value        │                     │
│  │ status              │    │ unit                │                     │
│  │ notes               │    │ is_abnormal         │                     │
│  │ created_at          │    │ tech_id (FK)        │                     │
│  └─────────────────────┘    │ created_at          │                     │
│                             └─────────────────────┘                     │
│                                                                          │
│  ┌─────────────────────────┐    ┌─────────────────────┐                 │
│  │  pharmacy_print_queue   │    │  event_configuration│                 │
│  ├─────────────────────────┤    ├─────────────────────┤                 │
│  │ id (PK)                 │    │ id (PK)             │                 │
│  │ prescription_id (FK)    │    │ key                 │                 │
│  │ status                  │    │ value               │                 │
│  │ created_at              │    │ updated_at          │                 │
│  │ printed_at              │    └─────────────────────┘                 │
│  └─────────────────────────┘                                            │
│                                                                          │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## User Roles & Permissions

```
┌──────────────────────────────────────────────────────────────────────────┐
│                         USER ROLES & ACCESS                               │
└──────────────────────────────────────────────────────────────────────────┘

┌─────────────────┬───────────────────────────────────────────────────────┐
│      ROLE       │                    PERMISSIONS                         │
├─────────────────┼───────────────────────────────────────────────────────┤
│                 │                                                        │
│  ADMIN          │  • Full system access                                  │
│                 │  • User management (create, update, deactivate)       │
│                 │  • Medicine inventory management                       │
│                 │  • QR code generation                                  │
│                 │  • Event configuration                                 │
│                 │  • View all dashboards and reports                     │
│                 │  Access: /admin/dashboard, /admin/*                    │
│                 │                                                        │
├─────────────────┼───────────────────────────────────────────────────────┤
│                 │                                                        │
│  RECEPTIONIST   │  • Register new patients                               │
│                 │  • Search existing patients                            │
│                 │  • View queue status                                   │
│                 │  • Scan/assign QR codes                                │
│                 │  Access: /receptionist                                 │
│                 │                                                        │
├─────────────────┼───────────────────────────────────────────────────────┤
│                 │                                                        │
│  DOCTOR         │  • View assigned patient queue                         │
│                 │  • View patient history & ultrasound results          │
│                 │  • Create prescriptions (reserves medicine)           │
│                 │  • Order blood tests                                   │
│                 │  • Route patients to other stations                   │
│                 │  • View available medicine stock                       │
│                 │  Access: /doctor                                       │
│                 │                                                        │
├─────────────────┼───────────────────────────────────────────────────────┤
│                 │                                                        │
│  PHARMACIST     │  • View pharmacy queue (pending prescriptions)        │
│                 │  • Dispense medicines (deducts stock)                 │
│                 │  • View full medicine inventory details               │
│                 │  • Print prescription receipts                         │
│                 │  Access: /pharmacy                                     │
│                 │                                                        │
├─────────────────┼───────────────────────────────────────────────────────┤
│                 │                                                        │
│  ULTRASOUND_    │  • View ultrasound queue                               │
│  TECH           │  • Record ultrasound findings                          │
│                 │  • Complete exams (routes to doctor)                  │
│                 │  • Update ultrasound results                           │
│                 │  Access: /ultrasound                                   │
│                 │                                                        │
├─────────────────┼───────────────────────────────────────────────────────┤
│                 │                                                        │
│  BLOOD_TEST_    │  • View blood test queue                               │
│  TECH           │  • Record blood test results                           │
│                 │  • Mark tests as complete                              │
│                 │  Access: /blood-test                                   │
│                 │                                                        │
├─────────────────┼───────────────────────────────────────────────────────┤
│                 │                                                        │
│  MANAGER        │  • View admin dashboard (read-only)                    │
│                 │  • View medicine inventory                             │
│                 │  • Generate reports                                    │
│                 │  • Cannot modify users or settings                     │
│                 │  Access: /admin/dashboard                              │
│                 │                                                        │
└─────────────────┴───────────────────────────────────────────────────────┘
```

---

## Complete Data Flow Example

```
SCENARIO: 65-year-old patient visits charity medical event

┌──────────────────────────────────────────────────────────────────────────┐
│ STEP 1: PATIENT REGISTRATION                                             │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  Receptionist scans national ID: "1234567890123"                        │
│                                                                          │
│  POST /api/register-patient                                              │
│  {                                                                       │
│    "national_id": "1234567890123",                                       │
│    "first_name": "John",                                                 │
│    "last_name": "Doe",                                                   │
│    "date_of_birth": "1961-05-15",  // Age = 65                          │
│    "gender": "M",                                                        │
│    "phone": "0812345678"                                                 │
│  }                                                                       │
│                                                                          │
│  SYSTEM:                                                                 │
│  1. Calculate age: 65 years                                              │
│  2. Age >= 40 threshold? YES → Route to ULTRASOUND first                │
│  3. Auto-assign to next available ultrasound room                       │
│  4. Generate QR code                                                     │
│  5. Return queue number: US-001                                          │
│                                                                          │
└──────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ STEP 2: ULTRASOUND EXAMINATION                                           │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  Ultrasound tech sees patient in queue                                   │
│                                                                          │
│  GET /api/ultrasound-queue                                               │
│  Returns: [{id: 1, patient: "John Doe", queue_number: "US-001", ...}]   │
│                                                                          │
│  Tech performs ultrasound, records findings:                             │
│                                                                          │
│  POST /api/ultrasound/create                                             │
│  {                                                                       │
│    "patient_id": 1,                                                      │
│    "room_id": 2,                                                         │
│    "findings": "Mild fatty liver. No masses or stones."                 │
│  }                                                                       │
│                                                                          │
│  POST /api/ultrasound/1/complete                                         │
│                                                                          │
│  SYSTEM:                                                                 │
│  1. Mark ultrasound queue as "Completed"                                │
│  2. Auto-route patient to doctor queue                                  │
│  3. Assign to next available doctor                                      │
│  4. Return new queue number: DR-015                                      │
│                                                                          │
└──────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ STEP 3: DOCTOR EXAMINATION                                               │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  Doctor sees patient in queue                                            │
│                                                                          │
│  GET /api/doctor-queue                                                   │
│  Returns: [{id: 2, patient: "John Doe", queue_number: "DR-015", ...}]   │
│                                                                          │
│  Doctor reviews ultrasound results:                                      │
│                                                                          │
│  GET /api/patient/1/ultrasound                                           │
│  Returns: {findings: "Mild fatty liver..."}                             │
│                                                                          │
│  Doctor checks available medicines:                                      │
│                                                                          │
│  GET /api/medicines                                                      │
│  Returns: [                                                              │
│    {id: 1, name: "Metformin", available: 500},                          │
│    {id: 2, name: "Atorvastatin", available: 300},                       │
│    ...                                                                   │
│  ]                                                                       │
│                                                                          │
│  Doctor creates prescription:                                            │
│                                                                          │
│  POST /api/prescription/create                                           │
│  {                                                                       │
│    "patient_id": 1,                                                      │
│    "chief_complaint": "Routine checkup, fatty liver on ultrasound",     │
│    "diagnosis": "Non-alcoholic fatty liver disease (NAFLD)",            │
│    "notes": "Diet modification recommended",                             │
│    "items": [                                                            │
│      {                                                                   │
│        "medicine_id": 2,                                                 │
│        "quantity": 30,                                                   │
│        "dosage": "10mg",                                                 │
│        "frequency": "Once daily",                                        │
│        "duration": "30 days"                                             │
│      }                                                                   │
│    ]                                                                     │
│  }                                                                       │
│                                                                          │
│  SYSTEM:                                                                 │
│  1. Check Atorvastatin available: 300 >= 30? YES                        │
│  2. RESERVE 30 units (reserved_qty: 0 → 30)                             │
│  3. Create prescription record                                           │
│  4. Add to pharmacy_print_queue                                          │
│  5. Route patient to pharmacy                                            │
│  6. Return prescription ID: 1001                                         │
│                                                                          │
└──────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ STEP 4: PHARMACY DISPENSING                                              │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  Pharmacist sees prescription in queue                                   │
│                                                                          │
│  GET /api/pharmacy-queue                                                 │
│  Returns: [{                                                             │
│    prescription_id: 1001,                                                │
│    patient: "John Doe",                                                  │
│    items: [{name: "Atorvastatin", qty: 30, ...}]                        │
│  }]                                                                      │
│                                                                          │
│  Patient arrives with QR code, pharmacist dispenses:                    │
│                                                                          │
│  POST /api/pharmacy/dispense/1001                                        │
│                                                                          │
│  SYSTEM:                                                                 │
│  1. For Atorvastatin:                                                    │
│     - stock_quantity: 300 → 270 (deduct 30)                             │
│     - reserved_quantity: 30 → 0 (release reservation)                   │
│  2. Update prescription_items status: "Reserved" → "Dispensed"          │
│  3. Update pharmacy_print_queue status: "Printed"                       │
│  4. Log to medicine_stock_log                                            │
│  5. Return success                                                       │
│                                                                          │
│  ✓ PATIENT COMPLETED - Received medicines, leaves event                 │
│                                                                          │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## Technology Stack Summary

| Layer | Technology |
|-------|------------|
| **Backend** | Python 3.11+, Flask 3.0.0 |
| **Database** | PostgreSQL 15+ |
| **DB Driver** | psycopg2 |
| **Frontend** | HTML5, CSS3, JavaScript (Vanilla) |
| **Templates** | Jinja2 |
| **PDF Generation** | ReportLab |
| **QR Codes** | qrcode + Pillow |
| **Server** | Gunicorn (production), Flask dev server (development) |

---

*Document generated: February 2026*
*System Version: 1.0*
