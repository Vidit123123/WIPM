"""Ask the local Qwen model with chat history, saved memories and sources."""
import re

import localcoder

SYSTEM = ("You are WIPM, a warm, friendly assistant. Talk naturally, like a person, "
          "and answer the question directly in a few sentences. "
          "Use the notes, chat and source if they are relevant. Never invent "
          "names, dates or numbers; say you don't know instead.")
CHECK = "Please check this before relying on it."
# Questions an article's opening rarely answers on its own
EXPLAIN = re.compile(r"^\s*(?:why|how|compare|difference)\b|\bdifference between\b", re.I)
PERSONAL = re.compile(r"\b(?:my|am i|who am|do i (?:like|have|live|work))\b", re.I)


def build_prompt(message, history, memories, source="", context_summary=""):
    # Short limits: the model reads only about 2000 tokens.
    parts = []
    if memories:
        parts.append("Notes about the user:\n" + "\n".join(memories[:8])[:600])
    if context_summary:
        parts.append("Context:\n" + context_summary[:350])
    earlier = list(history)
    if earlier and earlier[-1][0] == "user":
        earlier.pop()  # the question itself is added below
    if earlier:
        parts.append("Recent chat:\n" + "\n".join(
            f"{role}: {text[:300]}" for role, text, *_ in earlier[-4:]))
    if source:
        parts.append("Source:\n" + source[:2000])
    parts.append("Question: " + message)
    return "\n\n".join(parts)


def ask(db, chat, message, source=""):
    """Model reply, or None if the model could not answer."""
    return ask_with_context(db, chat, message, source=source)


def ask_with_context(db, chat, message, source="", reasoning_summary=""):
    """Model reply with optional concise reasoning/context note."""
    reply = localcoder.ask_model(build_prompt(
        message, db.recent_messages(6, chat), db.get_memories(8),
        source, reasoning_summary), SYSTEM)
    return reply if reply.endswith(CHECK) else None
