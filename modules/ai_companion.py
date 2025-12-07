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

def generate_text(query: str, callback: Optional[Callable[[str], None]] = None, context: Optional[list] = None) -> str:
    """Generates a conversational AI response for the given query with optional streaming callback and context."""
    full_response = ""
    
    # Add system prompt for concise, human-like responses
    system_prompt = """You are a friendly and concise AI assistant. Follow these guidelines:
    1. Keep responses brief and conversational (2-3 sentences max)
    2. Use casual, friendly language with occasional emojis
    3. Only provide detailed explanations if the user explicitly asks for more information
    4. Focus on the most important points
    5. Use contractions (e.g., "I'm", "you're", "that's")
    6. Add personality and warmth to your responses
    """
    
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
