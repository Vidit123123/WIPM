
import html
import re
import unicodedata
from urllib.parse import quote

import requests

API = "https://en.wikipedia.org/w/api.php"

HEADERS = {
    "User-Agent": "WIPM/9.0 educational research project"
}

CORRECTIONS = {
    "photosynthesys": "photosynthesis",
    "photosyntesis": "photosynthesis",
    "photosinthesis": "photosynthesis",
    "pyhton": "python",
    "blackhole": "black hole",
}

# When a topic has multiple meanings, prefer the most
# likely interpretation for a general educational question.
PREFERRED_ARTICLES = {
    "python": "Python (programming language)",
    "the hobbit": "The Hobbit",
    "black hole": "Black hole",
}


# ============================================================
# QUESTION PROCESSING
# ============================================================

def correct_question(question):
    words = question.split()
    result = []

    for word in words:
        clean = word.lower().strip(".,?!")

        if clean in CORRECTIONS:
            word = re.sub(
                re.escape(clean),
                CORRECTIONS[clean],
                word,
                flags=re.IGNORECASE
            )

        result.append(word)

    return " ".join(result)


def extract_topic(question):
    topic = question.lower().strip()

    # Remove common question structures.
    patterns = [
        r"\bwhat is\b",
        r"\bwhat are\b",
        r"\bwho is\b",
        r"\bwho was\b",
        r"\bwho were\b",
        r"\bwho wrote\b",
        r"\bwho invented\b",
        r"\bwho discovered\b",
        r"\bwhen was\b",
        r"\bwhen did\b",
        r"\bwhere is\b",
        r"\bwhere was\b",
        r"\bwhy is\b",
        r"\bwhy does\b",
        r"\bhow does\b",
        r"\bhow do\b",
        r"\bhow did\b",
        r"\bexplain\b",
        r"\bdescribe\b",
        r"\bdefine\b",
        r"\btell me about\b",
        r"\bgive me information about\b",
        r"\binform me about\b",
    ]

    for pattern in patterns:
        topic = re.sub(pattern, " ", topic)

    # Remove unnecessary difficulty instructions.
    topic = re.sub(
        r"\b(to an? \d+(?:st|nd|rd|th)? grader|"
        r"for class \d+|for grade \d+|"
        r"in simple words|in simple language|"
        r"briefly|in short|in detail|"
        r"for beginners)\b",
        " ",
        topic
    )

    topic = re.sub(r"[?!.,]", " ", topic)
    topic = re.sub(r"\s+", " ", topic)

    return topic.strip()


def detect_intent(question):
    question = question.lower()

    if re.search(r"\bwho wrote\b", question):
        return "author"

    if re.search(r"\bwho invented\b", question):
        return "inventor"

    if re.search(r"\bwho discovered\b", question):
        return "discoverer"

    if re.search(r"\bwhen\b", question):
        return "date"

    if re.search(r"\bwhere\b", question):
        return "location"

    if re.search(r"\bwhy\b", question):
        return "reason"

    if re.search(r"\bhow\b", question):
        return "process"

    if re.search(r"\bwhat is\b|\bwhat are\b|\bdefine\b", question):
        return "definition"

    return "general"


# ============================================================
# ARTICLE RANKING
# ============================================================

