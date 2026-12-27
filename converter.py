"""Convert natural-language questions into concise research topics.

This module is question-focused. It does not process paragraphs or generate
answers, and it has no external API or third-party package dependencies.
"""

import re


_PREFIXES = (
    r"what\s+happens\s+if\s+",
    r"what\s+will\s+happen\s+if\s+",
    r"what\s+would\s+happen\s+if\s+",
    r"what\s+is\s+the\s+meaning\s+of\s+",
    r"what\s+is\s+meant\s+by\s+",
    r"what\s+are\s+the\s+",
    r"what\s+is\s+(?:an?\s+|the\s+)?",
    r"who\s+wrote\s+",
    r"who\s+invented\s+",
    r"who\s+discovered\s+",
    r"who\s+is\s+(?:the\s+)?",
    r"who\s+was\s+",
    r"who\s+were\s+",
    r"when\s+was\s+",
    r"when\s+did\s+",
    r"where\s+is\s+",
    r"where\s+was\s+",
    r"how\s+does\s+",
    r"how\s+do\s+",
    r"how\s+did\s+",
    r"how\s+can\s+",
    r"why\s+does\s+",
    r"why\s+do\s+",
    r"why\s+did\s+",
    r"why\s+is\s+",
    r"why\s+are\s+",
    r"explain\s+",
    r"describe\s+",
    r"define\s+",
    r"tell\s+me\s+about\s+",
    r"give\s+me\s+(?:information|details)\s+about\s+",
)

_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "do", "does", "did", "can", "could", "would", "will", "should",
    "i", "we", "you", "they", "he", "she", "it", "me", "us", "my",
    "our", "your", "their", "what", "why", "how", "when", "where",
    "who", "which", "that", "this", "to", "of", "in", "on", "at",
    "for", "from", "with", "by", "and", "or", "if", "about", "please",
    "explain", "describe", "define", "tell", "give",
}

_QUALIFIERS = re.compile(
    r"\b(?:please|briefly|in simple words|in simple language|in short|"
    r"in detail|for beginners|for class\s+\d+|for grade\s+\d+)\b",
    re.IGNORECASE,
)


def _clean(text):
    text = re.sub(r"^[\s\-]+", "", text)
    text = re.sub(r"[?!.;,]+$", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" \t\n,;:")


def _remove_question_prefix(question):
    text = question.strip()
    lowered = text.casefold()

    for pattern in _PREFIXES:
        match = re.match(pattern, lowered, flags=re.IGNORECASE)
        if match:
            text = text[match.end():]
            break

    text = _QUALIFIERS.sub(" ", text)
    return _clean(text)


def _make_topic(question_body):
    body = question_body
    lower = body.casefold()

    # Preserve the relationship being asked about instead of dropping verbs.
    relation_patterns = (
        (r"^(.+?)\s+(?:affect|affects|affected)\s+(.+)$",
         lambda m: f"{m.group(1)} affecting {m.group(2)}"),
        (r"^(.+?)\s+(?:cause|causes|caused)\s+(.+)$",
         lambda m: f"causes of {m.group(1)} in {m.group(2)}"),
        (r"^(.+?)\s+(?:increase|increases|increased)\s+(.+)$",
         lambda m: f"how {m.group(1)} increases {m.group(2)}"),
        (r"^(.+?)\s+(?:reduce|reduces|reduced)\s+(.+)$",
         lambda m: f"how {m.group(1)} reduces {m.group(2)}"),
    )
    for pattern, builder in relation_patterns:
        match = re.match(pattern, body, flags=re.IGNORECASE)
        if match:
            body = builder(match).strip()
            break

    # Keep action + object together: "Why do we eat food?" -> "eating food".
    action_match = re.match(
        r"^(?:we|people|humans|human beings)\s+"
        r"(eat|drink|breathe|sleep|exercise|use|need|make|"
        r"learn|study|reproduce|digest)\s+(.+)$",
        body,
        flags=re.IGNORECASE,
    )
    if action_match:
        verb = action_match.group(1).strip().casefold()
        obj = action_match.group(2).strip()
        gerunds = {
            "eat": "eating", "drink": "drinking", "breathe": "breathing",
            "sleep": "sleep", "exercise": "exercise", "use": "use",
            "need": "need", "make": "making", "learn": "learning",
            "study": "studying", "reproduce": "reproduction",
            "digest": "digestion",
        }
        if verb == "need":
            body = f"human need for {obj}"
        else:
            body = f"{gerunds.get(verb, verb)} {obj}"

    # Drop only leading grammatical filler, never meaningful action verbs.
    body = re.sub(r"^(?:we|people|humans|human beings)\s+", "", body,
                  flags=re.IGNORECASE)
    body = re.sub(r"^(?:a|an|the)\s+", "", body, flags=re.IGNORECASE)
    body = _clean(body)
    return body[:1].upper() + body[1:] if body else ""


def _keywords(topic):
    words = re.findall(r"[a-zA-Z0-9]+(?:'[a-zA-Z]+)?", topic.casefold())
    result = []
    for word in words:
        if word not in _STOPWORDS and word not in result:
            result.append(word)
    return result


def convert_question(question):
    """Return a topic and keywords for one question.

    Result shape: {"topic": str, "keywords": list[str]}.
    Empty or non-question input returns an empty topic and keyword list.
    """
    if not isinstance(question, str):
        question = str(question or "")

    raw = question.strip()
    if not raw or not ("?" in raw or re.match(
        r"^(what|why|how|when|where|who|explain|describe|define)\b",
        raw,
        flags=re.IGNORECASE,
    )):
        return {"topic": "", "keywords": []}

    body = _remove_question_prefix(raw)
    topic = _make_topic(body)
    return {"topic": topic, "keywords": _keywords(topic)}


def question_to_topic(question):
    """Convenience function returning only the topic string."""
    return convert_question(question)["topic"]


if __name__ == "__main__":
    examples = (
        "What is photosynthesis?",
        "Explain gravity.",
        "What is artificial intelligence?",
        "Why do we eat food?",
        "How does gravity affect planets?",
        "Who invented the telephone?",
        "What happens if water boils?",
        "Why do humans need oxygen?",
        "How do plants make food?",
        "What is the meaning of evaporation?",
    )
    for item in examples:
        result = convert_question(item)
        print(f"{item} -> {result['topic']} | {result['keywords']}")
