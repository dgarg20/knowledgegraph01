"""Agent-NLP: Entity extraction and embedding generation."""

import json
import spacy
from pathlib import Path
from typing import List, Dict, Any
from sentence_transformers import SentenceTransformer
from presidio_analyzer import AnalyzerEngine
from openai import AsyncOpenAI
from anthropic import AsyncAnthropic
from src.shared.queue import queue
from src.shared.storage import storage
from src.shared.config import settings
from src.shared.observability import logger, facts_extracted, llm_tokens, llm_errors


# Load models
nlp_model = None
embedding_model = None
pii_analyzer = None
openai_client = None
anthropic_client = None


def get_nlp_model():
    """Lazy load spaCy model."""
    global nlp_model
    if nlp_model is None:
        logger.info("loading_spacy_model")
        nlp_model = spacy.load("en_core_web_sm")
        logger.info("spacy_model_loaded")
    return nlp_model


def get_embedding_model():
    """Lazy load embedding model."""
    global embedding_model
    if embedding_model is None:
        logger.info("loading_embedding_model", model=settings.embedding_model)
        embedding_model = SentenceTransformer(settings.embedding_model)
        logger.info("embedding_model_loaded")
    return embedding_model


def get_pii_analyzer():
    """Lazy load PII analyzer."""
    global pii_analyzer
    if pii_analyzer is None:
        logger.info("loading_pii_analyzer")
        pii_analyzer = AnalyzerEngine()
        logger.info("pii_analyzer_loaded")
    return pii_analyzer


def redact_pii(text: str) -> str:
    """Redact PII from text."""
    try:
        analyzer = get_pii_analyzer()
        results = analyzer.analyze(text=text, language='en')

        # Sort by start position in reverse to maintain indices
        redacted = text
        for result in sorted(results, key=lambda x: x.start, reverse=True):
            redacted = redacted[:result.start] + "[REDACTED]" + redacted[result.end:]

        return redacted
    except Exception as e:
        logger.warning("pii_redaction_failed", error=str(e))
        return text


def get_openai_client():
    """Lazy load OpenAI client."""
    global openai_client
    if openai_client is None and settings.openai_api_key:
        openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
        logger.info("openai_client_initialized")
    return openai_client


def get_anthropic_client():
    """Lazy load Anthropic client."""
    global anthropic_client
    if anthropic_client is None and settings.anthropic_api_key:
        anthropic_client = AsyncAnthropic(api_key=settings.anthropic_api_key)
        logger.info("anthropic_client_initialized")
    return anthropic_client


def extract_entities(text: str) -> list:
    """Extract entities using spaCy."""
    nlp = get_nlp_model()
    doc = nlp(text)
    return [(ent.text, ent.label_) for ent in doc.ents]


async def extract_facts_with_llm(text: str, entities: List[tuple], segment: dict) -> List[Dict[str, Any]]:
    """
    Extract structured facts using LLM (OpenAI or Anthropic).

    Extracts relationships like:
    - PREFERS: Person prefers a technology/tool/approach
    - KNOWS_SKILL: Person has expertise in a topic
    - WORKED_ON: Person worked on a project/company
    - MENTIONED: Person mentioned a concept/topic
    - EXPERIENCED: Person experienced an event/situation

    Args:
        text: Transcript segment text
        entities: List of (entity_text, entity_label) tuples
        segment: Segment metadata with video_id, start, etc.

    Returns:
        List of fact dictionaries
    """
    # Skip if text is too short or no entities
    if len(text.strip()) < settings.extraction_min_text_length or not entities:
        return []

    # Format entities for prompt
    entities_str = ", ".join([f"{e[0]} ({e[1]})" for e in entities[:10]])

    # Build extraction prompt
    prompt = f"""Extract structured facts from this transcript segment. Focus on explicit statements, preferences, skills, and experiences.

Transcript: "{text}"

Entities found: {entities_str}

Extract facts in this JSON format:
{{
  "facts": [
    {{
      "subject": "person or entity name",
      "predicate": "PREFERS|KNOWS_SKILL|WORKED_ON|MENTIONED|EXPERIENCED",
      "object": "the thing they prefer/know/worked on/mentioned",
      "confidence": 0.0-1.0,
      "reasoning": "brief explanation"
    }}
  ]
}}

Rules:
- Only extract facts explicitly stated in the text
- Use PREFERS for preferences (likes, prefers, uses, recommends)
- Use KNOWS_SKILL for demonstrated expertise or learning
- Use WORKED_ON for past/current work or projects
- Use MENTIONED for topics discussed without explicit preference
- Use EXPERIENCED for personal experiences or events
- Confidence should be 0.8+ for explicit statements, 0.5-0.7 for implied
- Return empty list if no clear facts found
- Extract at most 3 facts per segment"""

    try:
        # Call LLM based on provider
        if settings.llm_provider == "openai":
            client = get_openai_client()
            if not client:
                logger.warning("openai_client_not_available_for_extraction")
                return []

            response = await client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are a precise fact extraction system. Extract only explicit facts from text."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,  # Low temperature for consistency
                max_tokens=500,
                response_format={"type": "json_object"}
            )

            result_text = response.choices[0].message.content

            # Track tokens
            llm_tokens.labels(provider='openai', model='gpt-4o-mini', type='prompt').inc(response.usage.prompt_tokens)
            llm_tokens.labels(provider='openai', model='gpt-4o-mini', type='completion').inc(response.usage.completion_tokens)

        elif settings.llm_provider == "anthropic":
            client = get_anthropic_client()
            if not client:
                logger.warning("anthropic_client_not_available_for_extraction")
                return []

            response = await client.messages.create(
                model="claude-3-5-haiku-20241022",  # Fast and cost-effective
                max_tokens=500,
                temperature=0.1,
                system="You are a precise fact extraction system. Extract only explicit facts from text. Always return valid JSON.",
                messages=[{"role": "user", "content": prompt}]
            )

            result_text = response.content[0].text

            # Track tokens
            llm_tokens.labels(provider='anthropic', model='claude-haiku', type='prompt').inc(response.usage.input_tokens)
            llm_tokens.labels(provider='anthropic', model='claude-haiku', type='completion').inc(response.usage.output_tokens)

        else:
            logger.warning("unsupported_llm_provider_for_extraction", provider=settings.llm_provider)
            return []

        # Parse LLM response
        try:
            result = json.loads(result_text)
            extracted_facts = result.get('facts', [])
        except json.JSONDecodeError as e:
            logger.error("failed_to_parse_llm_response", error=str(e), response=result_text[:200])
            return []

        # Convert to our fact format
        facts = []
        for fact in extracted_facts[:settings.extraction_max_facts_per_segment]:
            if all(k in fact for k in ['subject', 'predicate', 'object', 'confidence']):
                facts.append({
                    's': fact['subject'],
                    'p': fact['predicate'],
                    'o': fact['object'],
                    'confidence': min(max(fact['confidence'], 0.0), 1.0),  # Clamp to 0-1
                    'ts': segment['start'],
                    'quote': text[:300],  # Store more context for verification
                    'source_video': segment['video_id'],
                    'reasoning': fact.get('reasoning', '')
                })

        logger.debug(
            "facts_extracted_with_llm",
            video_id=segment['video_id'],
            segment_seq=segment.get('seq', 0),
            facts_count=len(facts)
        )

        return facts

    except Exception as e:
        llm_errors.labels(provider=settings.llm_provider, error_type=type(e).__name__).inc()
        logger.error("llm_fact_extraction_failed", error=str(e), provider=settings.llm_provider)
        return []


