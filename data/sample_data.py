"""
MediSync — Sample Data for Demo & Testing
Use these when real FHIR/APIs are not connected.
"""
from llama_index.core import Document

# ── Sample patients ──────────────────────────────────────
SAMPLE_PATIENTS = {
    "P07": {
        "patient_id": "P07",
        "name": "Ravi Kumar",
        "birth_date": "1979-03-15",
        "age": 45,
        "gender": "male",
        "condition": "Type 2 Diabetes",
        "medications": ["Metformin 500mg", "Lisinopril 10mg"],
        "trial_id": "NCT99001234",
        "trial_day": 12,
    },
    "P12": {
        "patient_id": "P12",
        "name": "Priya Sharma",
        "birth_date": "1985-07-22",
        "age": 38,
        "gender": "female",
        "condition": "Type 2 Diabetes",
        "medications": ["Glipizide 5mg"],
        "trial_id": "NCT99001234",
        "trial_day": 8,
    },
    "P23": {
        "patient_id": "P23",
        "name": "Arjun Mehta",
        "birth_date": "1965-11-10",
        "age": 58,
        "gender": "male",
        "condition": "Type 2 Diabetes + Hypertension",
        "medications": ["Metformin 1000mg", "Amlodipine 5mg"],
        "trial_id": "NCT99001234",
        "trial_day": 20,
    },
}

# ── Sample lab results ───────────────────────────────────
SAMPLE_LAB_RESULTS = {
    "P07": [
        {"test_name": "creatinine", "value": 2.4, "unit": "mg/dL", "date": "2024-01-12", "normal": "0.7-1.2"},
        {"test_name": "HbA1c",      "value": 7.8, "unit": "%",      "date": "2024-01-12", "normal": "< 7.0"},
        {"test_name": "eGFR",       "value": 45,  "unit": "mL/min", "date": "2024-01-12", "normal": "> 60"},
        {"test_name": "ALT",        "value": 32,  "unit": "U/L",    "date": "2024-01-12", "normal": "7-56"},
    ],
    "P12": [
        {"test_name": "creatinine", "value": 0.9, "unit": "mg/dL", "date": "2024-01-10", "normal": "0.7-1.2"},
        {"test_name": "HbA1c",      "value": 8.1, "unit": "%",      "date": "2024-01-10", "normal": "< 7.0"},
        {"test_name": "eGFR",       "value": 72,  "unit": "mL/min", "date": "2024-01-10", "normal": "> 60"},
    ],
    "P23": [
        {"test_name": "creatinine", "value": 1.8, "unit": "mg/dL", "date": "2024-01-20", "normal": "0.7-1.2"},
        {"test_name": "HbA1c",      "value": 9.2, "unit": "%",      "date": "2024-01-20", "normal": "< 7.0"},
        {"test_name": "eGFR",       "value": 52,  "unit": "mL/min", "date": "2024-01-20", "normal": "> 60"},
        {"test_name": "BP_systolic","value": 158, "unit": "mmHg",   "date": "2024-01-20", "normal": "< 140"},
    ],
}

# ── Sample visit logs ────────────────────────────────────
SAMPLE_VISIT_LOGS = {
    "P07": [
        {"visit_num": 1, "scheduled": "2024-01-01", "actual": "2024-01-01", "status": "complete"},
        {"visit_num": 2, "scheduled": "2024-01-08", "actual": "2024-01-12", "status": "late"},  # 4 days late!
    ],
    "P12": [
        {"visit_num": 1, "scheduled": "2024-01-03", "actual": "2024-01-03", "status": "complete"},
        {"visit_num": 2, "scheduled": "2024-01-10", "actual": "2024-01-10", "status": "complete"},
    ],
    "P23": [
        {"visit_num": 1, "scheduled": "2024-01-01", "actual": "2024-01-01", "status": "complete"},
        {"visit_num": 2, "scheduled": "2024-01-08", "actual": "2024-01-09", "status": "complete"},
        {"visit_num": 3, "scheduled": "2024-01-15", "actual": "2024-01-20", "status": "late"},  # 5 days late
    ],
}

# ── Sample CRF forms ─────────────────────────────────────
SAMPLE_CRF = {
    "P07": {
        "blood_pressure": "128/82",
        "heart_rate": 88,
        "weight": 78.5,
        "adverse_events": None,          # MISSING!
        "concomitant_medications": None, # MISSING!
        "study_drug_taken": "Yes",
        "visit_date": "2024-01-12",
    },
    "P12": {
        "blood_pressure": "118/76",
        "heart_rate": 72,
        "weight": 62.0,
        "adverse_events": "None",
        "concomitant_medications": "None",
        "study_drug_taken": "Yes",
        "visit_date": "2024-01-10",
    },
}

