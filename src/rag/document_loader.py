"""
Document loader for policy documents.

Supports loading from various formats: TXT, PDF, DOCX, Markdown.
Chunks documents into manageable pieces for embedding.
"""

import hashlib
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class Document:
    """
    Represents a document chunk with metadata.

    Used for storing and retrieving policy document fragments.
    """

    def __init__(
        self,
        text: str,
        metadata: Optional[Dict] = None,
        doc_id: Optional[str] = None,
    ):
        """
        Initialize a document.

        Args:
            text: Document text content
            metadata: Optional metadata (source file, page number, section, etc.)
            doc_id: Optional unique ID (will be generated if not provided)
        """
        self.text = text
        self.metadata = metadata or {}
        self.doc_id = doc_id or self._generate_id(text)

    def _generate_id(self, text: str) -> str:
        """Generate a unique ID based on text content."""
        return hashlib.md5(text.encode()).hexdigest()

    def __repr__(self) -> str:
        return f"Document(id={self.doc_id[:8]}..., text_length={len(self.text)})"

    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            "id": self.doc_id,
            "text": self.text,
            "metadata": self.metadata,
        }


class DocumentLoader:
    """
    Loads and chunks policy documents for RAG system.

    Supports multiple file formats and intelligent chunking strategies.
    """

    def __init__(
        self,
        chunk_size: int = 512,
        chunk_overlap: int = 50,
    ):
        """
        Initialize document loader.

        Args:
            chunk_size: Target size for document chunks (in characters)
            chunk_overlap: Overlap between consecutive chunks (in characters)
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def load_text_file(self, file_path: Path) -> List[Document]:
        """
        Load a plain text file.

        Args:
            file_path: Path to text file

        Returns:
            List of document chunks
        """
        logger.info(f"Loading text file: {file_path}")

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                text = f.read()

            metadata = {
                "source": str(file_path),
                "filename": file_path.name,
                "type": "text",
            }

            return self.chunk_text(text, metadata)
        except Exception as e:
            logger.error(f"Error loading text file {file_path}: {e}")
            raise

    def load_markdown_file(self, file_path: Path) -> List[Document]:
        """
        Load a markdown file.

        Preserves section structure by chunking at heading boundaries.

        Args:
            file_path: Path to markdown file

        Returns:
            List of document chunks
        """
        logger.info(f"Loading markdown file: {file_path}")

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                text = f.read()

            # Split by markdown headings
            sections = re.split(r'\n(#{1,6}\s+.+)\n', text)

            documents = []
            current_heading = ""
            current_text = ""

            for i, section in enumerate(sections):
                if re.match(r'^#{1,6}\s+', section):
                    # This is a heading
                    if current_text:
                        # Save previous section
                        metadata = {
                            "source": str(file_path),
                            "filename": file_path.name,
                            "type": "markdown",
                            "section": current_heading,
                        }
                        docs = self.chunk_text(current_text, metadata)
                        documents.extend(docs)

                    current_heading = section.strip()
                    current_text = section + "\n"
                else:
                    current_text += section

            # Add final section
            if current_text:
                metadata = {
                    "source": str(file_path),
                    "filename": file_path.name,
                    "type": "markdown",
                    "section": current_heading,
                }
                docs = self.chunk_text(current_text, metadata)
                documents.extend(docs)

            logger.info(f"Loaded {len(documents)} chunks from markdown file")
            return documents

        except Exception as e:
            logger.error(f"Error loading markdown file {file_path}: {e}")
            raise

    def load_directory(self, directory_path: Path) -> List[Document]:
        """
        Load all supported documents from a directory.

        Args:
            directory_path: Path to directory

        Returns:
            List of all document chunks
        """
        logger.info(f"Loading documents from directory: {directory_path}")

        supported_extensions = {".txt", ".md", ".markdown"}
        documents = []

        for file_path in directory_path.rglob("*"):
            if file_path.is_file() and file_path.suffix.lower() in supported_extensions:
                try:
                    if file_path.suffix.lower() in {".md", ".markdown"}:
                        docs = self.load_markdown_file(file_path)
                    else:
                        docs = self.load_text_file(file_path)

                    documents.extend(docs)
                    logger.info(f"Loaded {len(docs)} chunks from {file_path.name}")
                except Exception as e:
                    logger.warning(f"Failed to load {file_path}: {e}")
                    continue

        logger.info(f"Total documents loaded: {len(documents)}")
        return documents

    def chunk_text(self, text: str, metadata: Dict) -> List[Document]:
        """
        Split text into overlapping chunks.

        Args:
            text: Text to chunk
            metadata: Metadata to attach to each chunk

        Returns:
            List of document chunks
        """
        if not text or not text.strip():
            return []

        # Clean text
        text = text.strip()

        # If text is shorter than chunk size, return as single document
        if len(text) <= self.chunk_size:
            return [Document(text=text, metadata=metadata)]

        chunks = []
        start = 0

        while start < len(text):
            end = start + self.chunk_size

            # If this is not the last chunk, try to break at a sentence boundary
            if end < len(text):
                # Look for sentence endings near the chunk boundary
                sentence_end = max(
                    text.rfind(". ", start, end),
                    text.rfind(".\n", start, end),
                    text.rfind("! ", start, end),
                    text.rfind("? ", start, end),
                )

                if sentence_end > start + self.chunk_size // 2:
                    # Found a good break point
                    end = sentence_end + 1

            chunk_text = text[start:end].strip()

            if chunk_text:
                chunk_metadata = metadata.copy()
                chunk_metadata["chunk_index"] = len(chunks)
                chunk_metadata["start_char"] = start
                chunk_metadata["end_char"] = end

                chunks.append(Document(text=chunk_text, metadata=chunk_metadata))

            # Move to next chunk with overlap
            start = end - self.chunk_overlap

        logger.debug(f"Created {len(chunks)} chunks from text of length {len(text)}")
        return chunks

    def load_from_string(self, text: str, metadata: Optional[Dict] = None) -> List[Document]:
        """
        Load document from a string.

        Args:
            text: Document text
            metadata: Optional metadata

        Returns:
            List of document chunks
        """
        metadata = metadata or {"type": "string"}
        return self.chunk_text(text, metadata)