async def extract_facts_simple(text: str, entities: list, segment: dict) -> list:
    """
    Fallback: Simple heuristic-based fact extraction.

    Used when LLM is not available or fails.
    """
    facts = []

    # Simple heuristic: if entity is PERSON and text contains preference keywords
    preference_keywords = ['prefer', 'like', 'love', 'favorite', 'use', 'work with']

    for entity_text, entity_label in entities:
        if entity_label == 'PERSON':
            text_lower = text.lower()
            for keyword in preference_keywords:
                if keyword in text_lower:
                    # Extract potential preference
                    facts.append({
                        's': entity_text,
                        'p': 'PREFERS',
                        'o': 'Unknown',
                        'confidence': 0.4,  # Low confidence for heuristic
                        'ts': segment['start'],
                        'quote': text[:200],
                        'source_video': segment['video_id']
                    })
                    break

    return facts


async def process_transcript(payload: dict):
    """
    Process transcript: extract entities, facts, and generate embeddings.

    Args:
        payload: Job payload with video_id, transcript_key
    """
    video_id = payload['video_id']
    transcript_key = payload['transcript_key']

    logger.info("nlp_processing_started", video_id=video_id, transcript_key=transcript_key)

    # Download transcript
    transcript_content = storage.download_string(transcript_key)
    segments = [json.loads(line) for line in transcript_content.strip().split('\n')]

    facts = []
    vectors = []
    embedder = get_embedding_model()

    for segment in segments:
        text = segment['text']

        # Redact PII
        text_redacted = redact_pii(text)

        # Extract entities
        entities = extract_entities(text)

        # Extract facts using LLM (with fallback to simple extraction)
        if settings.use_llm_extraction:
            try:
                segment_facts = await extract_facts_with_llm(text, entities, segment)

                # Fallback to simple extraction if LLM returns nothing
                if not segment_facts:
                    segment_facts = await extract_facts_simple(text, entities, segment)
            except Exception as e:
                logger.warning("llm_extraction_failed_using_fallback", error=str(e))
                segment_facts = await extract_facts_simple(text, entities, segment)
        else:
            # Use simple extraction if LLM is disabled
            segment_facts = await extract_facts_simple(text, entities, segment)

        facts.extend(segment_facts)

        # Generate embedding
        embedding = embedder.encode(text_redacted)

        vectors.append({
            'id': f"yt:{video_id}#{segment['seq']}",
            'values': embedding.tolist(),
            'metadata': {
                'videoId': video_id,
                'speaker': segment['speaker'],
                'start': segment['start'],
                'end': segment['end'],
                'text': text[:500],  # Truncate for metadata
                'entities': [{'text': e[0], 'label': e[1]} for e in entities[:10]]
            }
        })

    facts_extracted.inc(len(facts))

    logger.info(
        "nlp_processing_completed",
        video_id=video_id,
        facts_count=len(facts),
        vectors_count=len(vectors)
    )

    # Enqueue KG and Vector jobs
    if facts:
        await queue.enqueue('kg', {
            'video_id': video_id,
            'facts': facts
        })

    if vectors:
        await queue.enqueue('vector', {
            'video_id': video_id,
            'vectors': vectors
        })
