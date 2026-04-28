"""
MediSync — Event Bus
Kafka-based inter-agent messaging.
Falls back to in-memory queue if Kafka not running.

Agents publish events here → other agents consume automatically.
Example: AdverseEventAgent publishes → ProtocolGuardian + RegulatoryAgent both react.
"""
import json
import queue
import threading
from datetime import datetime
from loguru import logger
from config.settings import settings


# ── In-memory fallback (works without Kafka) ──────────────
_local_queue = queue.Queue()
_subscribers = {}   # topic → list of callback functions
_lock = threading.Lock()


class EventBus:
    """
    Simple publish-subscribe event bus.
    Primary: Kafka (real-world distributed)
    Fallback: In-memory queue (demo/testing)
    """

    def __init__(self):
        self.kafka_available = self._check_kafka()
        if self.kafka_available:
            logger.info("EventBus: Using Kafka")
        else:
            logger.info("EventBus: Using in-memory fallback (Kafka not running)")

    def _check_kafka(self) -> bool:
        try:
            from kafka import KafkaAdminClient
            admin = KafkaAdminClient(
                bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
                request_timeout_ms=2000,
            )
            admin.close()
            return True
        except Exception:
            return False

    def publish(self, topic: str, event: dict) -> bool:
        """
        Publish an event to a topic.
        Example:
            event_bus.publish("medisync.adverse_events", {
                "patient_id": "P07",
                "type": "kidney_signal",
                "severity": "high"
            })
        """
        event["published_at"] = datetime.utcnow().isoformat()
        event["topic"] = topic

        if self.kafka_available:
            return self._kafka_publish(topic, event)
        else:
            return self._local_publish(topic, event)

    def subscribe(self, topic: str, callback) -> None:
        """
        Subscribe to a topic with a callback function.
        Example:
            event_bus.subscribe("medisync.adverse_events", on_adverse_event)
        """
        with _lock:
            if topic not in _subscribers:
                _subscribers[topic] = []
            _subscribers[topic].append(callback)
        logger.info(f"EventBus: Subscribed to {topic}")

    def _kafka_publish(self, topic: str, event: dict) -> bool:
        try:
            from kafka import KafkaProducer
            producer = KafkaProducer(
                bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            )
            producer.send(topic, event)
            producer.flush()
            producer.close()
            logger.info(f"EventBus [Kafka]: Published to {topic}: {event.get('type','?')}")
            return True
        except Exception as e:
            logger.error(f"Kafka publish failed: {e}")
            return self._local_publish(topic, event)

    def _local_publish(self, topic: str, event: dict) -> bool:
        """Publish to in-memory queue and call subscribers immediately."""
        _local_queue.put({"topic": topic, "event": event})
        with _lock:
            callbacks = _subscribers.get(topic, [])
        for cb in callbacks:
            try:
                cb(event)
            except Exception as e:
                logger.error(f"EventBus subscriber callback error: {e}")
        logger.info(f"EventBus [local]: Published to {topic}: {event.get('type','?')}")
        return True


# Singleton
event_bus = EventBus()


# ── Standard event schemas ────────────────────────────────
def make_adverse_event(patient_id: str, flags: list, severity: str, source_agent: str) -> dict:
    return {
        "type": "adverse_event",
        "patient_id": patient_id,
        "flags": flags,
        "severity": severity,
        "source_agent": source_agent,
        "timestamp": datetime.utcnow().isoformat(),
    }

def make_deviation_event(patient_id: str, description: str, source_agent: str) -> dict:
    return {
        "type": "protocol_deviation",
        "patient_id": patient_id,
        "description": description,
        "source_agent": source_agent,
        "timestamp": datetime.utcnow().isoformat(),
    }

def make_alert(patient_id: str, message: str, priority: str = "high") -> dict:
    return {
        "type": "coordinator_alert",
        "patient_id": patient_id,
        "message": message,
        "priority": priority,
        "timestamp": datetime.utcnow().isoformat(),
    }