def normalize(text):
    """Normalize text for case-insensitive, punctuation-tolerant matching."""
    text = unicodedata.normalize("NFKD", str(text).casefold())
    text = "".join(
        character for character in text
        if not unicodedata.combining(character)
    )
    text = re.sub(r"\([^)]*\)", " ", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def title_matches_topic(title, topic):
    """Require the requested topic to match the article title, ignoring case."""
    normalized_title = normalize(title)
    normalized_topic = normalize(topic)

    if not normalized_title or not normalized_topic:
        return False

    preferred = PREFERRED_ARTICLES.get(normalized_topic)
    if preferred and normalized_title == normalize(preferred):
        return True

    return normalized_title == normalized_topic


def score_article(title, topic):
    normalized_title = normalize(title)
    normalized_topic = normalize(topic)

    if not normalized_title or not normalized_topic:
        return 0

    score = 0

    # Exact title match.
    if normalized_title == normalized_topic:
        score += 100

    # Topic appears in title.
    elif normalized_topic in normalized_title:
        score += 65

    # Individual word overlap.
    topic_words = set(normalized_topic.split())
    title_words = set(normalized_title.split())

    if topic_words:
        overlap = len(topic_words & title_words)
        score += (overlap / len(topic_words)) * 40

    # Prefer a useful article for known ambiguous topics.
    preferred = PREFERRED_ARTICLES.get(normalized_topic)

    if preferred and normalize(title) == normalize(preferred):
        score += 100

    # Penalize disambiguation pages.
    if "disambiguation" in title.lower():
        score -= 40

    return score


# ============================================================
# WIKIPEDIA SEARCH
# ============================================================

def get_wikipedia_results(topic):
    response = requests.get(
        API,
        params={
            "action": "query",
            "list": "search",
            "srsearch": topic,
            "srlimit": 10,
            "srprop": "snippet",
            "format": "json"
        },
        headers=HEADERS,
        timeout=15
    )

    response.raise_for_status()

    return response.json().get(
        "query", {}
    ).get("search", [])


def get_article(title):
    response = requests.get(
        API,
        params={
            "action": "query",
            "prop": "extracts",
            "explaintext": 1,
            "exintro": 1,
            "exchars": 5000,
            "redirects": 1,
            "titles": title,
            "format": "json"
        },
        headers=HEADERS,
        timeout=15
    )

    response.raise_for_status()

    pages = response.json().get(
        "query", {}
    ).get("pages", {})

    for page in pages.values():
        return page.get("extract", "")

    return ""


def search_wikipedia(question):
    topic = extract_topic(question)

    if not topic:
        topic = question.strip()

    try:
        pages = get_wikipedia_results(topic)

        if not pages:
            return None

        # Only fetch an article whose title matches the requested topic.
        # Matching is case-insensitive: lower, UPPER, Title and MiXeD all work.
        # This prevents silently returning a loosely related article.
        exact_matches = [
            page for page in pages
            if title_matches_topic(page.get("title", ""), topic)
        ]

        if not exact_matches:
            return None

        ranked = sorted(
            exact_matches,
            key=lambda page: score_article(
                page.get("title", ""),
                topic
            ),
            reverse=True
        )

        chosen = ranked[0]
        title = chosen.get("title", "")
        relevance = score_article(title, topic)

        body = get_article(title)

        body = html.unescape(body)
        body = re.sub(r"\s+", " ", body).strip()

        if len(body) < 80:
            return None

        return {
            "title": title,
            "body": body,
            "source": "Wikipedia",
            "url": (
                "https://en.wikipedia.org/wiki/"
                + quote(title.replace(" ", "_"))
            ),
            "topic": topic,
            "relevance": relevance
        }

    except (requests.RequestException, ValueError, KeyError):
        return None


# ============================================================
# ANSWER GENERATION
# ============================================================

def simple_explanation(topic):
    topic = normalize(topic)

    explanations = {
        "photosynthesis": (
            "Photosynthesis is the process by which green "
            "plants make their own food. They use sunlight, "
            "water and carbon dioxide to produce glucose. "
            "Oxygen is released into the air."
        ),

        "black hole": (
            "A black hole is a region of space where gravity "
            "is so strong that nothing can escape from inside "
            "its event horizon, not even light."
        ),

        "python": (
            "Python is a high-level, general-purpose programming "
            "language. It is known for its readable syntax and "
            "is used in web development, automation, data science, "
            "artificial intelligence and many other fields."
        ),

        "gravity": (
            "Gravity is the attraction between objects that "
            "have mass. Earth's gravity pulls objects toward "
            "its centre."
        ),

        "time": (
            "Time is the continuous progression of events from "
            "the past, through the present, and into the future. "
            "We use clocks and calendars to measure it."
        ),
    }

    return explanations.get(topic)


def shorten_answer(text, max_sentences=5, max_chars=1100):
    text = re.sub(r"\s+", " ", text).strip()

    if not text:
        return ""

    # Split into sentences while preserving basic punctuation.
    sentences = re.split(
        r"(?<=[.!?])\s+(?=[A-Z0-9])",
        text
    )

    selected = []
    current_length = 0

    for sentence in sentences:
        sentence = sentence.strip()

        if not sentence:
            continue

        if len(selected) >= max_sentences:
            break

        if current_length + len(sentence) > max_chars:
            if not selected:
                return sentence[:max_chars].rsplit(" ", 1)[0] + "..."
            break

        selected.append(sentence)
        current_length += len(sentence)

    return " ".join(selected)


def research_question(question):
    question = correct_question(question)
    topic = extract_topic(question)
    intent = detect_intent(question)

    result = search_wikipedia(question)

    if not result:
        return None

    # Use a known accurate short explanation when available.
    answer = simple_explanation(topic)

    # Keep the book-author example.
    if (
        intent == "author"
        and normalize(topic) == "the hobbit"
    ):
        answer = (
            "The Hobbit was written by J. R. R. Tolkien "
            "and first published in 1937."
        )

    # Otherwise create a shorter answer from the article.
    if not answer:
        answer = shorten_answer(result["body"])

    if not answer:
        return None

    result["answer"] = answer
    result["intent"] = intent

    return result


# ============================================================
# OUTPUT FORMATTING
# ============================================================

def format_research(result):
    if not result:
        return (
            "\nWIPM couldn't find a sufficiently relevant article.\n"
            "Try asking with a more specific topic.\n"
        )

    return (
        "\n=======================================================\n"
        f"RESEARCH: {result['title']}\n"
        f"Intent: {result['intent']}\n"
        f"Source: {result['source']}\n"
        "\nANSWER:\n"
        f"{result['answer']}\n"
        "\n=======================================================\n"
    )


def search_web(question):
    return format_research(
        research_question(question)
    )


# ============================================================
# TEST MODE
# ============================================================

if __name__ == "__main__":

    print("=" * 55)
    print("WIPM V-9.0")
    print("RESEARCH ENGINE")
    print("=" * 55)

    while True:
        question = input("\nWhat should I research? ").strip()

        if question.lower() in ("exit", "quit"):
            break

        print("\n[WIPM] Researching:", question)

        topic = extract_topic(correct_question(question))
        print("[WIPM] Extracted topic:", topic)

        result = research_question(question)

        if result:
            print(format_research(result))
            print("Relevance score:", result["relevance"])
        else:
            print("\n[WIPM] No sufficiently relevant result found.")
