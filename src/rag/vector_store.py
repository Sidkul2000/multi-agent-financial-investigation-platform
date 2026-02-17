"""
FAISS vector store for efficient similarity search.

Stores document embeddings and enables fast retrieval.
"""

import json
import logging
import pickle
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import faiss
import numpy as np

from .document_loader import Document

logger = logging.getLogger(__name__)


class FAISSVectorStore:
    """
    FAISS-based vector store for document embeddings.

    Supports adding, searching, and persisting document embeddings.
    """

    def __init__(self, dimension: int = 384):
        """
        Initialize FAISS vector store.

        Args:
            dimension: Dimension of embedding vectors
        """
        self.dimension = dimension
        self.index = faiss.IndexFlatIP(dimension)  # Inner Product (cosine similarity for normalized vectors)
        self.documents: List[Document] = []
        self.doc_id_to_idx: Dict[str, int] = {}

        logger.info(f"Initialized FAISS vector store with dimension {dimension}")

    def add_documents(
        self,
        documents: List[Document],
        embeddings: np.ndarray,
    ) -> None:
        """
        Add documents with their embeddings to the store.

        Args:
            documents: List of documents
            embeddings: Numpy array of embeddings (shape: n_docs, dimension)
        """
        if len(documents) != len(embeddings):
            raise ValueError(f"Number of documents ({len(documents)}) must match number of embeddings ({len(embeddings)})")

        if embeddings.shape[1] != self.dimension:
            raise ValueError(f"Embedding dimension ({embeddings.shape[1]}) must match store dimension ({self.dimension})")

        # Ensure embeddings are float32 (FAISS requirement)
        embeddings = embeddings.astype(np.float32)

        # Add to FAISS index
        self.index.add(embeddings)

        # Store documents and update mapping
        start_idx = len(self.documents)
        for i, doc in enumerate(documents):
            idx = start_idx + i
            self.documents.append(doc)
            self.doc_id_to_idx[doc.doc_id] = idx

        logger.info(f"Added {len(documents)} documents to vector store. Total: {len(self.documents)}")

    def search(
        self,
        query_embedding: np.ndarray,
        k: int = 5,
        score_threshold: Optional[float] = None,
    ) -> List[Tuple[Document, float]]:
        """
        Search for similar documents.

        Args:
            query_embedding: Query embedding vector
            k: Number of results to return
            score_threshold: Optional minimum similarity score (0-1)

        Returns:
            List of (document, score) tuples sorted by relevance
        """
        if len(self.documents) == 0:
            logger.warning("Vector store is empty")
            return []

        # Ensure query is 2D array (1, dimension)
        if query_embedding.ndim == 1:
            query_embedding = query_embedding.reshape(1, -1)

        # Ensure float32
        query_embedding = query_embedding.astype(np.float32)

        # Search
        k = min(k, len(self.documents))  # Don't request more than available
        scores, indices = self.index.search(query_embedding, k)

        # Extract results
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx == -1:  # FAISS returns -1 for invalid results
                continue

            # Apply score threshold if provided
            if score_threshold is not None and score < score_threshold:
                continue

            doc = self.documents[idx]
            results.append((doc, float(score)))

        logger.debug(f"Search returned {len(results)} results")
        return results

    def get_document_by_id(self, doc_id: str) -> Optional[Document]:
        """
        Retrieve a document by its ID.

        Args:
            doc_id: Document ID

        Returns:
            Document if found, None otherwise
        """
        idx = self.doc_id_to_idx.get(doc_id)
        if idx is not None:
            return self.documents[idx]
        return None

    def get_all_documents(self) -> List[Document]:
        """Get all documents in the store."""
        return self.documents.copy()

    def get_count(self) -> int:
        """Get the number of documents in the store."""
        return len(self.documents)

    def clear(self) -> None:
        """Clear all documents from the store."""
        self.index.reset()
        self.documents = []
        self.doc_id_to_idx = {}
        logger.info("Cleared vector store")

    def save(self, path: Path) -> None:
        """
        Save vector store to disk.

        Args:
            path: Directory path to save to
        """
        path.mkdir(parents=True, exist_ok=True)

        # Save FAISS index
        index_path = path / "index.faiss"
        faiss.write_index(self.index, str(index_path))

        # Save documents
        docs_path = path / "documents.pkl"
        with open(docs_path, "wb") as f:
            pickle.dump(self.documents, f)

        # Save metadata
        metadata_path = path / "metadata.json"
        metadata = {
            "dimension": self.dimension,
            "num_documents": len(self.documents),
            "doc_id_to_idx": self.doc_id_to_idx,
        }
        with open(metadata_path, "w") as f:
            json.dump(metadata, f, indent=2)

        logger.info(f"Saved vector store to {path}")

    @classmethod
    def load(cls, path: Path) -> "FAISSVectorStore":
        """
        Load vector store from disk.

        Args:
            path: Directory path to load from

        Returns:
            Loaded vector store
        """
        # Load metadata
        metadata_path = path / "metadata.json"
        with open(metadata_path, "r") as f:
            metadata = json.load(f)

        # Create instance
        store = cls(dimension=metadata["dimension"])

        # Load FAISS index
        index_path = path / "index.faiss"
        store.index = faiss.read_index(str(index_path))

        # Load documents
        docs_path = path / "documents.pkl"
        with open(docs_path, "rb") as f:
            store.documents = pickle.load(f)

        # Restore mapping
        store.doc_id_to_idx = metadata["doc_id_to_idx"]

        logger.info(f"Loaded vector store from {path} with {len(store.documents)} documents")
        return store

    def get_stats(self) -> Dict:
        """
        Get statistics about the vector store.

        Returns:
            Dictionary with store statistics
        """
        return {
            "dimension": self.dimension,
            "num_documents": len(self.documents),
            "index_size": self.index.ntotal,
        }
