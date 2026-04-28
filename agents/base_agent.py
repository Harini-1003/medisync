"""
MediSync — Base Agent
All 8 agents inherit from this.
Handles: LLM calls, memory access, event publishing.
"""
from loguru import logger
from memory.patient_memory import patient_memory
from config.settings import settings


class BaseAgent:
    def __init__(self, agent_name: str):
        self.agent_name = agent_name
        self.llm = settings.llm
        self.model = settings.LLM_MODEL
        logger.info(f"Agent initialized: {agent_name}")

    def think(self, system_prompt: str, user_message: str, max_tokens: int = 1000) -> str:
        try:
            from llama_index.core.llms import ChatMessage, MessageRole
            messages = [
                ChatMessage(role=MessageRole.SYSTEM, content=system_prompt),
                ChatMessage(role=MessageRole.USER, content=user_message),
            ]
            response = self.llm.chat(messages)
            return response.message.content
        except Exception as e:
            logger.error(f"[{self.agent_name}] LLM call failed: {e}")
            return f"Error: {e}"

    def get_patient_context(self, patient_id: str) -> str:
        return patient_memory.get_history_summary(patient_id)

    def save_event(self, patient_id: str, event_type: str, detail: str, severity: str = "medium"):
        patient_memory.add_event(patient_id, {
            "type": event_type,
            "detail": detail,
            "severity": severity,
            "agent": self.agent_name,
        })

    def publish_alert(self, alert: dict):
        try:
            from kafka import KafkaProducer
            import json
            producer = KafkaProducer(
                bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            )
            producer.send(settings.KAFKA_TOPIC_ALERTS, alert)
            producer.flush()
            logger.info(f"[{self.agent_name}] Alert published: {alert}")
        except Exception as e:
            logger.warning(f"Kafka unavailable, alert logged locally: {alert}")