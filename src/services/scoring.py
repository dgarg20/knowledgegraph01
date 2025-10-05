"""Scoring engine for RAG confidence scores."""

from typing import List, Dict, Any


def calculate_kg_support(kg_facts: List[Dict[str, Any]]) -> float:
    """
    Calculate Knowledge Graph support score.

    Args:
        kg_facts: List of facts from KG

    Returns:
        KG support score (0-1)
    """
    if not kg_facts:
        return 0.0

    # Average confidence of facts
    avg_confidence = sum(f.get('confidence', 0.5) for f in kg_facts) / len(kg_facts)

    # Bonus for more facts (diminishing returns)
    fact_count_bonus = min(len(kg_facts) / 10, 1.0)

    # Weighted combination
    kg_support = avg_confidence * (0.7 + 0.3 * fact_count_bonus)

    return min(kg_support, 1.0)


def calculate_vector_support(vector_results: List) -> float:
    """
    Calculate vector similarity support score.

    Args:
        vector_results: List of Qdrant search results

    Returns:
        Vector support score (0-1)
    """
    if not vector_results:
        return 0.0

    # Average similarity score
    avg_similarity = sum(r.score for r in vector_results) / len(vector_results)

    return min(avg_similarity, 1.0)


def calculate_score(kg_facts: List[Dict[str, Any]], vector_results: List) -> float:
    """
    Calculate overall confidence score.

    Formula: score = 0.6 * KG_support + 0.4 * Vector_support

    Args:
        kg_facts: Facts from Knowledge Graph
        vector_results: Results from vector search

    Returns:
        Confidence score (0-1)
    """
    kg_support = calculate_kg_support(kg_facts)
    vector_support = calculate_vector_support(vector_results)

    # Weighted combination
    final_score = 0.6 * kg_support + 0.4 * vector_support

    return round(final_score, 2)


def calculate_detailed_score(kg_facts: List[Dict[str, Any]], vector_results: List) -> Dict[str, Any]:
    """
    Calculate detailed scoring breakdown.

    Args:
        kg_facts: Facts from Knowledge Graph
        vector_results: Results from vector search

    Returns:
        Detailed score breakdown
    """
    kg_support = calculate_kg_support(kg_facts)
    vector_support = calculate_vector_support(vector_results)
    final_score = 0.6 * kg_support + 0.4 * vector_support

    return {
        'kg_support': round(kg_support, 2),
        'vector_support': round(vector_support, 2),
        'fact_count': len(kg_facts),
        'passage_count': len(vector_results),
        'final_score': round(final_score, 2),
        'weights': {
            'kg_weight': 0.6,
            'vector_weight': 0.4
        }
    }
