"""LLM synthesis service for generating answers."""

from typing import List, Dict, Any
from openai import AsyncOpenAI
from anthropic import AsyncAnthropic
from src.shared.config import settings
from src.shared.observability import logger, llm_tokens, llm_latency, llm_errors
import time


# Initialize clients
openai_client = None
anthropic_client = None


def get_openai_client():
    """Get or create OpenAI client."""
    global openai_client
    if openai_client is None and settings.openai_api_key:
        openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
    return openai_client


def get_anthropic_client():
    """Get or create Anthropic client."""
    global anthropic_client
    if anthropic_client is None and settings.anthropic_api_key:
        anthropic_client = AsyncAnthropic(api_key=settings.anthropic_api_key)
    return anthropic_client


async def synthesize_answer(
    question: str,
    kg_facts: List[Dict[str, Any]],
    vector_passages: List
) -> str:
    """
    Synthesize answer using LLM.

    Args:
        question: User's question
        kg_facts: Facts from Knowledge Graph
        vector_passages: Passages from vector search

    Returns:
        Generated answer
    """
    # Build context
    system_prompt = """You are a helpful assistant that answers questions using ONLY the provided facts and passages.

Rules:
- Cite sources using [source_id] format
- If information is insufficient, clearly state what is missing
- Do not hallucinate or add information not in the context
- Be concise and direct"""

    facts_text = "\n".join([
        f"- {f.get('subject', 'Unknown')} {f.get('predicate', 'RELATES_TO')} {f.get('object', 'Unknown')} "
        f"(confidence: {f.get('confidence', 0.5):.2f}) "
        f"Quote: \"{f.get('quote', '')}\" "
        f"[{f.get('source_video', 'unknown')}]"
        for f in kg_facts[:10]  # Limit to top 10 facts
    ])

    passages_text = "\n".join([
        f"[{p.id}] {p.payload.get('text', '')} (similarity: {p.score:.2f})"
        for p in vector_passages[:5]  # Limit to top 5 passages
    ])

    user_prompt = f"""Question: {question}

Facts from Knowledge Graph:
{facts_text if facts_text else "No relevant facts found."}

Relevant Passages:
{passages_text if passages_text else "No relevant passages found."}

Provide a concise answer and cite your sources."""

    # Call LLM based on provider
    start_time = time.time()

    try:
        if settings.llm_provider == "openai":
            client = get_openai_client()
            if not client:
                logger.error("openai_client_not_configured")
                return "Error: OpenAI API key not configured."

            response = await client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3,
                max_tokens=500
            )

            answer = response.choices[0].message.content

            # Track metrics
            llm_tokens.labels(provider='openai', model='gpt-4o-mini', type='prompt').inc(response.usage.prompt_tokens)
            llm_tokens.labels(provider='openai', model='gpt-4o-mini', type='completion').inc(response.usage.completion_tokens)

        elif settings.llm_provider == "anthropic":
            client = get_anthropic_client()
            if not client:
                logger.error("anthropic_client_not_configured")
                return "Error: Anthropic API key not configured."

            response = await client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=500,
                temperature=0.3,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}]
            )

            answer = response.content[0].text

            # Track metrics
            llm_tokens.labels(provider='anthropic', model='claude-3-5-sonnet', type='prompt').inc(response.usage.input_tokens)
            llm_tokens.labels(provider='anthropic', model='claude-3-5-sonnet', type='completion').inc(response.usage.output_tokens)

        else:
            logger.error("unsupported_llm_provider", provider=settings.llm_provider)
            return "Error: Unsupported LLM provider."

        # Track latency
        latency = time.time() - start_time
        llm_latency.labels(provider=settings.llm_provider, model='default').observe(latency)

        logger.info(
            "llm_synthesis_completed",
            provider=settings.llm_provider,
            latency=latency,
            answer_length=len(answer)
        )

        return answer

    except Exception as e:
        llm_errors.labels(provider=settings.llm_provider, error_type=type(e).__name__).inc()
        logger.error("llm_synthesis_failed", provider=settings.llm_provider, error=str(e))
        return f"Error generating answer: {str(e)}"
