"""Generation with grounding — uses Claude API for LLM inference."""

import os
from typing import List, Dict, Any, Tuple

import anthropic
from src.config import ANTHROPIC_API_KEY, LLM_MODEL


class GroundedGenerator:
    """Generates answers grounded in retrieved context using Claude."""

    def __init__(self, model: str = LLM_MODEL, api_key: str = ANTHROPIC_API_KEY):
        """Initialize generator with Claude client."""
        self.model = model
        self.client = anthropic.Anthropic(api_key=api_key)

    def generate(
        self,
        question: str,
        retrieved_chunks: List[Dict[str, Any]],
        max_tokens: int = 1024,
    ) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Generate an answer grounded in retrieved context.

        Args:
            question: The user's question
            retrieved_chunks: Retrieved relevant chunks with metadata
            max_tokens: Maximum tokens in response

        Returns:
            Tuple of (answer_text, source_chunks_used)
        """
        # Build context from retrieved chunks
        context_text = self._build_context(retrieved_chunks)

        # System prompt emphasizing grounding and refusal
        system_prompt = """You are a healthcare information assistant answering questions about patient records.

CRITICAL RULES:
1. Answer ONLY from the provided context. Do not use any external knowledge.
2. If the context does not contain enough information to answer the question, explicitly say:
   "I don't have sufficient information in the patient records to answer this question."
3. Always cite which patient records or specific findings support your answer.
4. Be precise and conservative — healthcare information must be accurate.
5. If asked about something not in the records, do not guess or infer beyond what's documented.

Your goal is to provide accurate, grounded answers with clear source attribution."""

        # User prompt
        user_message = f"""Question: {question}

Available context from patient records:
{context_text}

Please answer the question based ONLY on the context provided above. Include specific references to which patient records support your answer."""

        # Call Claude API
        response = self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}],
        )

        # Extract answer
        answer = response.content[0].text

        return answer, retrieved_chunks

    def _build_context(self, chunks: List[Dict[str, Any]]) -> str:
        """Build readable context from retrieved chunks."""
        if not chunks:
            return "[No relevant records found]"

        context_parts = []
        for i, chunk in enumerate(chunks, 1):
            text = chunk.get("text", "")
            similarity = chunk.get("similarity", 0)
            resource_type = chunk.get("resource_type", "Unknown")
            date = chunk.get("date", "Unknown date")

            context_parts.append(
                f"[{i}] ({resource_type}, {date}) [Relevance: {similarity:.2f}]\n{text}"
            )

        return "\n\n".join(context_parts)


def generate_answer(
    question: str,
    retrieved_chunks: List[Dict[str, Any]],
    model: str = LLM_MODEL,
) -> Tuple[str, List[Dict[str, Any]]]:
    """Standalone function to generate a grounded answer."""
    generator = GroundedGenerator(model=model)
    return generator.generate(question, retrieved_chunks)
