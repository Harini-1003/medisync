"""
MediSync — Global Configuration
All settings loaded from .env file
"""
import os
from dotenv import load_dotenv
from llama_index.llms.groq import Groq
from llama_index.core.postprocessor import SimilarityPostprocessor
from llama_index.vector_stores.chroma import ChromaVectorStore
import chromadb
load_dotenv()

class Settings:
    # ── Anthropic ──────────────────────────
    LLM_MODEL: str = "llama-3.3-70b-versatile"
    llm = Groq(model="llama-3.3-70b-versatile", api_key="GROQ_API_KEY")

    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    # ── Cohere Reranker ────────────────────
    postprocessor = SimilarityPostprocessor(similarity_cutoff=0.7)

    # ── Pinecone Vector Store ──────────────
    client = chromadb.PersistentClient(path="./chroma_db")
    collection = client.get_or_create_collection("medisync")
    vector_store = ChromaVectorStore(chroma_collection=collection)

    # ── Redis Memory ───────────────────────
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", 6379))
    REDIS_PASSWORD: str = os.getenv("REDIS_PASSWORD", "")
    MEMORY_TTL_SECONDS: int = 60 * 60 * 24 * 30   # 30 days per patient

    # ── FHIR / EHR ────────────────────────
    FHIR_BASE_URL: str = os.getenv("FHIR_BASE_URL", "https://hapi.fhir.org/baseR4")
    FHIR_CLIENT_ID: str = os.getenv("FHIR_CLIENT_ID", "")
    FHIR_CLIENT_SECRET: str = os.getenv("FHIR_CLIENT_SECRET", "")

    # ── PubMed ────────────────────────────
    PUBMED_API_KEY: str = os.getenv("PUBMED_API_KEY", "")
    PUBMED_BASE_URL: str = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

    # ── ClinicalTrials.gov ────────────────
    CLINICALTRIALS_BASE_URL: str = "https://clinicaltrials.gov/api/v2"

    # ── FDA API ───────────────────────────
    FDA_BASE_URL: str = "https://api.fda.gov/drug/event.json"

    # ── Kafka Event Bus ───────────────────
    KAFKA_BOOTSTRAP_SERVERS: str = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    KAFKA_TOPIC_ADVERSE_EVENTS: str = "medisync.adverse_events"
    KAFKA_TOPIC_DEVIATIONS: str = "medisync.deviations"
    KAFKA_TOPIC_ALERTS: str = "medisync.alerts"

    # ── RAG Settings ──────────────────────
    SENTENCE_WINDOW_SIZE: int = 3        # ±3 sentences around matched clause
    RAPTOR_MAX_LEVELS: int = 3           # RAPTOR tree depth
    HYDE_NUM_HYPOTHETICAL: int = 3       # fake docs per query
    CHUNK_SIZE: int = 512
    CHUNK_OVERLAP: int = 64
    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"

    # ── App ───────────────────────────────
    APP_HOST: str = os.getenv("APP_HOST", "0.0.0.0")
    APP_PORT: int = int(os.getenv("APP_PORT", 8000))
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

settings = Settings()
