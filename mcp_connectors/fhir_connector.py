"""
mcp_connectors/fhir_connector.py

Simulates MCP connector to a FHIR R4 hospital EHR system.
In real world: connects to hospital API endpoint using FHIR standard.
In demo: uses our sample_data.py as the "hospital database".
"""

import json
from datetime import datetime
from typing import Optional
from data.sample_data import SAMPLE_PATIENTS, TRIAL_PROTOCOL


class FHIRConnector:
    """
    MCP Connector for Hospital EHR via FHIR R4 standard.
    
    Real world: This would make HTTP calls to a FHIR-compliant EHR API.
    Demo mode: Reads from local sample data.
    """

    def __init__(self, demo_mode: bool = True):
        self.demo_mode = demo_mode
        self._patients = {p["id"]: p for p in SAMPLE_PATIENTS}
        print(f"[FHIR Connector] Connected. {len(self._patients)} patients loaded.")

    def get_patient(self, patient_id: str) -> Optional[dict]:
        """Fetch patient record in FHIR format."""
        patient = self._patients.get(patient_id)
        if not patient:
            return None
        # Return FHIR-formatted resource
        return {
            "resourceType": "Patient",
            "id": patient["id"],
            "name": patient["name"],
            "birthDate": patient["birthDate"],
            "gender": patient["gender"],
            "condition": patient["condition"],
            "trialId": patient["trialId"],
        }

    def get_latest_lab_result(self, patient_id: str) -> Optional[dict]:
        """Fetch most recent lab result for patient."""
        patient = self._patients.get(patient_id)
        if not patient or not patient.get("labResults"):
            return None
        latest = max(patient["labResults"], key=lambda x: x["day"])
        return {
            "resourceType": "Observation",
            "patientId": patient_id,
            "day": latest["day"],
            "timestamp": datetime.now().isoformat(),
            "creatinine": latest["creatinine"],
            "HbA1c": latest["HbA1c"],
            "BP_sys": latest["BP_sys"],
            "BP_dia": latest["BP_dia"],
        }

    def get_all_lab_results(self, patient_id: str) -> list:
        """Fetch full lab history for patient."""
        patient = self._patients.get(patient_id)
        if not patient:
            return []
        return patient.get("labResults", [])

    def get_visit_log(self, patient_id: str) -> list:
        """Fetch visit log for patient."""
        patient = self._patients.get(patient_id)
        if not patient:
            return []
        return patient.get("visits", [])

    def get_all_patient_ids(self) -> list:
        """Return all enrolled patient IDs."""
        return list(self._patients.keys())

    def get_trial_protocol(self) -> str:
        """Fetch the trial protocol document."""
        return TRIAL_PROTOCOL


class PubMedConnector:
    """
    MCP Connector for PubMed literature database.
    Demo: uses local abstracts. Real: calls PubMed E-utilities API.
    """

    def __init__(self):
        from data.sample_data import PUBMED_ABSTRACTS
        self._abstracts = PUBMED_ABSTRACTS
        print(f"[PubMed Connector] Connected. {len(self._abstracts)} papers loaded.")

    def search(self, query: str) -> list:
        """Search PubMed for relevant papers."""
        query_lower = query.lower()
        results = []
        for paper in self._abstracts:
            if any(word in paper["title"].lower() or word in paper["abstract"].lower()
                   for word in query_lower.split()):
                results.append(paper)
        return results

    def get_all_abstracts(self) -> list:
        return self._abstracts


class CTGovConnector:
    """
    MCP Connector for ClinicalTrials.gov FDA registry.
    Demo: returns hardcoded trial info.
    """

    def get_adverse_event_threshold(self, event_type: str) -> dict:
        thresholds = {
            "creatinine": {"grade2": 1.5, "grade3": 2.0, "action": "trial_hold"},
            "HbA1c_drop": {"threshold": 3.0, "action": "notify_pi"},
            "BP_systolic": {"threshold": 160, "action": "dose_reduction"},
        }
        return thresholds.get(event_type, {})

    def get_fda_reporting_deadline(self, event_grade: int) -> int:
        """Returns number of days allowed to report to FDA."""
        deadlines = {1: 30, 2: 15, 3: 7, 4: 3}
        return deadlines.get(event_grade, 15)
