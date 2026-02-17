"""
RAG System Test Script.

Tests the complete RAG pipeline: document loading, embedding generation,
vector search, and citation tracking.

Usage:
    python scripts/test_rag_system.py
    python scripts/test_rag_system.py --policy-dir data/policies
"""

import argparse
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import settings
from src.rag import DocumentLoader, EmbeddingModel, FAISSVectorStore, PolicyRetriever


def test_document_loader():
    """Test document loading and chunking."""
    print("=" * 60)
    print("TEST 1: Document Loader")
    print("=" * 60)

    loader = DocumentLoader(chunk_size=512, chunk_overlap=50)

    # Test loading from string
    test_text = """
    # Test Policy

    ## Section 1
    This is a test policy document. It contains multiple sections
    that will be chunked and indexed.

    ## Section 2
    This section discusses important compliance requirements.
    """

    docs = loader.load_from_string(test_text, metadata={"source": "test"})
    print(f"[OK] Loaded {len(docs)} chunks from test string")

    for i, doc in enumerate(docs):
        print(f"  Chunk {i+1}: {len(doc.text)} characters")

    print()
    return True


def test_embedding_model():
    """Test embedding generation."""
    print("=" * 60)
    print("TEST 2: Embedding Model")
    print("=" * 60)

    print("Loading embedding model...")
    model = EmbeddingModel()
    print(f"[OK] Loaded model: {model.get_model_name()}")
    print(f"[OK] Dimension: {model.get_dimension()}")

    # Test single embedding
    text = "This is a test sentence for embedding generation."
    embedding = model.embed_text(text)
    print(f"[OK] Generated embedding shape: {embedding.shape}")

    # Test batch embedding
    texts = [
        "First test sentence.",
        "Second test sentence.",
        "Third test sentence.",
    ]
    embeddings = model.embed_batch(texts)
    print(f"[OK] Generated batch embeddings shape: {embeddings.shape}")

    # Test similarity
    query = "Test sentence for similarity."
    query_emb = model.embed_query(query)
    text_emb = model.embed_text(texts[0])
    similarity = model.similarity(query_emb, text_emb)
    print(f"[OK] Similarity score: {similarity:.4f}")

    print()
    return True


def test_vector_store():
    """Test FAISS vector store."""
    print("=" * 60)
    print("TEST 3: FAISS Vector Store")
    print("=" * 60)

    from src.rag.document_loader import Document
    import numpy as np

    # Create test documents
    docs = [
        Document("Document about fraud detection.", metadata={"topic": "fraud"}),
        Document("Document about money laundering.", metadata={"topic": "aml"}),
        Document("Document about KYC requirements.", metadata={"topic": "kyc"}),
    ]

    # Generate random embeddings for testing
    dimension = 384
    embeddings = np.random.randn(len(docs), dimension).astype(np.float32)

    # Normalize embeddings
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    embeddings = embeddings / norms

    # Create and populate vector store
    store = FAISSVectorStore(dimension=dimension)
    store.add_documents(docs, embeddings)
    print(f"[OK] Added {len(docs)} documents to vector store")

    # Test search
    query_embedding = np.random.randn(dimension).astype(np.float32)
    query_embedding = query_embedding / np.linalg.norm(query_embedding)

    results = store.search(query_embedding, k=2)
    print(f"[OK] Search returned {len(results)} results")

    for doc, score in results:
        print(f"  - {doc.text[:50]}... (score: {score:.4f})")

    # Test stats
    stats = store.get_stats()
    print(f"[OK] Vector store stats: {stats}")

    print()
    return True


def test_full_pipeline(policy_dir: Path):
    """Test complete RAG pipeline."""
    print("=" * 60)
    print("TEST 4: Complete RAG Pipeline")
    print("=" * 60)

    if not policy_dir.exists():
        print(f"[SKIP] Policy directory not found: {policy_dir}")
        print("Please run: python scripts/ingest_policies.py")
        return False

    # Initialize retriever
    print("Initializing retriever...")
    retriever = PolicyRetriever()

    # Index documents
    print(f"Loading documents from {policy_dir}...")
    num_docs = retriever.index_directory(policy_dir, chunk_size=512, chunk_overlap=50)

    if num_docs == 0:
        print("[SKIP] No documents found in policy directory")
        return False

    print(f"[OK] Indexed {num_docs} document chunks")

    # Get stats
    stats = retriever.get_stats()
    print(f"[OK] Stats: {stats}")
    print()

    # Test queries
    test_queries = [
        "What are the transaction limits for high-risk transactions?",
        "What documentation is required for customer verification?",
        "When should a Suspicious Activity Report be filed?",
        "What are the requirements for beneficial ownership identification?",
    ]

    for i, query in enumerate(test_queries, 1):
        print(f"Query {i}: {query}")
        results = retriever.retrieve(query, k=3, score_threshold=0.3)

        if results:
            print(f"[OK] Found {len(results)} relevant documents:")
            for result in results:
                print(f"  [{result.rank}] {result.get_citation()} (score: {result.score:.3f})")
                print(f"      {result.text[:100]}...")
        else:
            print("[WARN] No relevant documents found")
        print()

    # Test context formatting
    print("Testing context formatting for LLM...")
    query = "What is enhanced due diligence?"
    context, citations = retriever.retrieve_with_context(query, k=2, score_threshold=0.3)

    print(f"[OK] Generated context ({len(context)} characters)")
    print(f"[OK] Generated {len(citations)} citations")
    print()

    print("Sample context:")
    print(context[:500] + "..." if len(context) > 500 else context)
    print()

    return True


def main():
    """Run all tests."""
    parser = argparse.ArgumentParser(description="Test RAG system components")
    parser.add_argument(
        "--policy-dir",
        type=Path,
        default=Path(settings.policies_dir),
        help=f"Directory containing policy documents (default: {settings.policies_dir})",
    )

    args = parser.parse_args()

    print("\n" + "=" * 60)
    print("RAG SYSTEM TESTS")
    print("=" * 60 + "\n")

    results = []

    # Run tests
    results.append(("Document Loader", test_document_loader()))
    results.append(("Embedding Model", test_embedding_model()))
    results.append(("Vector Store", test_vector_store()))
    results.append(("Full Pipeline", test_full_pipeline(args.policy_dir)))

    # Print summary
    print("=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for test_name, result in results:
        status = "[OK] PASSED" if result else "[FAIL] FAILED"
        print(f"{test_name:30s} {status}")

    print("=" * 60)
    print(f"Results: {passed}/{total} tests passed")
    print("=" * 60)

    if passed == total:
        print("\n[OK] All tests passed!")
        sys.exit(0)
    else:
        print(f"\n[WARN] {total - passed} test(s) failed or skipped!")
        sys.exit(1)


if __name__ == "__main__":
    main()
