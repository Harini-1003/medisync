"""
MediSync — FastAPI REST API
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import json, os, re

app = FastAPI(title="MediSync API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Sample data (ground truth per patient) ──────────────────────────────────
from data.sample_data import SAMPLE_PATIENTS, SAMPLE_LAB_RESULTS, SAMPLE_VISIT_LOGS

PATIENT_STATUS = {
    "P07": "MANDATORY HOLD",
    "P12": "CONTINUE",
    "P23": "REVIEW — borderline labs",
}

PROTOCOL_RULES = """
Visit windows: V1=Day1±0, V2=Day7±2, V3=Day14±2, V4=Day30±3
Stop criteria: Creatinine >2x ULN (2.4 mg/dL) = MANDATORY HOLD; eGFR <45 = discontinue
FDA reporting: SAE = 15 days (Form 3500A); unexpected SAE = 7 days; deviation = 30 days
Metformin Black Box Warning: contraindicated eGFR <45; caution eGFR 45-60
"""

# ── Groq LLM call ────────────────────────────────────────────────────────────
import httpx

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL   = "llama-3.3-70b-versatile"

def call_llm(system: str, user: str) -> str:
    """Call Groq. Falls back to rule-based answer if key missing or fails."""
    if not GROQ_API_KEY:
        return rule_based_answer(user)
    try:
        resp = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {GROQ_API_KEY}",
                     "Content-Type": "application/json"},
            json={"model": GROQ_MODEL, "max_tokens": 1200,
                  "messages": [{"role":"system","content":system},
                                {"role":"user","content":user}]},
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
    except Exception as e:
        return rule_based_answer(user) + f"\n\n[LLM unavailable: {e}]"


def rule_based_answer(user_msg: str) -> str:
    """Deterministic fallback so each patient always gets correct data."""
    # Extract patient_id from the user message
    pid = None
    for p in ["P07","P12","P23"]:
        if p in user_msg:
            pid = p
            break
    if not pid:
        return "Patient not identified."

    pt  = SAMPLE_PATIENTS.get(pid, {})
    labs = SAMPLE_LAB_RESULTS.get(pid, [])
    visits = SAMPLE_VISIT_LOGS.get(pid, [])
    status = PATIENT_STATUS.get(pid, "UNKNOWN")

    lab_lines = "\n".join(
        f"  - {l['test_name']}: {l['value']} {l['unit']} (normal: {l.get('normal','?')})"
        for l in labs
    )
    late = [v for v in visits if v.get("status") == "late"]
    visit_note = (f"  - Visit {late[0]['visit_num']} late: scheduled {late[0]['scheduled']}, "
                  f"actual {late[0]['actual']} → PROTOCOL DEVIATION" if late else "  - All visits on schedule")

    # Creatinine-specific checks
    cr = next((l for l in labs if l["test_name"] == "creatinine"), None)
    egfr = next((l for l in labs if l["test_name"] == "eGFR"), None)
    cr_flag = ""
    if cr and float(cr["value"]) >= 2.4:
        cr_flag = "🔴 MANDATORY HOLD — Creatinine ≥2x ULN. Stop study drug immediately."
    elif cr and float(cr["value"]) > 1.5:
        cr_flag = "🟡 ELEVATED Creatinine — Close monitoring required."
    else:
        cr_flag = "✅ Creatinine within normal limits."

    egfr_flag = ""
    if egfr and float(egfr["value"]) < 45:
        egfr_flag = "🔴 eGFR <45 — Metformin contraindicated (FDA Black Box Warning)."
    elif egfr and float(egfr["value"]) < 60:
        egfr_flag = "🟡 eGFR borderline (45-60) — Use with caution."
    else:
        egfr_flag = "✅ eGFR normal."

    return f"""**Patient {pid} — {pt.get('name','?')}**
Age: {pt.get('age','?')} | Gender: {pt.get('gender','?')} | Condition: {pt.get('condition','?')}
Medications: {', '.join(pt.get('medications',[]))}
Trial Day: {pt.get('trial_day','?')} | Status: **{status}**

**Lab Results:**
{lab_lines}

