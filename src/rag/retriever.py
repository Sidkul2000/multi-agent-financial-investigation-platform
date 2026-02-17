"""
RAG retriever for policy compliance queries.

Combines document search with citation tracking for auditable results.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .document_loader import Document, DocumentLoader
from .embeddings import EmbeddingModel
from .vector_store import FAISSVectorStore

logger = logging.getLogger(__name__)


class RetrievalResult:
    """
    Represents a single retrieval result with citation information.

    Used by the Policy Agent to back claims with evidence.
    """

    def __init__(
        self,
        document: Document,
        score: float,
        rank: int,
    ):
        """
        Initialize retrieval result.

        Args:
            document: Retrieved document
            score: Relevance score (0-1)
            rank: Rank in search results (1-based)
        """
        self.document = document
        self.score = score
        self.rank = rank

    @property
    def text(self) -> str:
        """Get document text."""
        return self.document.text

    @property
    def metadata(self) -> Dict:
        """Get document metadata."""
        return self.document.metadata

    @property
    def source(self) -> str:
        """Get source file/location."""
        return self.metadata.get("source", "unknown")

    @property
    def section(self) -> Optional[str]:
        """Get section name if available."""
        return self.metadata.get("section")

    def get_citation(self) -> str:
        """
        Generate a citation string for this result.

        Returns:
            Citation string (e.g., "policy.md, Section 3.2")
        """
        filename = self.metadata.get("filename", "unknown")
        section = self.section

        if section:
            return f"{filename}, {section}"
        return filename

    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            "text": self.text,
            "score": self.score,
            "rank": self.rank,
            "source": self.source,
            "section": self.section,
            "citation": self.get_citation(),
            "metadata": self.metadata,
        }

    def __repr__(self) -> str:
        return f"RetrievalResult(rank={self.rank}, score={self.score:.3f}, citation={self.get_citation()})"


class PolicyRetriever:
    """
    High-level RAG retriever for policy documents.

    Combines embedding model, vector store, and citation tracking.
    """

    def __init__(
        self,
        embedding_model: Optional[EmbeddingModel] = None,
        vector_store: Optional[FAISSVectorStore] = None,
    ):
        """
        Initialize policy retriever.

        Args:
            embedding_model: Embedding model (creates new if None)
            vector_store: Vector store (creates new if None)
        """
        self.embedding_model = embedding_model or EmbeddingModel()
        self.vector_store = vector_store or FAISSVectorStore(
            dimension=self.embedding_model.get_dimension()
        )

        logger.info("Initialized PolicyRetriever")

    def index_documents(self, documents: List[Document], batch_size: int = 32) -> None:
        """
        Index documents into the vector store.

        Args:
            documents: List of documents to index
            batch_size: Batch size for embedding generation
        """
        if not documents:
            logger.warning("No documents to index")
            return

        logger.info(f"Indexing {len(documents)} documents")

        # Generate embeddings
        texts = [doc.text for doc in documents]
        embeddings = self.embedding_model.embed_batch(texts, batch_size=batch_size)

        # Add to vector store
        self.vector_store.add_documents(documents, embeddings)

        logger.info(f"Indexed {len(documents)} documents successfully")

    def index_directory(
        self,
        directory_path: Path,
        chunk_size: int = 512,
        chunk_overlap: int = 50,
    ) -> int:
        """
        Load and index all documents from a directory.

        Args:
            directory_path: Path to policy documents directory
            chunk_size: Size of document chunks
            chunk_overlap: Overlap between chunks

        Returns:
            Number of documents indexed
        """
        logger.info(f"Loading and indexing documents from {directory_path}")

        # Load documents
        loader = DocumentLoader(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        documents = loader.load_directory(directory_path)

        if not documents:
            logger.warning(f"No documents found in {directory_path}")
            return 0

        # Index documents
        self.index_documents(documents)

        return len(documents)

    def retrieve(
        self,
        query: str,
        k: int = 5,
        score_threshold: Optional[float] = None,
    ) -> List[RetrievalResult]:
        """
        Retrieve relevant policy documents for a query.

        Args:
            query: Search query
            k: Number of results to return
            score_threshold: Minimum relevance score (0-1)

        Returns:
            List of retrieval results with citations
        """
        logger.info(f"Retrieving documents for query: {query[:100]}...")

        # Generate query embedding
        query_embedding = self.embedding_model.embed_query(query)

        # Search vector store
        results = self.vector_store.search(
            query_embedding=query_embedding,
            k=k,
            score_threshold=score_threshold,
        )

        # Convert to retrieval results with citations
        retrieval_results = []
        for rank, (document, score) in enumerate(results, start=1):
            result = RetrievalResult(
                document=document,
                score=score,
                rank=rank,
            )
            retrieval_results.append(result)

        logger.info(f"Retrieved {len(retrieval_results)} relevant documents")
        return retrieval_results

    def retrieve_with_context(
        self,
        query: str,
        k: int = 5,
        score_threshold: Optional[float] = 0.5,
    ) -> Tuple[str, List[Dict]]:
        """
        Retrieve documents and format as context for LLM.

        Args:
            query: Search query
            k: Number of results to return
            score_threshold: Minimum relevance score

        Returns:
            Tuple of (formatted_context, citations_list)
        """
        results = self.retrieve(query, k=k, score_threshold=score_threshold)

        if not results:
            return "No relevant policy documents found.", []

        # Format context
        context_parts = []
        citations = []

        for result in results:
            citation = result.get_citation()
            context_parts.append(f"[{result.rank}] {citation}\n{result.text}")
            citations.append(result.to_dict())

        context = "\n\n---\n\n".join(context_parts)

        return context, citations

    def save(self, path: Path) -> None:
        """
        Save the retriever state to disk.

        Args:
            path: Directory to save to
        """
        logger.info(f"Saving retriever to {path}")
        self.vector_store.save(path)

    def load(self, path: Path) -> None:
        """
        Load the retriever state from disk.

        Args:
            path: Directory to load from
        """
        logger.info(f"Loading retriever from {path}")
        self.vector_store = FAISSVectorStore.load(path)

    def get_stats(self) -> Dict:
        """
        Get statistics about the retriever.

        Returns:
            Dictionary with retriever statistics
        """
        stats = self.vector_store.get_stats()
        stats["embedding_model"] = self.embedding_model.get_model_name()
        return stats

    def clear(self) -> None:
        """Clear all indexed documents."""
        self.vector_store.clear()
        logger.info("Cleared all indexed documents")
