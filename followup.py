"""Follow-up memory: work out what "it" refers to from earlier messages.

The topic is read from the chat history, so it is separate for each chat
and still there after a restart.
"""

import re

import chitchat

from topic_extractor import extract_topic

# "this" and "that" only count at the end: "why is that?", not "a tool that ..."
_PRONOUN = re.compile(
    r"\b(?:it|they|them|its|he|him|his|she|her)\b|\b(?:this|that|these|those)\b(?=\s*[?.!]*$)",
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


# "What is python" / "Who created python" -> "python"
_SUBJECT = re.compile(
    r"^(?:(?:what|who)\s+(?:is|are|was|were)|tell me about|explain|define|describe|"
    r"who\s+(?:created|invented|developed|founded|owns|made|wrote))\s+"
    r"(?:(?:a|an|the)\s+)?(.+?)[\s?.!]*$", re.IGNORECASE)
# Names WIPM itself gave in an earlier answer
_NAMED = re.compile(
    r"(?:current holder of this post is|Founder:|Creator:)\s+([^\n,]+?)\.?(?:\n|,|$)")


def previous_person(messages):
    for role, content, *_ in reversed(messages):
        if role == "assistant":
            found = _NAMED.search(content)
            return found.group(1) if found else None
    return None


def previous_topic(messages):
    messages = [m for m in messages if not chitchat.reply(m[1])]
    """Topic of the latest earlier question that named its subject."""
    for role, content, *_ in reversed(messages):
        text = content.strip()
        if role != "user" or not _ASKS.match(text) or _PRONOUN.search(text):
            continue
        subject = _SUBJECT.match(text)
        topic = subject.group(1) if subject else extract_topic(text)
        if topic and len(topic.split()) <= 6:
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

    person = re.search(r"\b(?:he|him|his|she|her)\b", message, re.IGNORECASE)
    topic = (person and previous_person(earlier)) or previous_topic(earlier)
    if not topic:
        return message, None, bool(_NEEDS_TOPIC.match(message.strip()))

    def replace(match):
        word = match.group().lower()
        possessive = word in ("its", "his") or (
            word == "her" and match.string[match.end():].strip(" ?.!"))
        return f"{topic}'s" if possessive else topic

    return _PRONOUN.sub(replace, message, count=1), topic, False