**Safety Flags:**
{cr_flag}
{egfr_flag}

**Protocol Compliance:**
{visit_note}

**Immediate Actions:**
{"1. STOP study drug immediately. 2. Notify PI within 24h. 3. File FDA Form 3500A within 15 days. 4. Repeat creatinine in 48h." if "HOLD" in status else
 "1. Continue current protocol. 2. Schedule next visit as planned. 3. Monitor labs at each visit." if "CONTINUE" in status else
 "1. Repeat labs within 48h. 2. Consider dose reduction. 3. Discuss with PI. 4. Document deviation."}
"""

# ── Request models ────────────────────────────────────────────────────────────
class QueryRequest(BaseModel):
    query: str
    patient_id: str
    context: Optional[dict] = {}

class LabResult(BaseModel):
    patient_id: str
    lab_results: list

# ── Routes ────────────────────────────────────────────────────────────────────
@app.get("/")
def root():
    return {"status": "MediSync running", "agents": 8}

@app.get("/health")
def health():
    return {"status": "healthy", "version": "1.0.0"}

@app.post("/query")
def run_query(req: QueryRequest):
    pid = req.patient_id

    # Always use sample_data as ground truth — never trust stale FHIR fallback
    patient  = SAMPLE_PATIENTS.get(pid) or {"patient_id": pid, "name": pid}
    labs     = SAMPLE_LAB_RESULTS.get(pid, [])
    visits   = SAMPLE_VISIT_LOGS.get(pid, [])

    # Also accept labs/visits sent from frontend (override if provided)
    ctx_labs   = req.context.get("lab_results") or labs
    ctx_visits = req.context.get("visit_log")   or visits

    # Build rich system prompt
    system = f"""You are MediSync AI — a clinical trial orchestrator with 8 specialist agents.
Protocol Rules:
{PROTOCOL_RULES}

IMPORTANT: Base your answer ONLY on the specific patient data provided below.
Do NOT generalize across patients. Each patient has different labs and risks."""

    user = f"""Patient ID: {pid}
Name: {patient.get('name')}
Age: {patient.get('age')} | Gender: {patient.get('gender')} | Condition: {patient.get('condition')}
Medications: {', '.join(patient.get('medications', []))}
Trial Day: {patient.get('trial_day')}

Lab Results for {pid}:
{json.dumps(ctx_labs, indent=2)}

Visit Log for {pid}:
{json.dumps(ctx_visits, indent=2)}

Coordinator Query: {req.query}

Respond with:
1. Status Summary (for THIS patient only)
2. Risk Level: RED / YELLOW / GREEN
3. Immediate Actions Required
4. Regulatory Notes (if any FDA reporting needed)"""

    answer = call_llm(system, user)

    # Determine which agents were relevant
    q = req.query.lower()
    agents = []
    if any(w in q for w in ["safe","lab","kidney","creatinine","egfr","hold","adverse"]): agents.append("adverse_event")
    if any(w in q for w in ["visit","protocol","schedule","late","deviation"]): agents.append("protocol")
    if any(w in q for w in ["eligible","criteria","trial"]): agents.append("eligibility")
    if any(w in q for w in ["fda","report","regulatory","form"]): agents.append("regulatory")
    if any(w in q for w in ["literature","research","study","pubmed"]): agents.append("literature")
    if any(w in q for w in ["crf","missing","quality","data"]): agents.append("data_quality")
    if not agents: agents = ["adverse_event", "protocol"]

    return {
        "query": req.query,
        "patient_id": pid,
        "agents_called": agents,
        "agent_findings": {
            "patient_data": patient,
            "labs": ctx_labs,
            "visits": ctx_visits,
        },
        "final_answer": answer,
    }

@app.get("/patient/{patient_id}/history")
def get_patient_history(patient_id: str):
    return {
        "patient_id": patient_id,
        "patient": SAMPLE_PATIENTS.get(patient_id, {}),
        "labs": SAMPLE_LAB_RESULTS.get(patient_id, []),
        "visits": SAMPLE_VISIT_LOGS.get(patient_id, []),
    }