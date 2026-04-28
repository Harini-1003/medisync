"""
MediSync — Stateful Patient Memory
Uses Redis to store per-patient history across sessions.
LlamaIndex ChatMemoryBuffer for conversation context.
"""
import json
import redis
from datetime import datetime
from loguru import logger
from config.settings import settings


class PatientMemory:
    """
    Stores full per-patient state in Redis.
    Survives across coordinator sessions — 30 days TTL.

    Example state stored per patient:
    {
        "patient_id": "P07",
        "trial_id": "NCT99001234",
        "day": 12,
        "events": [...],
        "deviations": [...],
        "alerts": [...],
        "lab_history": [...]
    }
    """

    def __init__(self):
        try:
            self.redis_client = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                password=settings.REDIS_PASSWORD or None,
                decode_responses=True,
            )
            self.redis_client.ping()
            logger.info("Redis connected successfully")
        except Exception as e:
            logger.warning(f"Redis unavailable, using in-memory fallback: {e}")
            self.redis_client = None
            self._local_store = {}   # fallback in-memory dict

    # ── Save patient state ──────────────────
    def save_state(self, patient_id: str, state: dict) -> bool:
        """
        Save/update full patient state.
        Merges with existing state — does not overwrite.
        """
        key = f"patient:{patient_id}:state"
        existing = self.get_state(patient_id)
        existing.update(state)
        existing["last_updated"] = datetime.utcnow().isoformat()
        payload = json.dumps(existing)

        if self.redis_client:
            try:
                self.redis_client.setex(key, settings.MEMORY_TTL_SECONDS, payload)
                return True
            except Exception as e:
                logger.error(f"Redis save error: {e}")
        self._local_store[key] = payload
        return True

    # ── Get patient state ───────────────────
    def get_state(self, patient_id: str) -> dict:
        """Get current patient state. Returns empty dict if not found."""
        key = f"patient:{patient_id}:state"
        if self.redis_client:
            try:
                data = self.redis_client.get(key)
                return json.loads(data) if data else {}
            except Exception as e:
                logger.error(f"Redis get error: {e}")
        data = getattr(self, "_local_store", {}).get(key)
        return json.loads(data) if data else {}

    # ── Append event ────────────────────────
    def add_event(self, patient_id: str, event: dict) -> None:
        """
        Append an adverse event, deviation, or alert to patient history.
        event = {"type": "adverse_event", "detail": "...", "severity": "high", "date": "..."}
        """
        state = self.get_state(patient_id)
        events = state.get("events", [])
        event["timestamp"] = datetime.utcnow().isoformat()
        events.append(event)
        self.save_state(patient_id, {"events": events})
        logger.info(f"Event added for patient {patient_id}: {event.get('type')}")

    # ── Get history summary ─────────────────
    def get_history_summary(self, patient_id: str) -> str:
        """
        Returns a text summary of patient history.
        Passed to LLM as context for reasoning.
        """
        state = self.get_state(patient_id)
        if not state:
            return f"No history found for patient {patient_id}."

        events = state.get("events", [])
        deviations = state.get("deviations", [])
        labs = state.get("lab_history", [])

        lines = [f"Patient {patient_id} History Summary:"]
        lines.append(f"  Trial Day: {state.get('day', 'unknown')}")
        lines.append(f"  Total Events: {len(events)}")

        if events:
            lines.append("  Recent Events:")
            for ev in events[-3:]:   # last 3 events
                lines.append(f"    - [{ev.get('timestamp','')}] {ev.get('type')}: {ev.get('detail','')}")

        if deviations:
            lines.append(f"  Protocol Deviations: {len(deviations)}")
            for dev in deviations[-2:]:
                lines.append(f"    - {dev.get('description','')}")

        if labs:
            lines.append("  Latest Labs:")
            for lab in labs[-3:]:
                lines.append(f"    - {lab.get('test_name')}: {lab.get('value')} {lab.get('unit','')}")

        return "\n".join(lines)

    # ── Update lab history ──────────────────
    def update_labs(self, patient_id: str, labs: list) -> None:
        """Store latest lab results in patient history."""
        state = self.get_state(patient_id)
        history = state.get("lab_history", [])
        for lab in labs:
            lab["saved_at"] = datetime.utcnow().isoformat()
        history.extend(labs)
        history = history[-100:]   # keep last 100 lab entries
        self.save_state(patient_id, {"lab_history": history})

    # ── Clear patient (for testing) ─────────
    def clear(self, patient_id: str) -> None:
        key = f"patient:{patient_id}:state"
        if self.redis_client:
            self.redis_client.delete(key)
        if hasattr(self, "_local_store"):
            self._local_store.pop(key, None)
        logger.info(f"Cleared memory for patient {patient_id}")


# Singleton
patient_memory = PatientMemory()
