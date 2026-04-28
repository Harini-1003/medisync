"""
MediSync — All 8 Specialized Agents
Each agent has a clear INPUT and OUTPUT.
"""
from agents.base_agent import BaseAgent
from mcp_connectors.connectors import (
    FHIRConnector, PubMedConnector, FDAConnector, ClinicalTrialsConnector
)
from memory.patient_memory import patient_memory
from loguru import logger


# ─────────────────────────────────────────────
# Agent 1 — Eligibility Agent
# ─────────────────────────────────────────────
class EligibilityAgent(BaseAgent):
    """
    INPUT : patient_id, trial_id
    OUTPUT: {"eligible": True/False, "confidence": 0.87, "reason": "...", "flags": [...]}

    Uses HyDE RAG to match patient profile against trial criteria.
    """

    def __init__(self, rag_engine):
        super().__init__("EligibilityAgent")
        self.rag = rag_engine
        self.fhir = FHIRConnector()
        self.trials = ClinicalTrialsConnector()

    def check_eligibility(self, patient_id: str, trial_id: str) -> dict:
        # Step 1: Get patient data
        patient = self.fhir.get_patient(patient_id)
        labs = self.fhir.get_lab_results(patient_id)
        patient_memory.update_labs(patient_id, labs)

        # Step 2: Get trial criteria via RAG (HyDE)
        rag_result = self.rag.query(
            f"What are the eligibility criteria for trial {trial_id}? "
            f"Patient profile: {patient}, Labs: {labs}"
        )

        # Step 3: LLM reasoning (ReAct: Think)
        context = self.get_patient_context(patient_id)
        decision = self.think(
            system_prompt=(
                "You are a clinical trial eligibility specialist. "
                "Analyze patient data against trial criteria strictly. "
                "Return JSON: {eligible: bool, confidence: float, reason: str, flags: list}"
            ),
            user_message=(
                f"Patient: {patient}\nLabs: {labs}\n"
                f"Trial criteria from RAG: {rag_result}\n"
                f"Patient history: {context}\n\n"
                f"Is this patient eligible for trial {trial_id}? Return JSON only."
            ),
        )

        self.save_event(patient_id, "eligibility_check",
                        f"Trial {trial_id}: {decision[:100]}", "low")
        return {"patient_id": patient_id, "trial_id": trial_id, "assessment": decision}


# ─────────────────────────────────────────────
# Agent 2 — Adverse Event Agent
# ─────────────────────────────────────────────
class AdverseEventAgent(BaseAgent):
    """
    INPUT : patient_id, lab_results (list)
    OUTPUT: {"adverse_event": True/False, "signal": "...", "severity": "high/medium/low",
             "fda_match": "...", "recommendation": "..."}

    Detects abnormal lab values, cross-references FDA database.
    """

    CRITICAL_THRESHOLDS = {
        "creatinine": {"max": 1.5, "unit": "mg/dL"},
        "HbA1c": {"max": 10.0, "unit": "%"},
        "eGFR": {"min": 60, "unit": "mL/min"},
        "ALT": {"max": 56, "unit": "U/L"},
        "AST": {"max": 40, "unit": "U/L"},
    }

    def __init__(self, rag_engine):
        super().__init__("AdverseEventAgent")
        self.rag = rag_engine
        self.fhir = FHIRConnector()
        self.fda = FDAConnector()

    def detect(self, patient_id: str, lab_results: list = None) -> dict:
        if lab_results is None:
            lab_results = self.fhir.get_lab_results(patient_id)

        # Step 1: Check thresholds
        flags = []
        for lab in lab_results:
            name = lab.get("test_name", "")
            value = lab.get("value")
            if value is None:
                continue
            threshold = self.CRITICAL_THRESHOLDS.get(name)
            if threshold:
                if "max" in threshold and float(value) > threshold["max"]:
                    flags.append(f"{name} = {value} {lab.get('unit','')} [ABOVE MAX {threshold['max']}]")
                if "min" in threshold and float(value) < threshold["min"]:
                    flags.append(f"{name} = {value} {lab.get('unit','')} [BELOW MIN {threshold['min']}]")

        if not flags:
            return {"patient_id": patient_id, "adverse_event": False, "signal": "All labs normal"}

        # Step 2: FDA cross-reference
        medications = patient_memory.get_state(patient_id).get("medications", ["unknown"])
        fda_events = []
        for med in medications[:2]:
            fda_events.extend(self.fda.get_adverse_events(med))

        # Step 3: LLM assessment (ReAct: Think + Observe)
        history = self.get_patient_context(patient_id)
        assessment = self.think(
            system_prompt=(
                "You are a clinical safety officer. Analyze abnormal lab flags "
                "and determine if this is a serious adverse event. Be concise."
            ),
            user_message=(
                f"Patient {patient_id} abnormal labs:\n{flags}\n"
                f"FDA known adverse events for patient's medications:\n{fda_events}\n"
                f"Patient history:\n{history}\n\n"
                f"Assess: Is this a serious adverse event? What action is needed?"
            ),
        )

        severity = "high" if any("creatinine" in f or "eGFR" in f for f in flags) else "medium"
        result = {
            "patient_id": patient_id,
            "adverse_event": True,
            "flags": flags,
            "severity": severity,
            "fda_signals": [e.get("reaction") for e in fda_events[:3]],
            "assessment": assessment,
        }

        self.save_event(patient_id, "adverse_event", str(flags), severity)
        self.publish_alert({**result, "source": self.agent_name})
        return result


