# Charity Medical System - Database Diagram & Relationships

## Table of Contents

1. [Full Diagram](#full-diagram)
2. [Table Summary](#table-summary)
3. [Relationship Examples](#relationship-examples)
   - [Organization → Event](#1-organization--event)
   - [Master Patient → Patient (Multi-Event)](#2-master-patient--patient-multi-event)
   - [Patient Registration Flow](#3-patient-registration-flow)
   - [Patient Queue System](#4-patient-queue-system)
   - [Doctor Consultation & Prescription](#5-doctor-consultation--prescription)
   - [Medicine Reservation & Dispensing](#6-medicine-reservation--dispensing)
   - [Blood Test Flow](#7-blood-test-flow)
   - [Event Junction Tables](#8-event-junction-tables)
   - [Auth & Audit Trail](#9-auth--audit-trail)

---

## Full Diagram

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                            ORGANIZATION LAYER                                │
│                                                                              │
│  ┌──────────────────────┐         ┌──────────────────────────┐               │
│  │   organizations      │────1:N──│   org_medicines           │──N:1──┐      │
│  │──────────────────────│         │──────────────────────────│       │      │
│  │ org_id (PK)          │         │ org_id (FK)              │       │      │
│  │ org_name             │         │ medicine_id (FK) ────────│───────┤      │
│  │ contact_person       │         │ stock_quantity            │       │      │
│  │ contact_email        │         │ reserved_quantity         │       │      │
│  └──────┬───────────────┘         └──────────────────────────┘       │      │
│         │                                                            │      │
│         │1:N                                                         │      │
│         ▼                                                            │      │
│  ┌──────────────────────────┐                                        │      │
│  │  event_configuration     │                                        │      │
│  │──────────────────────────│                                        │      │
│  │ config_id (PK)           │                                        │      │
│  │ org_id (FK)              │                                        │      │
│  │ event_name, event_date   │                                        │      │
│  │ status, is_active        │                                        │      │
│  └──────┬───────────────────┘                                        │      │
│         │                                                            │      │
│         │ 1:N (event_id FK on many tables)                           │      │
└─────────┼────────────────────────────────────────────────────────────┼──────┘
          │                                                            │
          ▼                                                            │
┌──────────────────────────────────────────────────────────────────────────────┐
│                    EVENT JUNCTION TABLES (Many-to-Many)                       │
│                                                                              │
│  ┌──────────────────────┐  ┌──────────────────────┐  ┌─────────────────────┐ │
│  │  event_doctors       │  │  event_medicines     │  │event_ultrasound_rooms│ │
│  │──────────────────────│  │──────────────────────│  │─────────────────────│ │
│  │ event_id (FK)        │  │ event_id (FK)        │  │ event_id (FK)       │ │
│  │ doctor_id (FK)───┐   │  │ medicine_id (FK)─────│──│ room_id (FK)───┐    │ │
│  └──────────────────┼───┘  │ stock_quantity       │  │ assigned_doctor_id  │ │
│                     │      │ reserved_quantity    │  │ assigned_staff_id   │ │
│                     │      └──────────────────────┘  └────────────────┼────┘ │
│                     │                                                │     │
│  ┌──────────────────┼───┐  ┌──────────────────────┐                  │     │
│  │ event_doctor_tables  │  │  event_users         │                  │     │
│  │──────────────────────│  │──────────────────────│                  │     │
│  │ event_id (FK)        │  │ event_id (FK)        │                  │     │
│  │ table_id (FK)────┐   │  │ user_id (FK)─────┐   │                  │     │
│  │ assigned_doctor_id│   │  │ role_at_event    │   │                  │     │
│  └──────────────────┼───┘  └──────────────────┼───┘                  │     │
│                     │                         │                      │     │
└─────────────────────┼─────────────────────────┼──────────────────────┼─────┘
                      │                         │                      │
          ┌───────────┘                         │                      │
          ▼                                     ▼                      ▼
┌──────────────────────┐    ┌──────────────────────┐  ┌──────────────────────┐
│     doctors          │    │      users            │  │  ultrasound_rooms    │
│──────────────────────│    │──────────────────────│  │──────────────────────│
│ doctor_id (PK)       │    │ user_id (PK)          │  │ room_id (PK)         │
│ doctor_name          │    │ username               │  │ room_number          │
│ specialty            │    │ password_hash          │  │ location             │
│ user_id (FK)─────────│───▶│ full_name, role        │  │ is_active            │
│ is_active            │    │ org_id (FK)            │  └──────────────────────┘
└───────┬──────────────┘    └──────────┬───────────┘
        │                              │
        ▼                              ▼
┌──────────────────────┐    ┌──────────────────────┐
│   doctor_tables      │    │    activity_log      │
│──────────────────────│    │──────────────────────│
│ table_id (PK)        │    │ log_id (PK)          │
│ table_number         │    │ user_id (FK)          │
│ assigned_doctor_id   │    │ event_id (FK)         │
│ is_active            │    │ action, entity_type   │
└──────────────────────┘    └──────────────────────┘

┌──────────────────────────────────────────────────────────────────────────────┐
│                              PATIENT FLOW                                    │
│                                                                              │
│  ┌──────────────────────┐      ┌──────────────────────┐                      │
│  │  master_patients     │──1:N─│      patients         │                      │
│  │──────────────────────│      │──────────────────────│                      │
│  │ master_patient_id(PK)│      │ patient_id (PK)       │                      │
│  │ national_id (UNIQUE) │      │ master_patient_id(FK) │                      │
│  │ first_name, last_name│      │ event_id (FK)          │                      │
│  │ date_of_birth, gender│      │ national_id            │                      │
│  └──────────────────────┘      │ qr_code_data          │                      │
│                                │ current_status         │                      │
│                                └───────┬──────────────┘                      │
│                                        │                                      │
│                    ┌───────────┬────────┼────────┬──────────────┐             │
│                    │           │        │        │              │             │
│                    ▼           ▼        ▼        ▼              ▼             │
│  ┌────────────────────┐ ┌──────────┐ ┌───────────────┐ ┌─────────────────┐   │
│  │   patient_queue    │ │ultrasound│ │ prescriptions │ │blood_test_orders│   │
│  │────────────────────│ │_results  │ │───────────────│ │─────────────────│   │
│  │ queue_id (PK)      │ │──────────│ │prescription_id│ │ order_id (PK)   │   │
│  │ patient_id (FK)    │ │result_id │ │patient_id(FK) │ │ patient_id (FK) │   │
│  │ event_id (FK)      │ │patient_id│ │doctor_id(FK)  │ │ doctor_id (FK)  │   │
│  │ queue_type         │ │room_id   │ │event_id (FK)  │ │ event_id (FK)   │   │
│  │ assigned_doctor_id │ │event_id  │ │created_by_    │ │ test_types      │   │
│  │ assigned_room_id   │ │findings  │ │  user_id(FK)  │ │ status          │   │
│  │ assigned_table_id  │ │          │ │diagnosis      │ └────────┬────────┘   │
│  │ status             │ │          │ └───────┬───────┘          │            │
│  └────────────────────┘ └──────────┘         │                  ▼            │
│                                              │     ┌─────────────────────┐   │
│                                              │     │ blood_test_results  │   │
│                                              │     │─────────────────────│   │
│                                              │     │ result_id (PK)      │   │
│                                              │     │ order_id (FK)       │   │
│                                              │     │ patient_id (FK)     │   │
│                                              │     │ test_type, value    │   │
│                                              │     └─────────────────────┘   │
│                                              │                               │
└──────────────────────────────────────────────┼───────────────────────────────┘
                                               │
┌──────────────────────────────────────────────┼───────────────────────────────┐
│                      PHARMACY / MEDICINE     │                               │
│                                              ▼                               │
│              ┌───────────────────────────────────────────┐                    │
│              │         prescription_items                │                    │
│              │───────────────────────────────────────────│                    │
│              │ item_id (PK)                              │                    │
│              │ prescription_id (FK)                      │                    │
│              │ medicine_id (FK) ──────────────┐          │                    │
│              │ quantity, dosage, frequency     │          │                    │
│              │ reservation_status              │          │                    │
│              └─────────────────────────────────┼─────────┘                    │
│                                                │                              │
│                                                ▼                              │
│  ┌──────────────────────────┐     ┌──────────────────────┐                    │
│  │  pharmacy_print_queue    │     │     medicines         │                    │
│  │──────────────────────────│     │──────────────────────│                    │
│  │ queue_id (PK)            │     │ medicine_id (PK)      │                    │
│  │ prescription_id (FK)     │     │ medicine_name          │                    │
│  │ event_id (FK)            │     │ stock_quantity         │                    │
│  │ status                   │     │ reserved_quantity      │                    │
│  └──────────────────────────┘     │ version                │                    │
│                                   └──────────┬─────────────┘                    │
│                                              │                              │
│                                              ▼                              │
│                               ┌──────────────────────────┐                   │
│                               │   medicine_stock_log     │                   │
│                               │──────────────────────────│                   │
│                               │ medicine_id (FK)          │                   │
│                               │ prescription_id (FK)      │                   │
│                               │ user_id (FK)              │                   │
│                               │ event_id (FK)             │                   │
│                               │ org_id (FK)               │                   │
│                               │ change_amount             │                   │
│                               │ previous/new_quantity     │                   │
│                               └──────────────────────────┘                   │
│                                                                              │
│  ┌──────────────────────┐     ┌──────────────────────┐                       │
│  │  blood_test_types    │     │  qr_code_inventory   │                       │
│  │──────────────────────│     │──────────────────────│                       │
│  │ test_type_id (PK)    │     │ qr_id (PK)           │                       │
│  │ category, test_name  │     │ qr_code_data          │                       │
│  │ unit, reference_range│     │ assigned_to_patient_id│                       │
│  │ (standalone ref data)│     │ generated_by (FK user)│                       │
│  └──────────────────────┘     └──────────────────────┘                       │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## Table Summary

| # | Table | Domain | Description |
|---|-------|--------|-------------|
| 1 | `organizations` | Org | Charity organizations that run events |
| 2 | `org_medicines` | Org | An org's persistent medicine cabinet |
| 3 | `event_configuration` | Event | A single medical screening event |
| 4 | `event_doctors` | Event Junction | Which doctors work at which event |
| 5 | `event_medicines` | Event Junction | Per-event medicine stock snapshot |
| 6 | `event_ultrasound_rooms` | Event Junction | Which rooms are used at which event |
| 7 | `event_doctor_tables` | Event Junction | Which tables are used at which event |
| 8 | `event_users` | Event Junction | Which staff work at which event |
| 9 | `users` | Auth | System users (login accounts) |
| 10 | `activity_log` | Audit | Who did what and when |
| 11 | `qr_code_inventory` | Auth | Pre-generated QR codes for patients |
| 12 | `master_patients` | Patient | Global patient registry (across events) |
| 13 | `patients` | Patient | Per-event patient registration |
| 14 | `patient_queue` | Patient Flow | Tracks patient position in queues |
| 15 | `doctors` | Clinical | Doctor profiles |
| 16 | `doctor_tables` | Clinical | Physical tables where doctors sit |
| 17 | `ultrasound_rooms` | Clinical | Physical ultrasound rooms |
| 18 | `ultrasound_results` | Clinical | Ultrasound scan findings |
| 19 | `prescriptions` | Clinical | Doctor's prescription for a patient |
| 20 | `prescription_items` | Pharmacy | Individual medicines in a prescription |
| 21 | `medicines` | Pharmacy | Medicine catalog with stock levels |
| 22 | `pharmacy_print_queue` | Pharmacy | Queue for printing prescriptions |
| 23 | `medicine_stock_log` | Pharmacy | Audit trail of all stock changes |
| 24 | `blood_test_orders` | Blood Test | Doctor's request for blood tests |
| 25 | `blood_test_results` | Blood Test | Individual test results |
| 26 | `blood_test_types` | Blood Test | Reference data (standalone, no FKs) |

---

## Relationship Examples

### 1. Organization → Event

**Relationship:** `organizations` 1:N `event_configuration`

An organization can run many events, but each event belongs to one organization.

```
organizations                          event_configuration
┌────────┬──────────────────┐          ┌───────────┬─────────────────────┬────────┐
│ org_id │ org_name         │          │ config_id │ event_name          │ org_id │
├────────┼──────────────────┤          ├───────────┼─────────────────────┼────────┤
│   1    │ Hearts of Gold   │──┐       │     1     │ Spring Screening    │   1    │ ◄── belongs to org 1
│   2    │ Helping Hands    │  │       │     2     │ Summer Screening    │   1    │ ◄── also org 1
└────────┴──────────────────┘  │       │     3     │ Downtown Clinic     │   2    │ ◄── belongs to org 2
                               │       └───────────┴─────────────────────┴────────┘
                               │                                           │
                               └───── org_id = 1 connects to events 1 & 2 ┘
```

**In plain English:** "Hearts of Gold" organized both the "Spring Screening" and "Summer Screening" events. "Helping Hands" organized the "Downtown Clinic" event.

---

### 2. Master Patient → Patient (Multi-Event)

**Relationship:** `master_patients` 1:N `patients`

A person exists once in `master_patients` (identified by national ID), but can have multiple rows in `patients` — one for each event they attend.

```
master_patients                           patients
┌──────────┬─────────────┬───────────┐    ┌────────────┬──────────┬──────────┬──────────────────┐
│ master_  │ national_id │ name      │    │ patient_id │ event_id │ master_  │ current_status   │
│ patient_ │             │           │    │            │          │ patient_ │                  │
│ id       │             │           │    │            │          │ id       │                  │
├──────────┼─────────────┼───────────┤    ├────────────┼──────────┼──────────┼──────────────────┤
│    1     │ 079ABC123   │ Nguyen An │──┐ │     1      │    1     │    1     │ Completed        │ ◄── Event 1
│    2     │ 052XYZ789   │ Tran Binh │  │ │     2      │    1     │    2     │ With Doctor      │
└──────────┴─────────────┴───────────┘  │ │     3      │    2     │    1     │ In Ultrasound    │ ◄── Event 2
                                        │ └────────────┴──────────┴──────────┴──────────────────┘
                                        │                                      │
                                        └── Same person (master_patient_id=1) ─┘
                                            attended Event 1 AND Event 2
```

**In plain English:** Nguyen An (national ID `079ABC123`) attended both the Spring Screening (event 1) and Summer Screening (event 2). They have ONE master record but TWO patient records. Each patient record tracks their progress independently at each event.

---

### 3. Patient Registration Flow

**Relationship:** `qr_code_inventory` → `patients`

When a patient registers, a pre-generated QR code is assigned to them.

```
Step 1: QR codes are pre-generated
┌───────┬──────────────┬───────────┬────────────────────────┐
│ qr_id │ qr_code_data │ status    │ assigned_to_patient_id │
├───────┼──────────────┼───────────┼────────────────────────┤
│   1   │ QR-0001      │ Available │ NULL                   │  ◄── not assigned yet
│   2   │ QR-0002      │ Available │ NULL                   │
│   3   │ QR-0003      │ Available │ NULL                   │
└───────┴──────────────┴───────────┴────────────────────────┘

Step 2: Patient registers → QR code is assigned
┌───────┬──────────────┬───────────┬────────────────────────┐
│ qr_id │ qr_code_data │ status    │ assigned_to_patient_id │
├───────┼──────────────┼───────────┼────────────────────────┤
│   1   │ QR-0001      │ Assigned  │ 1                      │  ◄── assigned to patient 1
│   2   │ QR-0002      │ Available │ NULL                   │
│   3   │ QR-0003      │ Available │ NULL                   │
└───────┴──────────────┴───────────┴────────────────────────┘

patients
┌────────────┬──────────────┬──────────┬────────────────┐
│ patient_id │ qr_code_data │ event_id │ current_status │
├────────────┼──────────────┼──────────┼────────────────┤
│     1      │ QR-0001      │    1     │ Registered     │  ◄── just registered
└────────────┴──────────────┴──────────┴────────────────┘
```

---

### 4. Patient Queue System

**Relationship:** `patient_queue` → `patients`, `doctors`, `ultrasound_rooms`, `doctor_tables`

The queue table tracks where each patient is in the flow. It connects to the resource they're assigned to.

```
patients                    patient_queue
┌────────────┬─────────┐    ┌──────────┬────────────┬────────────┬───────────┬──────────┬──────────┬───────────┐
│ patient_id │ name    │    │ queue_id │ patient_id │ queue_type │ doctor_id │ room_id  │ table_id │ status    │
├────────────┼─────────┤    ├──────────┼────────────┼────────────┼───────────┼──────────┼──────────┼───────────┤
│     1      │ An      │───▶│    1     │     1      │ Ultrasound │ NULL      │    2     │ NULL     │ Waiting   │
│     2      │ Binh    │───▶│    2     │     2      │ Doctor     │    3      │ NULL     │    1     │ In Progr. │
│     3      │ Chi     │───▶│    3     │     3      │ Doctor     │ NULL      │ NULL     │ NULL     │ Waiting   │
└────────────┴─────────┘    └──────────┴────────────┴────────────┴───────────┴──────────┴──────────┴───────────┘
                                                                      │          │         │
                                                     ┌────────────────┘          │         │
                                                     ▼                           ▼         ▼
                                              doctors                  ultrasound   doctor_tables
                                              ┌───────────┬──────┐    _rooms       ┌──────────┬─────┐
                                              │ doctor_id │ name │    ┌───────┐     │ table_id │ num │
                                              ├───────────┼──────┤    │   2   │     ├──────────┼─────┤
                                              │     3     │ Dr.T │    └───────┘     │    1     │ T1  │
                                              └───────────┴──────┘                  └──────────┴─────┘
```

**In plain English:**
- **An** is waiting in the Ultrasound queue, assigned to Room 2
- **Binh** is currently with Doctor 3 at Table 1 (In Progress)
- **Chi** is waiting in the Doctor queue, not yet assigned to anyone

---

### 5. Doctor Consultation & Prescription

**Relationship:** `prescriptions` → `patients` + `doctors`, then `prescriptions` 1:N `prescription_items` N:1 `medicines`

This is a **many-to-many through a junction table** pattern. A prescription can have many medicines, and a medicine can appear in many prescriptions. The `prescription_items` table connects them.

```
doctors              prescriptions                    prescription_items              medicines
┌──────┬──────┐      ┌─────────┬─────────┬─────────┐  ┌─────────┬─────────┬─────┬──────┐  ┌─────────┬──────────────┬───────┐
│ d_id │ name │      │ rx_id   │ pat_id  │ doc_id  │  │ item_id │ rx_id   │m_id │ qty  │  │ med_id  │ name         │ stock │
├──────┼──────┤      ├─────────┼─────────┼─────────┤  ├─────────┼─────────┼─────┼──────┤  ├─────────┼──────────────┼───────┤
│  3   │ Dr.T │──┐   │   101   │    2    │    3    │  │    1    │   101   │  5  │  20  │──│    5    │ Paracetamol  │  500  │
└──────┴──────┘  │   │         │         │         │  │    2    │   101   │  8  │  10  │──│    8    │ Amoxicillin  │  200  │
                 │   └─────────┴─────────┴─────────┘  └─────────┴─────────┴─────┴──────┘  └─────────┴──────────────┴───────┘
                 │        │         │
                 │        │         └──── patient_id = 2 (Binh)
                 │        └──── prescription 101
                 └──── doctor_id = 3 (Dr. T wrote this)

Reading this: "Dr. T wrote prescription #101 for patient Binh.
              It contains 20x Paracetamol and 10x Amoxicillin."
```

---

### 6. Medicine Reservation & Dispensing

**Relationship:** `prescription_items.reservation_status` tracks the lifecycle

This shows how stock flows when a doctor prescribes and a pharmacist dispenses:

```
STEP 1: Doctor prescribes → stock is RESERVED (not deducted yet)
┌──────────────────────────────────────────────────────────────────┐
│ medicines          │ stock_quantity: 500 │ reserved_quantity: 20 │  ◄── 20 reserved
│ (Paracetamol)      │ available: 480      │                       │      for Binh
├──────────────────────────────────────────────────────────────────┤
│ prescription_items │ item_id: 1  │ qty: 20  │ status: Reserved   │
└──────────────────────────────────────────────────────────────────┘

STEP 2: Pharmacist dispenses → stock is DEDUCTED, reservation released
┌──────────────────────────────────────────────────────────────────┐
│ medicines          │ stock_quantity: 480 │ reserved_quantity: 0  │  ◄── stock reduced
│ (Paracetamol)      │ available: 480      │                       │      reservation cleared
├──────────────────────────────────────────────────────────────────┤
│ prescription_items │ item_id: 1  │ qty: 20  │ status: Dispensed  │  ◄── status changed
├──────────────────────────────────────────────────────────────────┤
│ medicine_stock_log │ change: -20 │ prev: 500 │ new: 480          │  ◄── audit trail
│                    │ reason: "Dispensed for prescription #101"    │
│                    │ performed_by: "pharmacist_jane"              │
└──────────────────────────────────────────────────────────────────┘

Also, a print job is created:
┌──────────────────────────────────────────────────────────────────┐
│ pharmacy_print_queue │ prescription_id: 101 │ status: Pending    │
└──────────────────────────────────────────────────────────────────┘
```

---

### 7. Blood Test Flow

**Relationship:** `blood_test_orders` 1:N `blood_test_results`, both link to `patients`

```
Doctor orders a blood test:

blood_test_orders
┌──────────┬────────────┬───────────┬────────────────────────────────┬──────────┐
│ order_id │ patient_id │ doctor_id │ test_types                     │ status   │
├──────────┼────────────┼───────────┼────────────────────────────────┼──────────┤
│    50    │     2      │     3     │ ["CBC", "Lipid Panel"]         │ Completed│
└──────────┴────────────┴───────────┴────────────────────────────────┴──────────┘
      │
      │ One order → many results
      ▼
blood_test_results
┌───────────┬──────────┬────────────┬───────────┬────────────┬───────┬────────────┬────────────┐
│ result_id │ order_id │ patient_id │ test_type │ test_name  │ value │ unit       │ is_abnormal│
├───────────┼──────────┼────────────┼───────────┼────────────┼───────┼────────────┼────────────┤
│     1     │    50    │     2      │ CBC       │ Hemoglobin │ 14.2  │ g/dL       │ false      │
│     2     │    50    │     2      │ CBC       │ WBC Count  │ 12.5  │ 10^9/L     │ true       │ ◄── abnormal!
│     3     │    50    │     2      │ Lipid     │ Cholesterol│ 180   │ mg/dL      │ false      │
│     4     │    50    │     2      │ Lipid     │ LDL        │ 130   │ mg/dL      │ true       │ ◄── abnormal!
└───────────┴──────────┴────────────┴───────────┴────────────┴───────┴────────────┴────────────┘

Reference data (standalone, no FK to other tables):

blood_test_types
┌──────────────┬──────────┬──────────────┬───────────────────┐
│ category     │ test_name│ unit         │ reference_range   │
├──────────────┼──────────┼──────────────┼───────────────────┤
│ CBC          │ WBC Count│ 10^9/L       │ 4.5-11.0          │  ◄── Binh's 12.5 is above this!
│ Lipid Panel  │ LDL      │ mg/dL        │ <100              │  ◄── Binh's 130 is above this!
└──────────────┴──────────┴──────────────┴───────────────────┘
```

**In plain English:** Dr. T ordered CBC and Lipid Panel blood tests for Binh. The lab ran 4 individual tests. Two came back abnormal: WBC was 12.5 (normal is 4.5-11.0) and LDL was 130 (should be <100).

---

### 8. Event Junction Tables

**Relationship:** Many-to-Many between `event_configuration` and resources

These 5 tables let you assign different resources to different events. Think of it as "who/what is working at this event?"

```
Event 1: "Spring Screening"              Event 2: "Summer Screening"
┌─────────────────────────────┐           ┌─────────────────────────────┐
│ event_doctors               │           │ event_doctors               │
│  doctor 1 (Dr. A) ✓        │           │  doctor 1 (Dr. A) ✓        │
│  doctor 3 (Dr. T) ✓        │           │  doctor 2 (Dr. B) ✓        │  ◄── different doctors!
│                             │           │                             │
│ event_medicines             │           │ event_medicines             │
│  Paracetamol: stock 500     │           │  Paracetamol: stock 300     │  ◄── separate stock!
│  Amoxicillin: stock 200     │           │  Ibuprofen:   stock 150     │
│                             │           │                             │
│ event_ultrasound_rooms      │           │ event_ultrasound_rooms      │
│  Room 1: Dr. A + Staff Sue  │           │  Room 1: Dr. A + Staff Tom  │  ◄── different staff!
│  Room 2: (unassigned)       │           │                             │
│                             │           │                             │
│ event_doctor_tables         │           │ event_doctor_tables         │
│  Table 1: Dr. T             │           │  Table 1: Dr. B             │
│  Table 2: (unassigned)      │           │  Table 2: Dr. A             │
│                             │           │                             │
│ event_users                 │           │ event_users                 │
│  admin (admin)              │           │  admin (admin)              │
│  jane (pharmacist)          │           │  bob (pharmacist)           │  ◄── different pharmacist!
│  sue (ultrasound_tech)      │           │  tom (ultrasound_tech)      │
└─────────────────────────────┘           └─────────────────────────────┘
```

**In plain English:** Each event has its own medicine stock, its own team of doctors, its own staff assignments. This means Event 1's Paracetamol stock (500) is completely independent from Event 2's Paracetamol stock (300). Dr. T only works at Event 1, Dr. B only works at Event 2, while Dr. A works at both.

---

### 9. Auth & Audit Trail

**Relationship:** `users` → `activity_log`, `users` ↔ `doctors`

```
users                                              activity_log
┌─────────┬──────────┬─────────────┬───────────┐    ┌────────┬─────────┬────────────────────┬──────────────────────────┐
│ user_id │ username │ role        │ org_id    │    │ log_id │ user_id │ action             │ details                  │
├─────────┼──────────┼─────────────┼───────────┤    ├────────┼─────────┼────────────────────┼──────────────────────────┤
│    1    │ admin    │ admin       │ NULL      │    │   1    │    1    │ login              │ Admin logged in          │
│    2    │ dr_t     │ doctor      │ NULL      │───▶│   2    │    2    │ create_prescription│ Rx #101 for patient #2   │
│    3    │ jane     │ pharmacist  │ NULL      │    │   3    │    3    │ dispense_medicine  │ Dispensed 20x Paracetamol│
│    4    │ mgr_bob  │ org_manager │ 1         │    │   4    │    2    │ order_blood_test   │ CBC + Lipid for pat #2   │
└─────────┴──────────┴─────────────┴───────────┘    └────────┴─────────┴────────────────────┴──────────────────────────┘
     │
     │ user_id links a doctor's login to their doctor profile
     ▼
doctors
┌───────────┬──────────┬─────────┐
│ doctor_id │ name     │ user_id │
├───────────┼──────────┼─────────┤
│     3     │ Dr. T    │    2    │  ◄── dr_t user account links to Dr. T's doctor record
└───────────┴──────────┴─────────┘
```

**In plain English:** The `users` table handles authentication (login). When a user who is a doctor logs in, their `user_id` links to the `doctors` table so the system knows which doctor profile they own. Every action (prescribing, dispensing, logging in) gets recorded in `activity_log` with the `user_id` of who did it — this is the audit trail.

---

## Complete Patient Journey (All Tables Together)

Here's how ALL the tables connect during a single patient visit:

```
1. REGISTER    ──▶  master_patients (create/find) → patients (new row) → qr_code_inventory (assign QR)
                     │
2. QUEUE       ──▶  patient_queue (queue_type = 'Ultrasound', status = 'Waiting')
                     │
3. ULTRASOUND  ──▶  patient_queue (status → 'In Progress', assigned room_id)
                     │
                     └──▶ ultrasound_results (findings saved)
                     │
4. QUEUE       ──▶  patient_queue (new row: queue_type = 'Doctor', status = 'Waiting')
                     │
5. DOCTOR      ──▶  patient_queue (status → 'In Progress', assigned doctor_id + table_id)
                     │
                     ├──▶ prescriptions (diagnosis, notes)
                     │       └──▶ prescription_items (medicine + qty, status = 'Reserved')
                     │               └──▶ medicines (reserved_quantity increases)
                     │
                     └──▶ blood_test_orders (if needed)
                            └──▶ blood_test_results (lab fills these in)
                     │
6. PHARMACY    ──▶  pharmacy_print_queue (Pending → Printed)
                     │
                     └──▶ prescription_items (status → 'Dispensed')
                            └──▶ medicines (stock_quantity decreases, reserved_quantity decreases)
                                   └──▶ medicine_stock_log (audit trail entry)
                     │
7. COMPLETED   ──▶  patients.current_status = 'Completed'
```
