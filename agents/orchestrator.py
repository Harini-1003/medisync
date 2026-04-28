"""
MediSync — Orchestrator Agent (Agent 8)
The brain. Runs ReAct loop, routes to specialist agents.

INPUT : coordinator's natural language query + patient_id
OUTPUT: final_answer with evidence from all relevant agents
"""
import json
from loguru import logger
from agents.base_agent import BaseAgent
from agents.all_agents import (
    EligibilityAgent, AdverseEventAgent, ProtocolGuardianAgent,
    LiteratureAgent, RegulatoryAgent, SiteCoordinatorAgent, DataQualityAgent,
)
from memory.patient_memory import patient_memory


class OrchestratorAgent(BaseAgent):
    """
    ReAct Loop:
    1. THINK  — what do I need to answer this?
    2. ACT    — call the right specialist agent(s)
    3. OBSERVE — collect results
    4. THINK  — is this enough? if not, loop again
    5. ANSWER — synthesize final response
    """

    def __init__(self, rag_engine):
        super().__init__("OrchestratorAgent")
        self.rag = rag_engine

        # Initialize all specialist agents
        self.agents = {
            "eligibility": EligibilityAgent(rag_engine),
            "adverse_event": AdverseEventAgent(rag_engine),
            "protocol": ProtocolGuardianAgent(rag_engine),
            "literature": LiteratureAgent(rag_engine),
            "regulatory": RegulatoryAgent(rag_engine),
            "site_coordinator": SiteCoordinatorAgent(),
            "data_quality": DataQualityAgent(),
        }
        logger.info("Orchestrator ready with all 7 specialist agents")

    def run(self, query: str, patient_id: str, context: dict = None) -> dict:
        """
        Main entry point.
        query   = coordinator's question e.g. "Is patient P07 safe to continue?"
        patient_id = e.g. "P07"
        context = optional extra data like lab_results, visit_log, crf_data
        """
        context = context or {}
        observations = {}
        logger.info(f"[Orchestrator] Query: {query} | Patient: {patient_id}")

        # ── THINK: Decide which agents to call ──
        routing_decision = self.think(
            system_prompt=(
                "You are the orchestrator of a clinical trial AI system. "
                "You have these specialist agents available:\n"
                "- eligibility: checks if patient matches trial criteria\n"
                "- adverse_event: detects dangerous lab values\n"
                "- protocol: checks visit schedule compliance\n"
                "- literature: searches PubMed research\n"
                "- regulatory: checks FDA reporting requirements\n"
                "- site_coordinator: manages visit scheduling\n"
                "- data_quality: checks CRF completeness\n\n"
                "Respond with JSON: {agents_to_call: ['agent1', 'agent2'], reasoning: 'why'}"
            ),
            user_message=f"Query: {query}\nPatient: {patient_id}\nContext: {context}",
        )

        # Parse which agents to call
        agents_to_call = self._parse_agents_to_call(routing_decision, query)
        logger.info(f"[Orchestrator] Calling agents: {agents_to_call}")

        # ── ACT + OBSERVE: Call each agent ──
        if "adverse_event" in agents_to_call:
            labs = context.get("lab_results")
            observations["adverse_event"] = self.agents["adverse_event"].detect(patient_id, labs)

        if "protocol" in agents_to_call:
            visit_log = context.get("visit_log", [])
            observations["protocol"] = self.agents["protocol"].check_protocol(patient_id, visit_log)

        if "eligibility" in agents_to_call:
            trial_id = context.get("trial_id", "NCT99001234")
            observations["eligibility"] = self.agents["eligibility"].check_eligibility(patient_id, trial_id)

        if "literature" in agents_to_call:
            observations["literature"] = self.agents["literature"].search(query, patient_id)

        if "regulatory" in agents_to_call:
            event_type = context.get("event_type", "serious_adverse_event")
            observations["regulatory"] = self.agents["regulatory"].check_compliance(patient_id, event_type)

        if "site_coordinator" in agents_to_call:
            day = context.get("current_day", 1)
            schedule = context.get("trial_schedule", [])
            observations["site_coordinator"] = self.agents["site_coordinator"].get_visit_plan(
                patient_id, day, schedule
            )

        if "data_quality" in agents_to_call:
            crf = context.get("crf_data", {})
            observations["data_quality"] = self.agents["data_quality"].check_crf(patient_id, crf)

        # ── THINK: Synthesize final answer ──
        history = self.get_patient_context(patient_id)
        final_answer = self.think(
            system_prompt=(
                "You are the lead clinical trial AI. "
                "Synthesize findings from multiple specialist agents into "
                "a clear, actionable summary for the trial coordinator. "
                "Be direct: state what happened, how serious it is, and what to do next."
            ),
            user_message=(
                f"Original query: {query}\n"
                f"Patient: {patient_id}\n"
                f"Patient history: {history}\n\n"
                f"Agent findings:\n{json.dumps(observations, indent=2, default=str)}\n\n"
                f"Provide: 1) Status summary 2) Risk level 3) Immediate actions required"
            ),
            max_tokens=1500,
        )

        result = {
            "query": query,
            "patient_id": patient_id,
            "agents_called": agents_to_call,
            "agent_findings": observations,
            "final_answer": final_answer,
        }

        logger.info(f"[Orchestrator] Done. Agents called: {agents_to_call}")
        return result

    def _parse_agents_to_call(self, routing_text: str, query: str) -> list:
        """
        Parse LLM routing decision.
        Falls back to keyword matching if JSON parsing fails.
        """
        try:
            start = routing_text.find("{")
            end = routing_text.rfind("}") + 1
            if start >= 0 and end > start:
                data = json.loads(routing_text[start:end])
                return data.get("agents_to_call", [])
        except Exception:
            pass

        # Keyword fallback
        query_lower = query.lower()
        agents = []
        if any(w in query_lower for w in ["safe", "lab", "kidney", "creatinine", "blood"]):
            agents.append("adverse_event")
        if any(w in query_lower for w in ["visit", "schedule", "late", "protocol", "deviation"]):
            agents.append("protocol")
        if any(w in query_lower for w in ["eligible", "eligibility", "match", "trial"]):
            agents.append("eligibility")
        if any(w in query_lower for w in ["research", "literature", "study", "paper"]):
            agents.append("literature")
        if any(w in query_lower for w in ["fda", "report", "regulatory", "ind"]):
            agents.append("regulatory")
        if any(w in query_lower for w in ["missing", "crf", "form", "quality"]):
            agents.append("data_quality")
        if not agents:
            agents = ["adverse_event", "protocol"]  # default safe checks
        return agents
