"""Ask the local Qwen model with chat history, saved memories and sources."""
import re

import localcoder

SYSTEM = ("You are WIPM, a helpful assistant. Answer briefly in plain words. "
          "Use the notes, chat and source if they are relevant. Never invent "
          "names, dates or numbers; say you don't know instead.")
CHECK = "Please check this before relying on it."
# Questions an article's opening rarely answers on its own
EXPLAIN = re.compile(r"^\s*(?:why|how|compare|difference)\b|\bdifference between\b", re.I)
PERSONAL = re.compile(r"\b(?:my|me|i am|do i|did i|i)\b", re.I)


def build_prompt(message, history, memories, source=""):
    # Short limits: the model reads only about 2000 tokens.
    parts = []
    if memories:
        parts.append("Notes about the user:\n" + "\n".join(memories[:8])[:600])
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
    reply = localcoder.ask_model(build_prompt(
        message, db.recent_messages(6, chat), db.get_memories(8), source), SYSTEM)
    return reply if reply.endswith(CHECK) else None