# ─────────────────────────────────────────────
# Agent 3 — Protocol Guardian
# ─────────────────────────────────────────────
class ProtocolGuardianAgent(BaseAgent):
    """
    INPUT : patient_id, visit_log (list of {visit_num, scheduled_date, actual_date})
    OUTPUT: {"deviation": True/False, "deviations": [...], "action_required": "..."}

    Uses Sentence-Window RAG to retrieve exact protocol rules.
    """

    def __init__(self, rag_engine):
        super().__init__("ProtocolGuardianAgent")
        self.rag = rag_engine

    def check_protocol(self, patient_id: str, visit_log: list) -> dict:
        # Step 1: Get protocol rules via RAG
        protocol_rules = self.rag.query(
            "What are the visit scheduling rules, allowed time windows, "
            "and actions required for protocol deviations?"
        )

        # Step 2: LLM checks each visit
        history = self.get_patient_context(patient_id)
        assessment = self.think(
            system_prompt=(
                "You are a clinical trial protocol compliance officer. "
                "Compare actual visit dates against protocol rules. "
                "Flag deviations with their severity."
            ),
            user_message=(
                f"Protocol rules: {protocol_rules}\n\n"
                f"Patient {patient_id} visit log:\n{visit_log}\n\n"
                f"Patient history:\n{history}\n\n"
                f"List all protocol deviations with dates and required actions."
            ),
        )

        deviations = [{"description": assessment}] if "deviation" in assessment.lower() else []
        if deviations:
            for dev in deviations:
                self.save_event(patient_id, "protocol_deviation", dev["description"], "high")
            patient_memory.save_state(patient_id, {"deviations": deviations})
            self.publish_alert({
                "patient_id": patient_id,
                "type": "protocol_deviation",
                "detail": assessment,
                "source": self.agent_name,
            })

        return {
            "patient_id": patient_id,
            "deviation_found": len(deviations) > 0,
            "deviations": deviations,
            "assessment": assessment,
        }


# ─────────────────────────────────────────────
# Agent 4 — Literature Agent
# ─────────────────────────────────────────────
class LiteratureAgent(BaseAgent):
    """
    INPUT : query (plain English question)
    OUTPUT: {"papers": [...], "summary": "...", "clinical_implication": "..."}

    Uses RAPTOR RAG over PubMed corpus.
    """

    def __init__(self, rag_engine):
        super().__init__("LiteratureAgent")
        self.rag = rag_engine
        self.pubmed = PubMedConnector()

    def search(self, query: str, patient_id: str = None) -> dict:
        # Step 1: RAPTOR RAG search
        rag_result = self.rag.query(query)

        # Step 2: Live PubMed search
        papers = self.pubmed.search_papers(query, max_results=5)

        # Step 3: LLM synthesis
        context = self.get_patient_context(patient_id) if patient_id else ""
        synthesis = self.think(
            system_prompt=(
                "You are a medical literature analyst. "
                "Synthesize research findings and state their clinical implications clearly."
            ),
            user_message=(
                f"Query: {query}\n\n"
                f"RAG findings: {rag_result}\n\n"
                f"PubMed papers: {papers}\n\n"
                f"Patient context: {context}\n\n"
                f"Provide: 1) Key finding 2) Clinical implication 3) Recommended action"
            ),
        )

        return {"query": query, "papers": papers, "rag_context": rag_result, "synthesis": synthesis}


