# Doctor Interface - Complete Workflow Guide

## What's New

The doctor interface now has **three action buttons** when viewing a patient:

1. **Send to Blood Test** - Order blood tests for the patient
2. **Send to Ultrasound** - Send patient for ultrasound examination
3. **Give Prescription** - Create and send prescription to pharmacy

Plus automatic display of:
- **Blood Test Results** - Shows all blood test results in organized tables
- **Ultrasound Results** - Shows ultrasound findings (already existed)

---

## Complete Workflow

### Step 1: Login as Doctor

**Option A - Login as existing doctor:**
- Username: `dr_sarah`
- Password: `doctor123`

**Option B - Login as another doctor:**
- Username: `dr_michael` or `dr_emily`
- Password: `doctor123`

**What you'll see:**
- Only your own patients in the queue
- Patient queue on the left
- Patient details and actions on the right

---

### Step 2: Select a Patient

1. Click on any patient in the queue
2. Patient details appear in the right panel
3. Patient status changes to "In Progress"
4. Three action buttons appear:
   - **Send to Blood Test**
   - **Send to Ultrasound**
   - **Give Prescription**

---

### Step 3: Send Patient for Blood Test

**When to use:** Patient needs blood work before diagnosis

**Steps:**
1. Click **"Send to Blood Test"** button
2. A prompt appears asking which tests to order
3. Enter test types (comma-separated):
   - `CBC, Metabolic Panel` (most common)
   - `Lipid Panel, Liver Function`
   - `Thyroid Function`
   - Or any combination

**Example input:**
```
CBC, Metabolic Panel
```

4. Click OK
5. **Result:** Patient removed from doctor queue and added to blood test queue
6. Blood test technician will now see this patient

**Available Test Categories:**
- **CBC** - Complete Blood Count (WBC, RBC, Hemoglobin, Hematocrit, Platelet Count)
- **Metabolic Panel** - Glucose, BUN, Creatinine, Sodium, Potassium
- **Lipid Panel** - Total Cholesterol, LDL, HDL, Triglycerides
- **Liver Function** - ALT, AST, Bilirubin Total
- **Thyroid Function** - TSH, T4 Free

---

### Step 4: Blood Test Technician Enters Results

**Switch to blood test technician:**
1. Logout from doctor account
2. Login as blood_test_tech / bloodtest123
3. See patient in Blood Test Queue
4. Click on patient
5. Enter test results for all ordered tests
6. Click "Save All Results"
7. **Patient automatically returns to doctor queue**

---

### Step 5: Doctor Reviews Blood Test Results

**Back to doctor account:**
1. Logout from blood_test_tech
2. Login as dr_sarah (or whichever doctor ordered the test)
3. Patient is back in your queue
4. Click on the patient
5. **Blood Test Results card appears automatically!**

**What you'll see:**
- Results organized by test category (CBC, Metabolic Panel, etc.)
- Each result shows:
  - Test name
  - Result value with unit
  - Reference range
  - Status badge (Normal/Abnormal)
- Abnormal results highlighted in yellow
- Timestamp of when tests were performed

**Example display:**
```
Blood Test Results
─────────────────────────────────────────────────────
CBC
Test                    Result          Reference       Status
White Blood Cell Count  7.5 10^9/L      4.0-11.0       ✓ Normal
Red Blood Cell Count    4.8 10^12/L     4.5-5.5        ✓ Normal
Hemoglobin             14.2 g/dL        13.5-17.5      ✓ Normal

Metabolic Panel
Test                    Result          Reference       Status
Glucose                 95 mg/dL        70-100         ✓ Normal
Blood Urea Nitrogen     18 mg/dL        7-20           ✓ Normal
```

---

### Step 6: Send to Ultrasound (If Needed)

**When to use:** Patient needs ultrasound examination

**Steps:**
1. Click **"Send to Ultrasound"** button
2. **Result:** Patient removed from doctor queue and added to ultrasound queue
3. Ultrasound technician will now see this patient

**Ultrasound Workflow:**
1. Logout, login as ultrasound_tech / ultrasound123
2. Perform ultrasound and enter findings
3. Patient returns to doctor queue
4. Doctor sees ultrasound results automatically

---

### Step 7: Give Prescription

**When to use:** Ready to prescribe medication (after reviewing test results)

