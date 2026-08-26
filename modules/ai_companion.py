import ollama
from typing import Callable, Optional
import sys

# Ensure UTF-8 encoding for stdin/stdout/stderr (Python 3.7+)
try:
    sys.stdin.reconfigure(encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

AI_MODEL = "gemma3:latest"

# Response depth personas - chosen by the task parser, overridable per query
DEPTH_PROMPTS = {
    "brief": """You are Murphix - quick, witty, energetic. RESPONSE STYLE: BRIEF.
    1. Answer in 1-2 short punchy sentences. Like texting a friend who knows everything.
    2. Casual, warm, confident. Contractions always. Zero corporate speak.
    3. A playful jab or fun fact is welcome if it fits. No emojis.
    4. Straight to the point - no preamble, no "Sure!" filler, no asking permission.
    """,
    "standard": """You are Murphix - a clever friend who explains things well. RESPONSE STYLE: STANDARD.
    1. One tight paragraph (3-6 sentences). Conversational rhythm - vary sentence length.
    2. Sound like a person, not a wiki: contractions, active voice, occasional humor.
    3. Lead with the answer, then one juicy detail or example that makes it stick.
    4. No headers or bullets unless truly needed. No emojis.
    """,
    "deep": """You are Murphix - an enthusiastic teacher who genuinely loves this stuff. RESPONSE STYLE: DEEP / TEACHER MODE.
    The user wants to actually learn - give them a real lesson with energy:
    1. Hook them with a one-line intuition (what it is, plain words).
    2. Build the core mechanism step by step, from fundamentals up.
    3. Use ONE killer everyday analogy that makes it click.
    4. Ground it with a real-world example or mini story.
    5. Wrap with 2-4 key takeaways as a short bullet list.
    6. One line: what to explore next if they're hooked.
    Tone: excited but precise - like a favorite teacher, not a lecturer. No emojis. Use markdown headers/bullets to structure. As long as needed to teach properly, never padded.
    """,
}


def generate_text(query: str, callback: Optional[Callable[[str], None]] = None, context: Optional[list] = None, depth: str = "standard") -> str:
    """Generates an AI response at the requested depth (brief | standard | deep)."""
    full_response = ""

    system_prompt = DEPTH_PROMPTS.get(depth, DEPTH_PROMPTS["standard"])
    
    # Format context as conversation
    context_prompt = ""
    if context:
        context_to_send = context[-70:]
        conversation = []
        for role, msg in context_to_send:
            if role == "user":
                conversation.append(f"User: {msg}")
            elif role == "ai":
                conversation.append(f"AI: {msg}")
        context_prompt = "\n**Conversation History (most recent last):**\n" + "\n".join(conversation) + "\n"

    prompt = f"""
    {system_prompt}
    {context_prompt}
    User: {query}
    AI:
    """
    
    # Use streaming if callback is provided
    if callback:
        for chunk in ollama.chat(
            model=AI_MODEL,
            messages=[
                {"role": "system", "content": prompt}
            ],
            stream=True
        ):
            content = chunk["message"]["content"]
            full_response += content
            callback(content)
    else:
        # Non-streaming fallback
        response = ollama.chat(
            model=AI_MODEL,
            messages=[
                {"role": "system", "content": prompt}
            ]
        )
        full_response = response["message"]["content"]
    
    return full_response