# ── LlamaIndex Documents for RAG ────────────────────────
EHR_DOCUMENTS = [
    Document(text=(
        "Patient P07: 45-year-old male, Type 2 Diabetes. "
        "Creatinine 2.4 mg/dL (HIGH — normal 0.7-1.2). "
        "eGFR 45 mL/min (LOW — normal > 60). HbA1c 7.8%. "
        "Current medications: Metformin 500mg, Lisinopril 10mg. "
        "Trial NCT99001234, Day 12."
    )),
    Document(text=(
        "Trial NCT99001234 eligibility: "
        "INCLUSION — Age 30-65, HbA1c 7.0-10.0%, eGFR >= 60 mL/min, no active kidney disease. "
        "EXCLUSION — Creatinine > 1.5 mg/dL, pregnancy, liver disease, "
        "heart failure, on insulin therapy. "
        "Primary endpoint: HbA1c reduction at 24 weeks."
    )),
    Document(text=(
        "Patient P12: 38-year-old female. Creatinine 0.9 (normal). "
        "eGFR 72 (normal). HbA1c 8.1. Glipizide 5mg. Trial Day 8. All labs within range."
    )),
    Document(text=(
        "Patient P23: 58-year-old male. Creatinine 1.8 mg/dL (elevated). "
        "eGFR 52 (borderline). BP 158/92 (hypertension). HbA1c 9.2. "
        "Metformin 1000mg + Amlodipine 5mg. Trial Day 20. Multiple flags."
    )),
]

LITERATURE_DOCUMENTS = [
    Document(text=(
        "Metformin Nephrotoxicity Study (2023): "
        "Creatinine levels above 1.5 mg/dL in diabetic patients indicate high risk "
        "of drug-induced nephrotoxicity with Metformin. "
        "Recommended action: immediate dose reduction or discontinuation. "
        "eGFR < 45 mL/min: contraindicated. eGFR 45-60: use with caution. "
        "FDA Black Box Warning active for Metformin + renal impairment."
    )),
    Document(text=(
        "Phase 2 Diabetes Trial Safety Review (2022): "
        "12% of participants showed creatinine elevation > 1.5 mg/dL. "
        "Adverse event reporting to FDA required within 15 calendar days. "
        "SAE form: FDA 3500A. Trial hold mandatory at Grade 3+ events. "
        "Grade 3 creatinine: > 3x ULN. Grade 2: 1.5-3x ULN."
    )),
    Document(text=(
        "Renal Function Monitoring in Clinical Trials (2024): "
        "Monthly creatinine monitoring recommended for all diabetes trials. "
        "Alert thresholds: creatinine > 1.5 (yellow flag), > 2.0 (red flag — hold). "
        "eGFR drop > 25% from baseline requires immediate investigator review. "
        "GFR < 30: immediate trial withdrawal required."
    )),
    Document(text=(
        "SGLT2 vs Metformin renal outcomes (2023): "
        "Patients with borderline eGFR (45-60) on Metformin showed 3x higher "
        "rate of acute kidney injury vs SGLT2 inhibitors. "
        "Alternative: switch to DPP-4 inhibitor if eGFR drops below 60."
    )),
]

PROTOCOL_DOCUMENTS = [
    Document(text=(
        "NCT99001234 Protocol v2.1 — Visit Schedule: "
        "Visit 1 (Day 1 ± 0 days): Baseline. "
        "Visit 2 (Day 7 ± 2 days): Safety labs. "
        "Visit 3 (Day 14 ± 2 days): Efficacy + safety. "
        "Visit 4 (Day 30 ± 3 days): Month 1 assessment. "
        "Visit 5 (Day 90 ± 5 days): 3-month endpoint. "
        "Visit 6 (Day 180 ± 7 days): Final endpoint. "
        "DEVIATION: Any visit outside window must be documented as protocol deviation."
    )),
    Document(text=(
        "NCT99001234 Protocol v2.1 — Adverse Event Management: "
        "Grade 1-2 AE: Continue trial, increase monitoring frequency. "
        "Grade 3 AE: Immediate trial hold, investigator review within 24 hours, "
        "FDA report within 15 days using Form 3500A. "
        "Grade 4-5 AE: Immediate trial termination for patient, "
        "7-day expedited FDA report, DSMB notification. "
        "All SAEs must be reported to sponsor within 24 hours."
    )),
    Document(text=(
        "NCT99001234 Protocol v2.1 — Lab Stop Criteria: "
        "Creatinine > 1.5x ULN: Dose reduction required. "
        "Creatinine > 2x ULN (2.4 mg/dL): MANDATORY TRIAL HOLD. "
        "eGFR < 45 mL/min: Study drug discontinuation, remain in follow-up. "
        "HbA1c > 12%: Rescue medication permitted. "
        "ALT/AST > 3x ULN: Hepatic monitoring weekly."
    )),
    Document(text=(
        "NCT99001234 Protocol v2.1 — Informed Consent: "
        "Re-consent required after any protocol amendment. "
        "Protocol amendment v2.1 issued Jan 2024: all patients enrolled before "
        "Jan 1 2024 must be re-consented within 30 days. "
        "Re-consent window closes Feb 1 2024. Failure = protocol deviation."
    )),
]

# ── Trial schedule ───────────────────────────────────────
TRIAL_SCHEDULE = [
    {"visit_num": 1, "day": 1,   "window": 0,  "procedures": ["Baseline labs", "Vitals", "Consent"]},
    {"visit_num": 2, "day": 7,   "window": 2,  "procedures": ["Safety labs", "AE review"]},
    {"visit_num": 3, "day": 14,  "window": 2,  "procedures": ["Efficacy labs", "Safety", "CRF"]},
    {"visit_num": 4, "day": 30,  "window": 3,  "procedures": ["Month 1 labs", "QoL survey"]},
    {"visit_num": 5, "day": 90,  "window": 5,  "procedures": ["3-month endpoint", "Full labs"]},
    {"visit_num": 6, "day": 180, "window": 7,  "procedures": ["Final endpoint", "Closeout"]},
]