# ─────────────────────────────────────────────
# Agent 5 — Regulatory Agent
# ─────────────────────────────────────────────
class RegulatoryAgent(BaseAgent):
    """
    INPUT : patient_id, event_type (e.g. "adverse_event")
    OUTPUT: {"violation_risk": True/False, "regulation": "...", "deadline": "...", "action": "..."}

    Checks FDA IND/NDA reporting requirements.
    """

    FDA_REPORTING_RULES = {
        "serious_adverse_event": {"deadline_days": 15, "form": "FDA Form 3500A"},
        "unexpected_serious_adverse_event": {"deadline_days": 7, "form": "IND Safety Report"},
        "protocol_deviation": {"deadline_days": 30, "form": "Protocol Amendment"},
        "death": {"deadline_days": 7, "form": "IND Safety Report - URGENT"},
    }

    def __init__(self, rag_engine):
        super().__init__("RegulatoryAgent")
        self.rag = rag_engine

    def check_compliance(self, patient_id: str, event_type: str) -> dict:
        rule = self.FDA_REPORTING_RULES.get(event_type, {})
        rag_context = self.rag.query(
            f"What are the FDA IND reporting requirements for {event_type}? "
            f"What forms are needed and what are the deadlines?"
        )
        history = self.get_patient_context(patient_id)

        assessment = self.think(
            system_prompt=(
                "You are an FDA regulatory compliance specialist for clinical trials. "
                "Give precise regulatory guidance with deadlines."
            ),
            user_message=(
                f"Event: {event_type} for patient {patient_id}\n"
                f"Known FDA rules: {rule}\n"
                f"RAG regulatory context: {rag_context}\n"
                f"Patient history: {history}\n\n"
                f"What regulatory actions are required? Include deadlines and forms."
            ),
        )

        return {
            "patient_id": patient_id,
            "event_type": event_type,
            "deadline_days": rule.get("deadline_days"),
            "form_required": rule.get("form"),
            "assessment": assessment,
            "violation_risk": True,
        }


# ─────────────────────────────────────────────
# Agent 6 — Site Coordinator Agent
# ─────────────────────────────────────────────
class SiteCoordinatorAgent(BaseAgent):
    """
    INPUT : patient_id, current_day
    OUTPUT: {"upcoming_visits": [...], "checklist": [...], "reminders": [...]}

    Stateful visit planner — remembers full patient schedule.
    """

    def __init__(self):
        super().__init__("SiteCoordinatorAgent")

    def get_visit_plan(self, patient_id: str, current_day: int, trial_schedule: list) -> dict:
        history = self.get_patient_context(patient_id)
        plan = self.think(
            system_prompt=(
                "You are a clinical trial site coordinator. "
                "Generate visit reminders, prep checklists, and risk flags."
            ),
            user_message=(
                f"Patient: {patient_id}, Current trial day: {current_day}\n"
                f"Trial schedule: {trial_schedule}\n"
                f"Patient history: {history}\n\n"
                f"Generate: upcoming visits (next 7 days), preparation checklist, flags."
            ),
        )
        patient_memory.save_state(patient_id, {"day": current_day})
        return {"patient_id": patient_id, "current_day": current_day, "plan": plan}


# ─────────────────────────────────────────────
# Agent 7 — Data Quality Agent
# ─────────────────────────────────────────────
class DataQualityAgent(BaseAgent):
    """
    INPUT : patient_id, crf_data (dict of CRF form fields)
    OUTPUT: {"missing_fields": [...], "imputed_values": {...}, "quality_score": float}

    Detects missing CRF fields and suggests imputed values from trend.
    """

    REQUIRED_CRF_FIELDS = [
        "blood_pressure", "heart_rate", "weight", "adverse_events",
        "concomitant_medications", "study_drug_taken", "visit_date",
    ]

    def __init__(self):
        super().__init__("DataQualityAgent")

    def check_crf(self, patient_id: str, crf_data: dict) -> dict:
        missing = [f for f in self.REQUIRED_CRF_FIELDS if not crf_data.get(f)]
        history = self.get_patient_context(patient_id)

        if not missing:
            return {"patient_id": patient_id, "missing_fields": [],
                    "quality_score": 1.0, "status": "Complete"}

        imputation = self.think(
            system_prompt=(
                "You are a clinical data manager. "
                "Suggest imputed values for missing CRF fields based on patient history."
            ),
            user_message=(
                f"Patient: {patient_id}\nMissing CRF fields: {missing}\n"
                f"Current CRF data: {crf_data}\nPatient history: {history}\n\n"
                f"For each missing field, suggest an imputed value with justification."
            ),
        )

        quality_score = (len(self.REQUIRED_CRF_FIELDS) - len(missing)) / len(self.REQUIRED_CRF_FIELDS)
        return {
            "patient_id": patient_id,
            "missing_fields": missing,
            "imputation_suggestion": imputation,
            "quality_score": round(quality_score, 2),
        }
