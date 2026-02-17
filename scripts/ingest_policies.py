"""
Policy Document Ingestion Script.

Loads policy documents from a directory, generates embeddings,
and builds a FAISS vector index for semantic search.

Usage:
    python scripts/ingest_policies.py
    python scripts/ingest_policies.py --policy-dir data/policies --output data/indices/policy_index
    python scripts/ingest_policies.py --chunk-size 1024 --chunk-overlap 100
"""

import argparse
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import settings
from src.rag import EmbeddingModel, PolicyRetriever


def ingest_policies(
    policy_dir: Path,
    output_dir: Path,
    chunk_size: int = 512,
    chunk_overlap: int = 50,
) -> None:
    """
    Ingest policy documents and build vector index.

    Args:
        policy_dir: Directory containing policy documents
        output_dir: Directory to save the vector index
        chunk_size: Size of document chunks
        chunk_overlap: Overlap between chunks
    """
    print(f"Ingesting policy documents from {policy_dir}")
    print(f"Output directory: {output_dir}")
    print(f"Chunk size: {chunk_size}, Overlap: {chunk_overlap}")
    print("=" * 60)

    # Check if policy directory exists
    if not policy_dir.exists():
        print(f"Error: Policy directory not found: {policy_dir}")
        print("Please create the directory and add policy documents (.txt, .md files)")
        sys.exit(1)

    # Check if directory has any files
    files = list(policy_dir.rglob("*.[tm][xd]*"))  # Matches .txt, .md, .markdown
    if not files:
        print(f"Warning: No policy documents found in {policy_dir}")
        print("Please add .txt or .md files to the directory")
        sys.exit(1)

    print(f"Found {len(files)} policy files")
    for file in files[:5]:  # Show first 5
        print(f"  - {file.name}")
    if len(files) > 5:
        print(f"  ... and {len(files) - 5} more")
    print()

    # Initialize retriever
    print("Initializing embedding model...")
    embedding_model = EmbeddingModel()
    print(f"Loaded model: {embedding_model.get_model_name()}")
    print(f"Embedding dimension: {embedding_model.get_dimension()}")
    print()

    retriever = PolicyRetriever(embedding_model=embedding_model)

    # Index documents
    print("Loading and indexing documents...")
    num_docs = retriever.index_directory(
        directory_path=policy_dir,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    if num_docs == 0:
        print("Error: No documents were indexed")
        sys.exit(1)

    print(f"Successfully indexed {num_docs} document chunks")
    print()

    # Get stats
    stats = retriever.get_stats()
    print("Vector store statistics:")
    print(f"  Documents: {stats['num_documents']}")
    print(f"  Dimension: {stats['dimension']}")
    print(f"  Index size: {stats['index_size']}")
    print()

    # Save index
    print(f"Saving vector index to {output_dir}...")
    retriever.save(output_dir)
    print("Saved successfully!")
    print()

    # Test retrieval
    print("Testing retrieval with sample query...")
    test_query = "What are the regulations for large transactions?"
    results = retriever.retrieve(test_query, k=3)

    print(f"Query: \"{test_query}\"")
    print(f"Found {len(results)} relevant documents:")
    for result in results:
        print(f"  [{result.rank}] {result.get_citation()} (score: {result.score:.3f})")
        print(f"      {result.text[:100]}...")
    print()

    print("=" * 60)
    print("Policy ingestion complete!")
    print(f"Vector index saved to: {output_dir}")
    print()
    print("You can now use the RAG system in your agents:")
    print("  from src.rag import PolicyRetriever")
    print("  retriever = PolicyRetriever()")
    print(f"  retriever.load(Path('{output_dir}'))")
    print("  results = retriever.retrieve('your query')")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Ingest policy documents and build vector index"
    )
    parser.add_argument(
        "--policy-dir",
        type=Path,
        default=Path(settings.policies_dir),
        help=f"Directory containing policy documents (default: {settings.policies_dir})",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(settings.vector_db_path),
        help=f"Output directory for vector index (default: {settings.vector_db_path})",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=512,
        help="Size of document chunks in characters (default: 512)",
    )
    parser.add_argument(
        "--chunk-overlap",
        type=int,
        default=50,
        help="Overlap between consecutive chunks (default: 50)",
    )

    args = parser.parse_args()

    ingest_policies(
        policy_dir=args.policy_dir,
        output_dir=args.output,
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
    )


if __name__ == "__main__":
    main()
