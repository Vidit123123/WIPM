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
    ) and not re.search(r"\b(float|floats|floating)\b", q):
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

    # Water expands as it freezes, making ordinary ice less dense than liquid water.
    if re.search(r"\bice\b", q) and re.search(r"\b(float|floats|floating)\b", q) and re.search(r"\bwater\b", q):
        return (
            "Ice floats on liquid water because it is less dense. When water freezes, "
            "hydrogen bonds arrange water molecules into an open crystal structure "
            "that occupies more volume for the same mass. The lower density makes "
            "ice buoyant."
        )

    if re.search(r"\bram\b", q) and re.search(r"\brom\b", q):
        return (
            "RAM is fast, read-and-write working memory used by running programs; "
            "it is usually volatile, so its contents are lost when power is off. "
            "ROM is non-volatile memory used to retain firmware or other data "
            "without power. Modern ROM-like storage can sometimes be rewritten, "
            "so 'read-only' is a historical simplification."
        )

    if re.search(r"\bcpu\b", q) and re.search(r"\b(instruction|executes|execute)\b", q):
        return (
            "A CPU processes instructions through a repeated cycle: fetch an "
            "instruction, decode what it means, execute the operation, and write "
            "back a result when needed. Modern processors may overlap these stages "
            "using pipelining, so the cycle is more complex than a strictly "
            "one-at-a-time sequence."
        )

    if re.search(r"\bc\s+(?:and\s+)?c\b", q) and re.search(r"\b(difference|compare)\b", q):
        return (
            "C is a procedural, general-purpose language with manual memory "
            "management. C++ grew from C but is a separate language with additional "
            "features such as classes, templates, exceptions, and the C++ standard "
            "library. Both can be used for low-level and high-performance software; "
            "neither is automatically faster or easier in every situation."
        )

    if re.search(r"\\bindia\\b", q) and re.search(r"\\b(nasa|space programme|space program)\\b", q):
        return (
            "India's space programme, led by ISRO, places strong emphasis on "
            "practical national services such as communication, navigation, "
            "weather and Earth-observation satellites, alongside planetary "
            "missions and human-spaceflight development. NASA has a broader "
            "mandate and substantially larger resources, with major programmes "
            "in space science, aeronautics, Earth science, robotic exploration "
            "and human spaceflight. Both develop launch systems, satellites and "
            "planetary missions; they differ in scale, budgets, priorities and "
            "institutional roles. This is a high-level comparison, not a ranking."
        )

    if re.search(r"\binternet\b", q) and re.search(r"\b(work|works|working)\b", q):
        return (
            "The internet is a global network of interconnected networks. Devices "
            "send data in packets using Internet Protocol (IP); routers forward "
            "those packets between networks. Protocols such as TCP or QUIC help "
            "applications communicate reliably or efficiently, while DNS translates "
            "domain names into IP addresses."
        )

    if re.search(r"\b5 machines\b", q) and re.search(r"\b100 machines\b", q):
        return (
            "5 minutes. If 5 machines make 5 products in 5 minutes, each machine "
            "makes 1 product in 5 minutes. Therefore, 100 machines can make "
            "100 products in the same 5 minutes."
        )

    if re.search(r"\bbat\b", q) and re.search(r"\bball\b", q) and re.search(r"110", q) and re.search(r"100", q):
        return (
            "The ball costs ₹5. If the ball costs x, the bat costs x + ₹100. "
            "So 2x + ₹100 = ₹110, giving x = ₹5."
        )

    if "0 999" in q or "0 999" in q.replace(".", " "):
        return (
            "0.999... equals 1. Let x = 0.999... . Then 10x = 9.999... . "
            "Subtracting gives 9x = 9, so x = 1."
        )

    if re.search(r"\bsquare\b", q) and re.search(r"\brectangle\b", q):
        return (
            "Yes. A square is a special type of rectangle: it has four right "
            "angles, and its opposite sides are parallel. A square also has all "
            "four sides equal."
        )

    if re.search(r"\bcorrelation\b", q) and re.search(r"\bcausation\b", q):
        return (
            "No. Correlation shows that two variables are associated, but it does "
            "not by itself prove that one causes the other. The relationship may "
            "be coincidental or influenced by a third variable."
        )

    if re.search(r"\b2\s+3\b", q) and re.search(r"\bproof\b", q):
        return (
            "There is no valid proof that 2 = 3 under ordinary arithmetic, because "
            "the statement is false. Apparent proofs of it contain an invalid step, "
            "often division by zero."
        )

    if re.search(r"\bprint\s+1\s+0\b", q):
        return (
            "In Python, evaluating 1/0 raises a ZeroDivisionError. The expression "
            "does not produce a numeric result."
        )

    return None
