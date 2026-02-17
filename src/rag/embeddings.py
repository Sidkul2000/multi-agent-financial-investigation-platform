"""
Embedding model for generating vector representations of text.

Uses BGE (BAAI General Embedding) models for high-quality embeddings.
"""

import logging
from typing import List

import numpy as np
from sentence_transformers import SentenceTransformer

from src.config import settings

logger = logging.getLogger(__name__)


class EmbeddingModel:
    """
    Wrapper for BGE embedding model.

    Uses sentence-transformers library with BGE-small-en-v1.5 by default.
    Generates 384-dimensional embeddings for text.
    """

    def __init__(self, model_name: str = None):
        """
        Initialize the embedding model.

        Args:
            model_name: Name of the model to use (defaults to settings.EMBEDDING_MODEL)
        """
        self.model_name = model_name or settings.embedding_model
        self.dimension = settings.embedding_dimension

        logger.info(f"Loading embedding model: {self.model_name}")
        try:
            self.model = SentenceTransformer(self.model_name)
            logger.info(f"Loaded embedding model with dimension: {self.dimension}")
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            raise

    def embed_text(self, text: str) -> np.ndarray:
        """
        Generate embedding for a single text.

        Args:
            text: Text to embed

        Returns:
            Embedding vector as numpy array
        """
        if not text or not text.strip():
            logger.warning("Empty text provided for embedding")
            return np.zeros(self.dimension, dtype=np.float32)

        try:
            embedding = self.model.encode(text, convert_to_numpy=True, normalize_embeddings=True)
            return embedding.astype(np.float32)
        except Exception as e:
            logger.error(f"Error generating embedding: {e}")
            raise

    def embed_batch(self, texts: List[str], batch_size: int = 32) -> np.ndarray:
        """
        Generate embeddings for a batch of texts.

        Args:
            texts: List of texts to embed
            batch_size: Batch size for processing (default: 32)

        Returns:
            Array of embeddings with shape (len(texts), dimension)
        """
        if not texts:
            logger.warning("Empty text list provided for embedding")
            return np.zeros((0, self.dimension), dtype=np.float32)

        try:
            logger.info(f"Embedding {len(texts)} texts with batch size {batch_size}")
            embeddings = self.model.encode(
                texts,
                batch_size=batch_size,
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=len(texts) > 100,
            )
            return embeddings.astype(np.float32)
        except Exception as e:
            logger.error(f"Error generating batch embeddings: {e}")
            raise

    def embed_query(self, query: str) -> np.ndarray:
        """
        Generate embedding for a search query.

        Some models use different prompts for queries vs documents.
        For BGE, we add the query instruction prefix.

        Args:
            query: Search query

        Returns:
            Query embedding vector
        """
        # BGE models recommend adding instruction for queries
        query_with_instruction = f"Represent this query for retrieval: {query}"
        return self.embed_text(query_with_instruction)

    def similarity(self, embedding1: np.ndarray, embedding2: np.ndarray) -> float:
        """
        Calculate cosine similarity between two embeddings.

        Args:
            embedding1: First embedding vector
            embedding2: Second embedding vector

        Returns:
            Cosine similarity score (0-1)
        """
        # Since embeddings are normalized, dot product = cosine similarity
        return float(np.dot(embedding1, embedding2))

    def batch_similarity(self, query_embedding: np.ndarray, embeddings: np.ndarray) -> np.ndarray:
        """
        Calculate similarity between a query and multiple embeddings.

        Args:
            query_embedding: Query embedding vector (shape: dimension)
            embeddings: Document embeddings (shape: n_docs, dimension)

        Returns:
            Similarity scores (shape: n_docs)
        """
        # Matrix multiplication: (1, dim) @ (dim, n_docs) = (1, n_docs)
        similarities = np.dot(embeddings, query_embedding)
        return similarities

    def get_dimension(self) -> int:
        """Get the embedding dimension."""
        return self.dimension

    def get_model_name(self) -> str:
        """Get the model name."""
        return self.model_name
