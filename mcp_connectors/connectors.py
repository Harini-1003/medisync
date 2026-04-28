"""
MediSync — MCP Connectors
Connects to EHR (FHIR), PubMed, FDA, ClinicalTrials.gov
"""
import requests
from typing import Optional
from loguru import logger
from config.settings import settings


class FHIRConnector:
    """
    Connects to any FHIR R4 compatible EHR system.
    FHIR = standard language hospitals use to share data.
    """
    def __init__(self):
        self.base_url = settings.FHIR_BASE_URL
        self.headers = {"Accept": "application/fhir+json"}

    def get_patient(self, patient_id: str) -> dict:
        """Fetch full patient record. Falls back to mock data."""
        try:
            url = f"{self.base_url}/Patient/{patient_id}"
            resp = requests.get(url, headers=self.headers, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            names = data.get("name", [{}])
            name = ""
            if names:
                n = names[0]
                name = " ".join(n.get("given", [])) + " " + n.get("family", "")
            return {
                "patient_id": data.get("id"),
                "name": name.strip(),
                "birth_date": data.get("birthDate"),
                "gender": data.get("gender"),
            }
        except Exception as e:
            logger.warning(f"FHIR get_patient failed, using mock: {e}")
            return self._mock_patient(patient_id)

    def get_lab_results(self, patient_id: str) -> list:
        """Fetch latest lab results for a patient."""
        try:
            url = f"{self.base_url}/Observation"
            params = {"patient": patient_id, "category": "laboratory",
                      "_sort": "-date", "_count": 50}
            resp = requests.get(url, headers=self.headers, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            results = []
            for entry in data.get("entry", []):
                obs = entry.get("resource", {})
                results.append({
                    "test_name": obs.get("code", {}).get("text", "unknown"),
                    "value": obs.get("valueQuantity", {}).get("value"),
                    "unit": obs.get("valueQuantity", {}).get("unit"),
                    "date": obs.get("effectiveDateTime"),
                    "patient_id": patient_id,
                })
            return results
        except Exception as e:
            logger.warning(f"FHIR lab results failed, using mock: {e}")
            return self._mock_lab_results(patient_id)

    def _mock_patient(self, patient_id: str) -> dict:
        from data.sample_data import SAMPLE_PATIENTS
        if patient_id in SAMPLE_PATIENTS:
            return SAMPLE_PATIENTS[patient_id]
        # Unknown patient — return generic with correct ID
        return {
            "patient_id": patient_id, "name": f"Patient {patient_id}",
            "birth_date": "1980-01-01", "gender": "unknown",
            "condition": "Unknown", "medications": [],
        }

    def _mock_lab_results(self, patient_id: str) -> list:
        from data.sample_data import SAMPLE_LAB_RESULTS
        if patient_id in SAMPLE_LAB_RESULTS:
            results = SAMPLE_LAB_RESULTS[patient_id]
            # Ensure patient_id is tagged on each entry
            return [{**r, "patient_id": patient_id} for r in results]
        return []


class PubMedConnector:
    """Fetches research papers from PubMed for Literature Agent."""

    def __init__(self):
        self.base_url = settings.PUBMED_BASE_URL
        self.api_key = settings.PUBMED_API_KEY

    def search_papers(self, query: str, max_results: int = 20) -> list:
        """
        Search PubMed. Returns list of {title, abstract, pubmed_id}.
        Example: search_papers("metformin kidney phase 2 adverse events")
        """
        try:
            # Step 1: get IDs
            search_params = {
                "db": "pubmed", "term": query,
                "retmax": max_results, "retmode": "json",
                "api_key": self.api_key,
            }
            ids_resp = requests.get(
                f"{self.base_url}/esearch.fcgi", params=search_params, timeout=10
            )
            ids_resp.raise_for_status()
            ids = ids_resp.json()["esearchresult"]["idlist"]
            if not ids:
                return []

            # Step 2: fetch abstracts
            fetch_params = {
                "db": "pubmed", "id": ",".join(ids),
                "retmode": "json", "rettype": "abstract",
                "api_key": self.api_key,
            }
            fetch_resp = requests.get(
                f"{self.base_url}/efetch.fcgi", params=fetch_params, timeout=15
            )
            articles = fetch_resp.json().get("PubmedArticle", [])
            results = []
            for art in articles:
                med = art.get("MedlineCitation", {})
                article = med.get("Article", {})
                abstract_text = ""
                ab = article.get("Abstract", {}).get("AbstractText", "")
                if isinstance(ab, list):
                    abstract_text = " ".join(ab)
                elif isinstance(ab, str):
                    abstract_text = ab
                results.append({
                    "pubmed_id": str(med.get("PMID", "")),
                    "title": article.get("ArticleTitle", ""),
                    "abstract": abstract_text,
                })
            return results
        except Exception as e:
            logger.error(f"PubMed search error: {e}")
            return self._mock_papers(query)

    def _mock_papers(self, query: str) -> list:
        return [
            {
                "pubmed_id": "99001",
                "title": "Metformin and renal function in diabetic patients",
                "abstract": f"Study on {query}: Creatinine levels above 1.8 mg/dL indicate high risk "
                            "of drug-induced nephrotoxicity. Trial hold recommended at eGFR < 45.",
            },
            {
                "pubmed_id": "99002",
                "title": "Adverse renal events in Phase 2 diabetes trials",
                "abstract": "12% of patients in insulin-sensitizer trials showed creatinine "
                            "elevation. Immediate dose reduction advised when creatinine > 2.0.",
            },
        ]


class FDAConnector:
    """Fetches adverse event signals from FDA OpenFDA API."""

    def __init__(self):
        self.base_url = settings.FDA_BASE_URL

    def get_adverse_events(self, drug_name: str, limit: int = 10) -> list:
        """
        Search FDA database for known adverse events for a drug.
        Example: get_adverse_events("metformin")
        """
        try:
            params = {
                "search": f'patient.drug.openfda.brand_name:"{drug_name}"',
                "limit": limit,
            }
            resp = requests.get(self.base_url, params=params, timeout=10)
            resp.raise_for_status()
            results = resp.json().get("results", [])
            events = []
            for r in results:
                reactions = r.get("patient", {}).get("reaction", [])
                for rxn in reactions:
                    events.append({
                        "drug": drug_name,
                        "reaction": rxn.get("reactionmeddrapt", ""),
                        "serious": r.get("serious", 0),
                        "report_date": r.get("receiptdate", ""),
                    })
            return events
        except Exception as e:
            logger.warning(f"FDA API error, using mock: {e}")
            return self._mock_adverse_events(drug_name)

    def _mock_adverse_events(self, drug_name: str) -> list:
        return [
            {"drug": drug_name, "reaction": "Acute kidney injury",
             "serious": 1, "report_date": "20240110"},
            {"drug": drug_name, "reaction": "Lactic acidosis",
             "serious": 1, "report_date": "20240108"},
        ]


class ClinicalTrialsConnector:
    """Fetches trial data from ClinicalTrials.gov API v2."""

    def __init__(self):
        self.base_url = settings.CLINICALTRIALS_BASE_URL

    def search_trials(self, condition: str, status: str = "RECRUITING") -> list:
        """
        Search for active trials for a condition.
        Example: search_trials("Type 2 Diabetes")
        """
        try:
            params = {
                "query.cond": condition,
                "filter.overallStatus": status,
                "pageSize": 20,
                "format": "json",
            }
            resp = requests.get(
                f"{self.base_url}/studies", params=params, timeout=10
            )
            resp.raise_for_status()
            studies = resp.json().get("studies", [])
            trials = []
            for study in studies:
                proto = study.get("protocolSection", {})
                ident = proto.get("identificationModule", {})
                status_mod = proto.get("statusModule", {})
                eligibility = proto.get("eligibilityModule", {})
                trials.append({
                    "nct_id": ident.get("nctId", ""),
                    "title": ident.get("briefTitle", ""),
                    "status": status_mod.get("overallStatus", ""),
                    "eligibility_criteria": eligibility.get("eligibilityCriteria", ""),
                    "min_age": eligibility.get("minimumAge", ""),
                    "max_age": eligibility.get("maximumAge", ""),
                })
            return trials
        except Exception as e:
            logger.warning(f"ClinicalTrials API error, using mock: {e}")
            return self._mock_trials()

    def _mock_trials(self) -> list:
        return [
            {
                "nct_id": "NCT99001234",
                "title": "Insulin Sensitizer Phase 2 in Type 2 Diabetes",
                "status": "RECRUITING",
                "eligibility_criteria": (
                    "Inclusion: Age 30-65, HbA1c 7-10%, eGFR >= 60. "
                    "Exclusion: Creatinine > 1.5 mg/dL, active kidney disease."
                ),
                "min_age": "30 Years",
                "max_age": "65 Years",
            }
        ]