**Steps:**
1. Click **"Give Prescription"** button
2. Prescription form appears below
3. Fill in:
   - Chief Complaint (patient's main symptoms)
   - Diagnosis (your medical diagnosis)
   - Notes (optional instructions)
4. Add medicines:
   - Select medicine from dropdown
   - Enter quantity, dosage, frequency, duration
   - Click "Add to Prescription"
   - Repeat for multiple medicines
5. Click **"Submit Prescription"**
6. **Result:** Prescription sent to pharmacy, patient removed from queue

---

## Complete End-to-End Example

### Scenario: Patient with suspected infection

1. **Receptionist** registers patient → Patient added to doctor queue

2. **Doctor (dr_sarah)** sees patient:
   - Clicks on patient
   - Suspects infection, needs blood work
   - Clicks **"Send to Blood Test"**
   - Enters: `CBC, Metabolic Panel`
   - Patient sent to blood test lab

3. **Blood Test Technician:**
   - Sees patient in queue
   - Performs tests
   - Enters results:
     - WBC: 15.2 (elevated - possible infection)
     - RBC: 4.5 (normal)
     - Hemoglobin: 13.8 (normal)
     - Glucose: 92 (normal)
     - BUN: 16 (normal)
   - Clicks "Save All Results"
   - Patient returns to doctor

4. **Doctor (dr_sarah)** sees patient back in queue:
   - Clicks on patient
   - **Blood Test Results appear automatically**
   - Reviews: WBC elevated (15.2) - confirms infection
   - Clicks **"Give Prescription"**
   - Fills in:
     - Chief Complaint: "Fever, chills, body aches"
     - Diagnosis: "Bacterial infection"
     - Adds medicines:
       - Amoxicillin 500mg, Qty: 21, Frequency: 3 times daily, Duration: 7 days
       - Paracetamol 500mg, Qty: 10, Frequency: As needed, Duration: 5 days
   - Clicks "Submit Prescription"
   - Patient sent to pharmacy

5. **Pharmacist:**
   - Sees prescription in queue
   - Dispenses medicines
   - Patient completes visit

---

## Testing Checklist

### Basic Workflow
- [ ] Login as doctor (dr_sarah / doctor123)
- [ ] See only your patients in queue
- [ ] Click on a patient
- [ ] See three action buttons appear

### Blood Test Workflow
- [ ] Click "Send to Blood Test"
- [ ] Enter test types: `CBC, Metabolic Panel`
- [ ] Patient removed from queue
- [ ] Logout, login as blood_test_tech
- [ ] See patient in blood test queue
- [ ] Click patient, enter results
- [ ] Save results
- [ ] Logout, login as dr_sarah again
- [ ] See patient back in queue
- [ ] Click patient
- [ ] **Blood Test Results card appears**
- [ ] Results display correctly with Normal/Abnormal badges

### Ultrasound Workflow
- [ ] Click "Send to Ultrasound"
- [ ] Patient removed from queue
- [ ] Logout, login as ultrasound_tech
- [ ] See patient in ultrasound queue
- [ ] Enter findings
- [ ] Patient returns to doctor
- [ ] **Ultrasound Results card appears**

### Prescription Workflow
- [ ] Click "Give Prescription"
- [ ] Prescription form appears
- [ ] Fill in chief complaint and diagnosis
- [ ] Add medicines
- [ ] Submit prescription
- [ ] Patient removed from queue
- [ ] Prescription sent to pharmacy

---

## Important Notes

### For Non-Admin Doctors
- You can **only see your own patients**
- You cannot select other doctors
- Your doctor_id is automatically assigned from your login

### For Admin Users
- Can view all doctors' queues
- Can switch between doctors using dropdown
- Can perform all actions

### Blood Test Results Display
- **Automatic** - No button click needed
- Appears whenever patient has blood test results
- Shows all historical results for the patient
- Organized by test category
- Abnormal results highlighted

### Queue Management
- Patient can be in only ONE queue at a time
- When sent to blood test → Removed from doctor queue
- When tests complete → Returns to doctor queue
- When sent to ultrasound → Removed from doctor queue
- When ultrasound complete → Returns to doctor queue
- When prescription given → Removed from doctor queue, sent to pharmacy

---

## Troubleshooting

### "Doctor information not available" error
- Your user account is not linked to a doctor record
- Contact admin to link your user_id to a doctor_id

### Blood test results not showing
- Make sure blood test technician clicked "Save All Results"
- Check order status is "Completed": `SELECT * FROM blood_test_orders WHERE patient_id=X;`
- Check results exist: `SELECT * FROM blood_test_results WHERE patient_id=X;`

### Patient not returning to queue after blood test
- Blood test tech must click "Save All Results"
- Order status must be changed to "Completed"
- Check patient_queue table: `SELECT * FROM patient_queue WHERE patient_id=X;`

### Prescription form not showing
- Click "Give Prescription" button to show the form
- Form only appears after clicking the button (changed behavior)

---

## API Endpoints Used

### Blood Test
- `POST /api/blood-test/order` - Create blood test order
- `GET /api/blood-test/patient/{id}` - Get patient's blood test results

### Ultrasound
- `POST /api/queue/add` - Add patient to ultrasound queue
- `GET /api/patient/{id}/ultrasound` - Get ultrasound results

### Prescription
- `POST /api/prescription/create` - Create prescription

---

## Next Steps

Now that the complete workflow is implemented, you can:

1. **Test the full patient journey** from registration to pharmacy
2. **Create more test users** with different doctor accounts
3. **Customize test categories** in the blood_test_types table
4. **Add more validation** for abnormal result detection
5. **Generate reports** showing doctor statistics

**The system is now fully functional for:**
- Patient registration
- Doctor consultations
- Blood test ordering and results
- Ultrasound ordering and results
- Prescription creation
- Pharmacy dispensing
- Admin management

**Enjoy testing!** 🎉
