"""
MediSync — Full Test Suite
Run: pytest tests/test_agents.py -v
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from memory.patient_memory import PatientMemory
from mcp_connectors.connectors import FHIRConnector, FDAConnector, ClinicalTrialsConnector, PubMedConnector
from utils.event_bus import EventBus, make_adverse_event, make_deviation_event


# ── Memory Tests ──────────────────────────────
class TestPatientMemory:
    def setup_method(self):
        self.mem = PatientMemory()
        self.mem.clear("TEST_PATIENT")

    def test_save_and_get_state(self):
        self.mem.save_state("TEST_PATIENT", {"trial_id": "NCT001", "day": 5})
        state = self.mem.get_state("TEST_PATIENT")
        assert state["trial_id"] == "NCT001"
        assert state["day"] == 5

    def test_add_event(self):
        self.mem.add_event("TEST_PATIENT", {
            "type": "adverse_event", "detail": "high creatinine", "severity": "high"
        })
        state = self.mem.get_state("TEST_PATIENT")
        assert len(state.get("events", [])) >= 1
        assert state["events"][-1]["type"] == "adverse_event"

    def test_update_labs(self):
        labs = [{"test_name": "creatinine", "value": 2.4, "unit": "mg/dL"}]
        self.mem.update_labs("TEST_PATIENT", labs)
        state = self.mem.get_state("TEST_PATIENT")
        assert len(state.get("lab_history", [])) >= 1

    def test_history_summary_empty(self):
        summary = self.mem.get_history_summary("NONEXISTENT_XYZ_999")
        assert "No history" in summary

    def test_history_summary_with_data(self):
        self.mem.save_state("TEST_PATIENT", {"day": 10})
        self.mem.add_event("TEST_PATIENT", {"type": "test_event", "detail": "test"})
        summary = self.mem.get_history_summary("TEST_PATIENT")
        assert "TEST_PATIENT" in summary

    def teardown_method(self):
        self.mem.clear("TEST_PATIENT")


# ── Connector Tests ───────────────────────────
class TestFHIRConnector:
    def setup_method(self):
        self.fhir = FHIRConnector()

    def test_mock_patient_structure(self):
        patient = self.fhir._mock_patient("P07")
        assert patient["patient_id"] == "P07"
        assert patient["condition"] == "Type 2 Diabetes"
        assert "medications" in patient

    def test_mock_labs_creatinine_high(self):
        labs = self.fhir._mock_lab_results("P07")
        creatinine = next((l for l in labs if l["test_name"] == "creatinine"), None)
        assert creatinine is not None
        assert creatinine["value"] == 2.4   # critically high

    def test_mock_labs_egfr_low(self):
        labs = self.fhir._mock_lab_results("P07")
        egfr = next((l for l in labs if l["test_name"] == "eGFR"), None)
        assert egfr is not None
        assert egfr["value"] == 45   # below threshold of 60

    def test_get_patient_fallback(self):
        # Should fallback to mock without raising
        patient = self.fhir.get_patient("INVALID_ID_999")
        assert "patient_id" in patient

    def test_get_labs_fallback(self):
        labs = self.fhir.get_lab_results("INVALID_ID_999")
        assert isinstance(labs, list)


class TestFDAConnector:
    def setup_method(self):
        self.fda = FDAConnector()

    def test_mock_adverse_events_structure(self):
        events = self.fda._mock_adverse_events("metformin")
        assert len(events) > 0
        assert events[0]["drug"] == "metformin"
        assert "reaction" in events[0]
        assert "serious" in events[0]

    def test_get_adverse_events_fallback(self):
        events = self.fda.get_adverse_events("INVALID_DRUG_XYZ")
        assert isinstance(events, list)


class TestClinicalTrialsConnector:
    def setup_method(self):
        self.ct = ClinicalTrialsConnector()

    def test_mock_trials_structure(self):
        trials = self.ct._mock_trials()
        assert len(trials) > 0
        assert "NCT" in trials[0]["nct_id"]
        assert "eligibility_criteria" in trials[0]

    def test_search_trials_fallback(self):
        trials = self.ct.search_trials("INVALID_CONDITION_XYZ")
        assert isinstance(trials, list)


class TestPubMedConnector:
    def setup_method(self):
        self.pm = PubMedConnector()

    def test_mock_papers_structure(self):
        papers = self.pm._mock_papers("kidney")
        assert len(papers) > 0
        assert "title" in papers[0]
        assert "abstract" in papers[0]
        assert "pubmed_id" in papers[0]


# ── Event Bus Tests ───────────────────────────
class TestEventBus:
    def test_make_adverse_event(self):
        ev = make_adverse_event("P07", ["creatinine high"], "high", "AdverseEventAgent")
        assert ev["patient_id"] == "P07"
        assert ev["type"] == "adverse_event"
        assert ev["severity"] == "high"

    def test_make_deviation_event(self):
        ev = make_deviation_event("P07", "Visit 2 was 4 days late", "ProtocolGuardian")
        assert ev["patient_id"] == "P07"
        assert ev["type"] == "protocol_deviation"

    def test_local_publish_and_subscribe(self):
        bus = EventBus()
        received = []
        bus.subscribe("test.topic", lambda e: received.append(e))
        bus.publish("test.topic", {"type": "test", "data": "hello"})
        assert len(received) == 1
        assert received[0]["data"] == "hello"


# ── Sample Data Tests ─────────────────────────
class TestSampleData:
    def test_sample_documents_loaded(self):
        from data.sample_data import EHR_DOCUMENTS, LITERATURE_DOCUMENTS, PROTOCOL_DOCUMENTS
        assert len(EHR_DOCUMENTS) >= 3
        assert len(LITERATURE_DOCUMENTS) >= 3
        assert len(PROTOCOL_DOCUMENTS) >= 3

    def test_sample_patients(self):
        from data.sample_data import SAMPLE_PATIENTS
        assert "P07" in SAMPLE_PATIENTS
        assert "P12" in SAMPLE_PATIENTS
        assert "P23" in SAMPLE_PATIENTS

    def test_p07_labs_critical(self):
        from data.sample_data import SAMPLE_LAB_RESULTS
        labs = SAMPLE_LAB_RESULTS["P07"]
        creatinine = next((l for l in labs if l["test_name"] == "creatinine"), None)
        assert creatinine["value"] == 2.4  # must be critically high for demo

    def test_visit_log_has_deviation(self):
        from data.sample_data import SAMPLE_VISIT_LOGS
        p07_visits = SAMPLE_VISIT_LOGS["P07"]
        # Visit 2 should be late
        v2 = next((v for v in p07_visits if v["visit_num"] == 2), None)
        assert v2["status"] == "late"


# ── Adverse Event Threshold Tests ─────────────
class TestAdverseEventThresholds:
    def test_creatinine_threshold_detection(self):
        from agents.all_agents import AdverseEventAgent

        class MockRAG:
            def query(self, q): return "mock response"

        agent = AdverseEventAgent(MockRAG())
        labs = [
            {"test_name": "creatinine", "value": 2.4, "unit": "mg/dL"},
            {"test_name": "HbA1c", "value": 7.8, "unit": "%"},
        ]
        flags = []
        for lab in labs:
            name = lab["test_name"]
            value = lab["value"]
            threshold = agent.CRITICAL_THRESHOLDS.get(name)
            if threshold and "max" in threshold and float(value) > threshold["max"]:
                flags.append(name)

        assert "creatinine" in flags   # 2.4 > 1.5 threshold

    def test_normal_labs_no_flags(self):
        from agents.all_agents import AdverseEventAgent

        class MockRAG:
            def query(self, q): return "mock response"

        agent = AdverseEventAgent(MockRAG())
        labs = [
            {"test_name": "creatinine", "value": 1.0, "unit": "mg/dL"},
            {"test_name": "eGFR", "value": 75, "unit": "mL/min"},
        ]
        flags = []
        for lab in labs:
            name = lab["test_name"]
            value = lab["value"]
            threshold = agent.CRITICAL_THRESHOLDS.get(name)
            if threshold:
                if "max" in threshold and float(value) > threshold["max"]:
                    flags.append(name)
                if "min" in threshold and float(value) < threshold["min"]:
                    flags.append(name)

        assert len(flags) == 0   # all normal


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
