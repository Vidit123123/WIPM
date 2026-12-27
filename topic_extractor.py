"""Extract the main subject from a natural-language question.

This module is deliberately lightweight and dependency-free. It prepares a
search topic; it does not answer the question or decide whether research is
needed.
"""

import re


PREFIX_PATTERNS = (
    r"^what happens? if\\s+",
    r"^what will happen if\\s+",
    r"^why do we\\s+",
    r"^why does\\s+",
    r"^why do\\s+",
    r"^what is\\s+(?:an?\\s+|the\\s+)?",
    r"^what are\\s+(?:the\\s+)?",
    r"^who is\\s+(?:the\\s+)?",
    r"^who was\\s+",
    r"^who were\\s+",
    r"^who wrote\\s+",
    r"^who invented\\s+",
    r"^who discovered\\s+",
    r"^when was\\s+",
    r"^when did\\s+",
    r"^where is\\s+",
    r"^where was\\s+",
    r"^how does\\s+",
    r"^how do\\s+",
    r"^how did\\s+",
    r"^explain\\s+",
    r"^describe\\s+",
    r"^define\\s+",
    r"^tell me about\\s+",
    r"^give me information about\\s+",
    r"^inform me about\\s+",
)

# Common question verbs that often precede the actual searchable subject.
SUBJECT_VERBS = re.compile(
    r"^(?:eat|eating|use|using|need|needing|make|making|"
    r"cause|causes|causing|affect|affects|affecting)\\s+",
    re.IGNORECASE,
)


def extract_topic(question):
    """Return a concise subject suitable for a knowledge search."""
    topic = str(question or "").strip().lower()
    topic = re.sub(r"^[\\s\\-]+", "", topic)

    for pattern in PREFIX_PATTERNS:
        topic = re.sub(pattern, "", topic, count=1, flags=re.IGNORECASE)

    topic = re.sub(
        r"\\b(?:please|briefly|in simple words|in simple language|"
        r"in short|in detail|for beginners|for class \\d+|"
        r"for grade \\d+)\\b",
        " ",
        topic,
        flags=re.IGNORECASE,
    )
    topic = re.sub(r"[?!.,;:]+$", "", topic).strip()
    topic = re.sub(r"\\s+", " ", topic)

    # For "Why do we eat food?", the subject to research is "food",
    # not the action phrase "eat food".
    topic = SUBJECT_VERBS.sub("", topic).strip()
    topic = re.sub(r"^(?:the|a|an)\\s+", "", topic)
    return topic.strip()


if __name__ == "__main__":
    examples = (
        "What is photosynthesis?",
        "Explain gravity.",
        "What is artificial intelligence?",
        "Why do we eat food?",
    )
    for example in examples:
        print(f"{example} -> {extract_topic(example)}")
