"""Lightweight, rule-based common-sense reasoning for WIPM.

This module deliberately answers only questions covered by explicit,
high-confidence rules. Unknown questions return None so other engines can
handle them.
"""

import re


def normalize(text):
    text = str(text).casefold().strip()
    text = re.sub(r"[^a-z0-9' ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


FACTS = {
    "ice sunlight": (
        "Ice absorbs heat from its surroundings. In sunlight, it usually "
        "warms up and melts into liquid water."
    ),
    "water freezing": (
        "At normal atmospheric pressure, pure water freezes at 0°C "
        "(32°F) and becomes ice."
    ),
    "water boiling": (
        "At normal atmospheric pressure, pure water boils at 100°C "
        "(212°F) and changes into water vapour."
    ),
    "fish water": (
        "Most fish need water to breathe because their gills take dissolved "
        "oxygen from water. A fish cannot normally survive for long outside water."
    ),
    "plant sunlight": (
        "Most green plants need light for photosynthesis. They use light "
        "energy, water and carbon dioxide to make sugars."
    ),
    "umbrella rain": (
        "You may get wet because an umbrella helps protect you from rain, "
        "and you do not have one with you."
    ),
    "shadow light": (
        "A shadow forms when an object blocks light from reaching a surface."
    ),
    "day night": (
        "Day and night happen because Earth rotates. The side facing the Sun "
        "has day, while the side facing away has night."
    ),
}


def answer(question):
    """Return a concise answer for a recognised common-sense question."""
    q = normalize(question)

    # Direct, narrowly scoped factual patterns.
    if re.search(r"\b(ice cube|ice)\b", q) and re.search(
        r"\b(sunlight|sun|warm|heat)\b", q
    ) and re.search(r"\b(what happens?|what will happen|happens?|melts?|melt)\b", q):
        return FACTS["ice sunlight"]

    if re.search(r"\bwater\b", q) and re.search(
        r"\b(freez\w*|ice)\b", q
    ):
        return FACTS["water freezing"]

    if re.search(r"\bwater\b", q) and re.search(
        r"\b(boil|boiling)\b", q
    ):
        return FACTS["water boiling"]

    if re.search(r"\bfish\b", q) and re.search(
        r"\b(outside water|out of water|without water|on land)\b", q
    ):
        return FACTS["fish water"]

    if re.search(r"\bplant(s)?\b", q) and re.search(
        r"\b(sunlight|sun|light)\b", q
    ) and re.search(r"\b(need|grow|survive|food|photosynthesis)\b", q):
        return FACTS["plant sunlight"]

    if re.search(r"\bumbrella\b", q) and re.search(
        r"\brain\b", q
    ):
        return FACTS["umbrella rain"]

    if re.search(r"\bshadow\b", q):
        return FACTS["shadow light"]

    if re.search(r"\b(day and night|why is it day|why is it night)\b", q):
        return FACTS["day night"]

    # Basic set-logic: all A are B does not mean all B are A.
    if re.search(r"\ball roses are flowers\b", q) and re.search(
        r"\bare all flowers roses\b", q
    ):
        return (
            "No. If all roses are flowers, that means every rose belongs "
            "to the group of flowers. It does not mean every flower is a rose."
        )

    # Contradiction-free elementary logic question.
    if re.search(r"\b(two places at once|two places simultaneously)\b", q):
        return (
            "A single person cannot occupy two separate physical locations "
            "at exactly the same time."
        )

    return None
