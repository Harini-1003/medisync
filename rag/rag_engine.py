"""
MediSync — RAG Engine
3 strategies: HyDE, RAPTOR, Sentence-Window
LlamaIndex RouterQueryEngine routes to correct index.
"""
from llama_index.core import (
    VectorStoreIndex, SimpleDirectoryReader,
    Document, Settings as LISettings,
)
from llama_index.core.node_parser import SentenceWindowNodeParser
from llama_index.core.postprocessor import MetadataReplacementPostProcessor, SimilarityPostprocessor
from llama_index.core.query_engine import RouterQueryEngine
from llama_index.core.selectors import LLMSingleSelector
from llama_index.core.tools import QueryEngineTool
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.core.llms import ChatMessage, MessageRole
from loguru import logger
from config.settings import settings
 
 
def _setup_llama_index():
    """Configure LlamaIndex to use Gemini + HuggingFace embeddings."""
    LISettings.llm = settings.llm
    LISettings.embed_model = HuggingFaceEmbedding(
        model_name=settings.EMBEDDING_MODEL
    )
    LISettings.chunk_size = settings.CHUNK_SIZE
    LISettings.chunk_overlap = settings.CHUNK_OVERLAP
 
 
# ─────────────────────────────────────────────
# Strategy 1: HyDE — for eligibility queries
# ─────────────────────────────────────────────
class HyDERetriever:
    """
    HyDE = Hypothetical Document Embedding.
    Instead of searching with the raw question,
    we first generate a fake answer, then search using that.
    This finds much better matches.
 
    Use case: "Is patient P07 eligible for trial NCT99001234?"
    """
 
    def __init__(self, documents: list):
        _setup_llama_index()
        self.index = VectorStoreIndex.from_documents(documents)
 
    def _generate_hypothetical_doc(self, query: str) -> str:
        """
        Ask Gemini to write a fake patient record that WOULD answer this query.
        Then we embed that fake record and search for real similar records.
        """
        prompt = (
            f"Write a short hypothetical patient eligibility profile (3-4 sentences) "
            f"that perfectly answers this clinical trial question: '{query}'. "
            f"Include relevant lab values, age, conditions, medications. "
            f"Be specific and realistic."
        )
        try:
            messages = [ChatMessage(role=MessageRole.USER, content=prompt)]
            response = settings.llm.chat(messages)
            return response.message.content
        except Exception as e:
            logger.error(f"HyDE hypothetical doc generation failed: {e}")
            return query
 
    def query(self, question: str) -> str:
        """Run HyDE retrieval and return answer."""
        try:
            hyp_docs = [self._generate_hypothetical_doc(question)
                        for _ in range(settings.HYDE_NUM_HYPOTHETICAL)]
            augmented_query = question + "\n\nContext:\n" + "\n".join(hyp_docs)
            engine = self.index.as_query_engine(similarity_top_k=8)
            result = engine.query(augmented_query)
            return str(result)
        except Exception as e:
            logger.error(f"HyDE query error: {e}")
            return f"HyDE retrieval failed: {e}"
 
 
# ─────────────────────────────────────────────
# Strategy 2: Sentence-Window — for protocol docs
# ─────────────────────────────────────────────
class SentenceWindowRetriever:
    """
    Sentence-Window Retrieval:
    Finds the exact matching sentence + 3 sentences before/after.
    Gives full context around protocol clauses.
 
    Use case: "What is the protocol rule for visit timing?"
    """
 
    def __init__(self, documents: list):
        _setup_llama_index()
 
        node_parser = SentenceWindowNodeParser.from_defaults(
            window_size=settings.SENTENCE_WINDOW_SIZE,
            window_metadata_key="window",
            original_text_metadata_key="original_text",
        )
        LISettings.node_parser = node_parser
        self.index = VectorStoreIndex.from_documents(documents)
 
        self.postprocessor = MetadataReplacementPostProcessor(
            target_metadata_key="window"
        )
 
    def query(self, question: str) -> str:
        """Run sentence-window retrieval."""
        try:
            engine = self.index.as_query_engine(
                similarity_top_k=6,
                node_postprocessors=[self.postprocessor],
            )
            result = engine.query(question)
            return str(result)
        except Exception as e:
            logger.error(f"SentenceWindow query error: {e}")
            return f"Protocol retrieval failed: {e}"
 
 
