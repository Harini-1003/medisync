"""
MediSync — Alert Formatter
Converts raw agent outputs into clean coordinator alerts.
"""
from datetime import datetime


SEVERITY_COLORS = {
    "high":   "🔴",
    "medium": "🟡",
    "low":    "🟢",
}

def format_alert(agent_result: dict) -> dict:
    """
    Convert any agent result into a standardized alert dict.
    Used by the dashboard and API responses.
    """
    severity = agent_result.get("severity", "medium")
    return {
        "alert_id": f"ALT-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
        "patient_id": agent_result.get("patient_id", "unknown"),
        "severity": severity,
        "severity_icon": SEVERITY_COLORS.get(severity, "🟡"),
        "type": agent_result.get("type", "general"),
        "message": agent_result.get("assessment", agent_result.get("final_answer", "")),
        "flags": agent_result.get("flags", []),
        "action_required": _extract_action(agent_result),
        "timestamp": datetime.utcnow().isoformat(),
        "source_agents": agent_result.get("agents_called", []),
    }


def _extract_action(result: dict) -> str:
    text = str(result.get("assessment", "") + result.get("final_answer", ""))
    text_lower = text.lower()
    if "hold" in text_lower or "stop" in text_lower:
        return "TRIAL HOLD — Immediate coordinator action required"
    elif "fda" in text_lower or "report" in text_lower:
        return "FDA REPORTING — Submit within deadline"
    elif "dose reduction" in text_lower:
        return "DOSE REDUCTION — Physician review needed"
    elif "monitor" in text_lower:
        return "INCREASED MONITORING — Schedule extra visit"
    return "REVIEW — Coordinator attention needed"


def format_patient_dashboard(patient_id: str, state: dict) -> dict:
    """Format patient state for dashboard display."""
    events = state.get("events", [])
    high_events = [e for e in events if e.get("severity") == "high"]
    return {
        "patient_id": patient_id,
        "trial_day": state.get("day", "?"),
        "last_updated": state.get("last_updated", "never"),
        "risk_level": "HIGH" if high_events else "NORMAL",
        "total_events": len(events),
        "high_severity_events": len(high_events),
        "deviations": len(state.get("deviations", [])),
        "recent_alerts": [format_alert(e) for e in events[-3:]],
    }
