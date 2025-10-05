"""RAG service: orchestrate KG and vector search, synthesize answers."""

import spacy
from sentence_transformers import SentenceTransformer
from src.agents.kg import get_kg_client
from src.agents.vector import get_vector_client
from src.services.scoring import calculate_score
from src.services.llm import synthesize_answer
from src.shared.models import ChatbotRequest, ChatbotResponse
from src.shared.config import settings
from src.shared.observability import logger, rag_queries, rag_confidence_score


# Load models
nlp_model = None
embedding_model = None


def get_nlp():
    """Get spaCy model."""
    global nlp_model
    if nlp_model is None:
        nlp_model = spacy.load("en_core_web_sm")
    return nlp_model


def get_embedder():
    """Get embedding model."""
    global embedding_model
    if embedding_model is None:
        embedding_model = SentenceTransformer(settings.embedding_model)
    return embedding_model


def extract_entities(question: str) -> list:
    """Extract entities from user question."""
    nlp = get_nlp()
    doc = nlp(question)
    entities = [ent.text for ent in doc.ents]

    # Also extract key nouns if no entities found
    if not entities:
        entities = [token.text for token in doc if token.pos_ in ['NOUN', 'PROPN']]

    return entities[:10]  # Limit to 10


def extract_sources(kg_facts: list, vector_results: list) -> list:
    """Extract unique source IDs from facts and passages."""
    sources = set()

    for fact in kg_facts:
        if 'source_video' in fact:
            sources.add(fact['source_video'])

    for result in vector_results:
        sources.add(result.id)

    return list(sources)


async def ask_question(request: ChatbotRequest) -> ChatbotResponse:
    """
    Answer user question using RAG pipeline.

    Args:
        request: Chatbot request with question

    Returns:
        ChatbotResponse with answer, sources, and score
    """
    question = request.question
    max_results = request.max_results

    logger.info("rag_query_started", question=question)

    try:
        # 1. Extract entities from question
        entities = extract_entities(question)
        logger.debug("entities_extracted", entities=entities)

        # 2. Query Knowledge Graph
        kg_client = get_kg_client()
        kg_facts = kg_client.query_facts(entities) if entities else []
        logger.debug("kg_facts_retrieved", count=len(kg_facts))

        # 3. Query Vector DB
        embedder = get_embedder()
        query_embedding = embedder.encode(question)

        vector_client = get_vector_client()
        vector_results = vector_client.search(
            query_vector=query_embedding.tolist(),
            limit=max_results
        )
        logger.debug("vector_results_retrieved", count=len(vector_results))

        # 4. Calculate confidence score
        score = calculate_score(kg_facts, vector_results)
        rag_confidence_score.observe(score)
        logger.debug("score_calculated", score=score)

        # 5. Synthesize answer with LLM
        answer = await synthesize_answer(
            question=question,
            kg_facts=kg_facts,
            vector_passages=vector_results
        )

        # 6. Extract sources
        sources = extract_sources(kg_facts, vector_results)

        rag_queries.labels(status='success').inc()

        logger.info(
            "rag_query_completed",
            question=question,
            score=score,
            kg_facts=len(kg_facts),
            vector_results=len(vector_results)
        )

        return ChatbotResponse(
            answer=answer,
            sources=sources,
            score=score,
            kg_facts=[dict(f) for f in kg_facts],
            vector_passages=[
                {
                    'id': r.id,
                    'score': r.score,
                    'text': r.payload.get('text', '')
                }
                for r in vector_results
            ]
        )

    except Exception as e:
        rag_queries.labels(status='failure').inc()
        logger.error("rag_query_failed", question=question, error=str(e))

        return ChatbotResponse(
            answer=f"Sorry, I encountered an error processing your question: {str(e)}",
            sources=[],
            score=0.0
        )