# ─────────────────────────────────────────────
# Strategy 3: RAPTOR — for literature/PubMed
# ─────────────────────────────────────────────
class RAPTORRetriever:
    """
    RAPTOR = Recursive Abstractive Processing Tree.
    Builds a tree of summaries over large document sets.
    Handles both broad questions (root) and specific ones (leaves).
 
    Use case: "What does literature say about Drug X kidney toxicity?"
    """
 
    def __init__(self, documents: list):
        _setup_llama_index()
        self.documents = documents
        self.index = self._build_raptor_tree(documents)
 
    def _summarize_cluster(self, texts: list) -> str:
        """Summarize a cluster of document chunks into one node."""
        combined = "\n\n".join(texts[:5])
        try:
            messages = [ChatMessage(
                role=MessageRole.USER,
                content=f"Summarize these clinical research excerpts in 3-4 sentences:\n\n{combined}"
            )]
            response = settings.llm.chat(messages)
            return response.message.content
        except Exception as e:
            logger.error(f"RAPTOR summarize failed: {e}")
            return combined[:500]
 
    def _build_raptor_tree(self, documents: list) -> VectorStoreIndex:
        """
        Build multi-level summary tree:
        Level 0 = raw document chunks
        Level 1 = cluster summaries
        Level 2 = meta summaries
        """
        all_docs = list(documents)
        texts = [d.text if hasattr(d, 'text') else str(d) for d in documents]
 
        level1_summaries = []
        for i in range(0, len(texts), 5):
            cluster = texts[i:i+5]
            if cluster:
                summary = self._summarize_cluster(cluster)
                level1_summaries.append(Document(text=summary,
                    metadata={"raptor_level": 1, "cluster_start": i}))
 
        all_docs.extend(level1_summaries)
 
        if level1_summaries:
            l1_texts = [d.text for d in level1_summaries]
            meta_summary = self._summarize_cluster(l1_texts)
            all_docs.append(Document(text=meta_summary,
                metadata={"raptor_level": 2}))
 
        return VectorStoreIndex.from_documents(all_docs)
 
    def query(self, question: str) -> str:
        """Run RAPTOR retrieval across tree levels."""
        try:
            engine = self.index.as_query_engine(similarity_top_k=8)
            result = engine.query(question)
            return str(result)
        except Exception as e:
            logger.error(f"RAPTOR query error: {e}")
            return f"Literature retrieval failed: {e}"
 
 
# ─────────────────────────────────────────────
# Master RAG Engine
# ─────────────────────────────────────────────
class MediSyncRAGEngine:
    """
    Combines all 3 RAG strategies.
    LlamaIndex RouterQueryEngine picks which one to use.
    Similarity postprocessor rescores final results.
    """
 
    def __init__(
        self,
        ehr_documents: list,
        literature_documents: list,
        protocol_documents: list,
    ):
        _setup_llama_index()
        logger.info("Building RAG indexes...")
 
        self.hyde = HyDERetriever(ehr_documents)
        self.raptor = RAPTORRetriever(literature_documents)
        self.sentence_window = SentenceWindowRetriever(protocol_documents)
 
        self.reranker = SimilarityPostprocessor(similarity_cutoff=0.7)
 
        self.router = RouterQueryEngine(
            selector=LLMSingleSelector.from_defaults(),
            query_engine_tools=[
                QueryEngineTool.from_defaults(
                    query_engine=self.hyde.index.as_query_engine(
                        similarity_top_k=8,
                        node_postprocessors=[self.reranker],
                    ),
                    description=(
                        "Use for patient eligibility questions, "
                        "matching patients to trials, checking inclusion/exclusion criteria."
                    ),
                ),
                QueryEngineTool.from_defaults(
                    query_engine=self.raptor.index.as_query_engine(
                        similarity_top_k=8,
                        node_postprocessors=[self.reranker],
                    ),
                    description=(
                        "Use for literature questions, drug safety research, "
                        "PubMed papers, adverse event studies."
                    ),
                ),
                QueryEngineTool.from_defaults(
                    query_engine=self.sentence_window.index.as_query_engine(
                        similarity_top_k=6,
                        node_postprocessors=[
                            self.sentence_window.postprocessor,
                            self.reranker,
                        ],
                    ),
                    description=(
                        "Use for protocol document questions, visit timing rules, "
                        "procedure guidelines, compliance requirements."
                    ),
                ),
            ],
        )
        logger.info("RAG Engine ready.")
 
    def query(self, question: str) -> str:
        try:
            result = self.router.query(question)
            return str(result)
        except Exception as e:
            logger.error(f"RAG router error: {e}")
            return f"RAG query failed: {e}"