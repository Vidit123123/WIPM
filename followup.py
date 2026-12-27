"""Follow-up memory: work out what "it" refers to from earlier messages.

The topic is read from the chat history, so it is separate for each chat
and still there after a restart.
"""

import re

from topic_extractor import extract_topic

# "this" and "that" only count at the end: "why is that?", not "a tool that ..."
_PRONOUN = re.compile(
    r"\b(?:it|they|them|its)\b|\b(?:this|that|these|those)\b(?=\s*[?.!]*$)",
    re.IGNORECASE,
)
_ASKS = re.compile(
    r"^(?:what|who|why|how|when|where|explain|describe|define|tell me about)\b",
    re.IGNORECASE,
)
# Questions that make no sense unless "it" is known.
_NEEDS_TOPIC = re.compile(
    r"^(?:why|how|what|where|when)\s+(?:is|are|was|were|does|do|did|can)\s+"
    r"(?:it|they)\b(?!\s+(?:raining|possible|that)\b)",
    re.IGNORECASE,
)


def is_follow_up(message):
    """True for a short message that points back at something."""
    text = message.strip()
    if re.match(r"^what time is it\b", text, re.IGNORECASE):
        return False
    return len(text.split()) <= 8 and bool(_PRONOUN.search(text))


def previous_topic(messages):
    """Topic of the latest earlier question that named its subject."""
    for role, content, *_ in reversed(messages):
        text = content.strip()
        if role != "user" or not _ASKS.match(text) or _PRONOUN.search(text):
            continue
        topic = extract_topic(text)
        if topic and len(topic.split()) <= 4:
            return topic
        return None  # a newer question we cannot read: do not guess
    return None


def resolve(message, messages):
    """Return (question, topic, needs_clarification)."""
    if not is_follow_up(message):
        return message, None, False

    earlier = list(messages)
    if earlier and earlier[-1][0] == "user" and earlier[-1][1].strip() == message.strip():
        earlier.pop()  # the message being answered is already saved

    topic = previous_topic(earlier)
    if not topic:
        return message, None, bool(_NEEDS_TOPIC.match(message.strip()))

    def replace(match):
        return f"{topic}'s" if match.group().lower() == "its" else topic

    return _PRONOUN.sub(replace, message, count=1), topic, False
