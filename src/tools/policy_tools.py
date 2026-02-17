"""
Policy search and compliance tools.

RAG-powered tools for policy document retrieval.
"""

from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

from src.config import settings
from src.rag import PolicyRetriever

from .base import BaseTool, ToolResult
from .registry import register_tool


# Global retriever instance (loaded once)
_policy_retriever: Optional[PolicyRetriever] = None


def get_policy_retriever() -> PolicyRetriever:
    """
    Get or initialize the policy retriever.

    Returns:
        PolicyRetriever instance
    """
    global _policy_retriever

    if _policy_retriever is None:
        _policy_retriever = PolicyRetriever()

        # Try to load pre-built index
        index_path = Path(settings.vector_db_path)
        if index_path.exists():
            _policy_retriever.load(index_path)
        # If index doesn't exist, it will be empty until ingest_policies.py is run

    return _policy_retriever


# Pydantic schemas
class SearchPolicyArgs(BaseModel):
    """Arguments for policy search."""

    query: str = Field(..., description="Search query for policy documents")
    k: int = Field(default=5, description="Number of results to return", ge=1, le=20)
    score_threshold: float = Field(
        default=0.5,
        description="Minimum relevance score (0-1)",
        ge=0.0,
        le=1.0,
    )


@register_tool
class SearchPolicyTool(BaseTool):
    """
    Search policy documents using RAG.

    Performs semantic search over policy corpus and returns relevant excerpts
    with citations for compliance checking.
    """

    name = "search_policy"
    description = (
        "Search policy documents for compliance requirements, regulations, "
        "and guidelines. Returns relevant policy excerpts with citations."
    )
    args_schema = SearchPolicyArgs
    category = "policy"

    def _execute(
        self,
        query: str,
        k: int = 5,
        score_threshold: float = 0.5,
    ) -> ToolResult:
        """Execute the tool."""
        try:
            retriever = get_policy_retriever()

            # Check if retriever has documents
            stats = retriever.get_stats()
            if stats.get("num_documents", 0) == 0:
                return ToolResult(
                    success=False,
                    error="Policy index is empty. Please run: python scripts/ingest_policies.py",
                    metadata={"stats": stats},
                )

            # Retrieve relevant policies
            results = retriever.retrieve(
                query=query,
                k=k,
                score_threshold=score_threshold,
            )

            if not results:
                return ToolResult(
                    success=True,
                    result=[],
                    metadata={
                        "query": query,
                        "message": "No relevant policies found matching the query",
                    },
                )

            # Format results with citations
            formatted_results = []
            for result in results:
                formatted_results.append({
                    "text": result.text,
                    "citation": result.get_citation(),
                    "score": round(result.score, 4),
                    "rank": result.rank,
                    "source": result.source,
                    "section": result.section,
                })

            return ToolResult(
                success=True,
                result=formatted_results,
                metadata={
                    "query": query,
                    "num_results": len(results),
                    "k": k,
                    "score_threshold": score_threshold,
                },
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Policy search failed: {str(e)}",
                metadata={"query": query},
            )
