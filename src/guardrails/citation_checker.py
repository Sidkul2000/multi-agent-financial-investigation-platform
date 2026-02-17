"""
Citation Checker Module.

Validates that all policy citations are accurate and properly formatted.
"""

import logging
import re
from typing import Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class CitationValidation(BaseModel):
    """Citation validation result."""

    violation_type: str = Field(..., description="Type of violation")
    citation: str = Field(..., description="Citation text")
    is_valid: bool = Field(..., description="Whether citation is valid")
    issues: List[str] = Field(default_factory=list, description="Issues found")
    score: float = Field(..., description="Citation quality score 0-1", ge=0.0, le=1.0)


class CitationReport(BaseModel):
    """Complete citation validation report."""

    total_citations: int = Field(..., description="Total citations checked")
    valid_citations: int = Field(..., description="Valid citations")
    invalid_citations: int = Field(..., description="Invalid citations")
    average_quality: float = Field(..., description="Average citation quality", ge=0.0, le=1.0)
    validations: List[CitationValidation] = Field(..., description="Individual validations")
    passed: bool = Field(..., description="Whether all citations are acceptable")


class CitationChecker:
    """
    Validates policy citations for accuracy and completeness.

    Ensures all policy violations have proper citations with:
    - Source document reference
    - Section/article number
    - Relevant text excerpt
    """

    # Citation format patterns
    CITATION_PATTERNS = [
        # Format: "Policy Name, Section X.Y: excerpt"
        r'(?P<policy>[^,]+),\s*(?:Section|Article|Para)\s*(?P<section>[\d.]+):\s*(?P<excerpt>.+)',
        # Format: "Policy Name (Section X.Y)"
        r'(?P<policy>[^(]+)\s*\((?:Section|Article|Para)\s*(?P<section>[\d.]+)\)',
        # Format: "[Policy Name] Section X.Y"
        r'\[(?P<policy>[^\]]+)\]\s*(?:Section|Article|Para)\s*(?P<section>[\d.]+)',
    ]

    # Minimum quality requirements
    MIN_POLICY_NAME_LENGTH = 5
    MIN_EXCERPT_LENGTH = 20
    MIN_CITATION_QUALITY = 0.6

    def __init__(self):
        """Initialize citation checker."""
        self.compiled_patterns = [re.compile(p) for p in self.CITATION_PATTERNS]

    def check_citations(
        self,
        policy_violations: List[Dict],
        compliance_citations: List[Dict],
    ) -> CitationReport:
        """
        Check all citations for quality and accuracy.

        Args:
            policy_violations: List of policy violations
            compliance_citations: List of compliance citations

        Returns:
            CitationReport with validation results
        """
        logger.info(f"[CitationChecker] Checking {len(policy_violations)} citations")

        validations = []

        for violation in policy_violations:
            validation = self._validate_citation(violation)
            validations.append(validation)

        # Calculate metrics
        total_citations = len(validations)
        valid_citations = sum(1 for v in validations if v.is_valid)
        invalid_citations = total_citations - valid_citations

        if total_citations > 0:
            average_quality = sum(v.score for v in validations) / total_citations
        else:
            average_quality = 0.0

        # Determine if passed
        passed = (
            invalid_citations == 0 and
            average_quality >= self.MIN_CITATION_QUALITY
        )

        report = CitationReport(
            total_citations=total_citations,
            valid_citations=valid_citations,
            invalid_citations=invalid_citations,
            average_quality=average_quality,
            validations=validations,
            passed=passed,
        )

        logger.info(
            f"[CitationChecker] Complete: valid={valid_citations}/{total_citations}, "
            f"quality={average_quality:.3f}"
        )

        return report

    def _validate_citation(self, violation: Dict) -> CitationValidation:
        """Validate a single citation."""
        violation_type = violation.get("violation_type", "Unknown")
        citation = violation.get("policy_citation", "")

        issues = []
        score = 1.0

        # Check 1: Citation exists
        if not citation or citation == "unknown":
            issues.append("Missing citation")
            score -= 1.0
            return CitationValidation(
                violation_type=violation_type,
                citation=citation,
                is_valid=False,
                issues=issues,
                score=max(score, 0.0),
            )

        # Check 2: Citation format
        format_match = None
        for pattern in self.compiled_patterns:
            match = pattern.search(citation)
            if match:
                format_match = match
                break

        if not format_match:
            issues.append("Citation format not recognized (should include policy name and section)")
            score -= 0.3

        # Check 3: Policy name length
        if format_match:
            policy_name = format_match.group("policy")
            if len(policy_name.strip()) < self.MIN_POLICY_NAME_LENGTH:
                issues.append(f"Policy name too short: '{policy_name}'")
                score -= 0.2

        # Check 4: Section reference
        if format_match and "section" in format_match.groupdict():
            section = format_match.group("section")
            if not section or not re.match(r'[\d.]+', section):
                issues.append(f"Invalid section reference: '{section}'")
                score -= 0.2

        # Check 5: Excerpt length (if present)
        if format_match and "excerpt" in format_match.groupdict():
            excerpt = format_match.group("excerpt")
            if excerpt and len(excerpt.strip()) < self.MIN_EXCERPT_LENGTH:
                issues.append("Policy excerpt too short (should be at least 20 characters)")
                score -= 0.2

        # Check 6: Overall citation length
        if len(citation) < 30:
            issues.append("Citation too short (should provide specific policy reference)")
            score -= 0.1

        # Determine validity
        is_valid = len(issues) == 0 and score >= self.MIN_CITATION_QUALITY

        return CitationValidation(
            violation_type=violation_type,
            citation=citation,
            is_valid=is_valid,
            issues=issues,
            score=max(score, 0.0),
        )

    def extract_policy_references(self, citation: str) -> Optional[Tuple[str, str]]:
        """
        Extract policy name and section from citation.

        Args:
            citation: Citation text

        Returns:
            Tuple of (policy_name, section) or None if not found
        """
        for pattern in self.compiled_patterns:
            match = pattern.search(citation)
            if match:
                policy = match.group("policy").strip()
                section = match.group("section") if "section" in match.groupdict() else ""
                return (policy, section)
        return None

    def suggest_citation_format(self, policy_name: str, section: str, excerpt: str = "") -> str:
        """
        Suggest properly formatted citation.

        Args:
            policy_name: Name of policy document
            section: Section/article number
            excerpt: Optional text excerpt

        Returns:
            Properly formatted citation
        """
        if excerpt:
            return f"{policy_name}, Section {section}: {excerpt}"
        else:
            return f"{policy_name}, Section {section}"
