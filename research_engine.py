
import html
import re
import unicodedata
from functools import lru_cache
from urllib.parse import quote

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"

HEADERS = {
    "User-Agent": "WIPM/9.3 (https://github.com/Vidit123123/WIPM; educational research project)"
}

# Wikimedia may temporarily return HTTP 429 when requests arrive too quickly.
# Respect Retry-After and use bounded exponential backoff for transient errors.
RETRY_POLICY = Retry(
    total=3,
    connect=3,
    read=3,
    status=3,
    backoff_factor=1,
    status_forcelist=(429, 500, 502, 503, 504),
    allowed_methods=frozenset(["GET"]),
    respect_retry_after_header=True,
)
SESSION = requests.Session()
SESSION.headers.update(HEADERS)
SESSION.mount("https://", HTTPAdapter(max_retries=RETRY_POLICY))

CORRECTIONS = {
    "photosynthesys": "photosynthesis",
    "photosyntesis": "photosynthesis",
    "photosinthesis": "photosynthesis",
    "pyhton": "python",
    "proggraming": "programming",
    "programing": "programming",
    "blackhole": "black hole",
}

# Defaults are used only when the user gives no distinguishing context.
PREFERRED_ENTITIES = {
    "python": "Q28865",
    "c++": "Q2407",
    "cpp": "Q2407",
    "linux": "Q388",
    "windows": "Q1406",
    "usa": "Q30",
    "the hobbit": None,
    "black hole": None,
}

# Explicit qualifiers resolve common ambiguous names.
QUERY_ENTITY_HINTS = {
    "python snake": "Q271218",
    "python snakes": "Q271218",
    "python programming language": "Q28865",
    "c++ programming language": "Q2407",
    "cpp programming language": "Q2407",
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
    """Remove question wording while preserving the actual subject."""
    topic = question.lower().strip()
    patterns = [
        r"\\bwhat happens? if\\b", r"\\bwhat will happen if\\b",
        r"\\bwhy do we\\b", r"\\bwhy does\\b", r"\\bwhy do\\b",
        r"\\bwhat is\\b", r"\\bwhat are\\b",
        r"\\bwho is\\b", r"\\bwho was\\b", r"\\bwho were\\b",
        r"\\bwho wrote\\b", r"\\bwho invented\\b",
        r"\\bwho discovered\\b", r"\\bwhen was\\b",
        r"\\bwhen did\\b", r"\\bwhere is\\b", r"\\bwhere was\\b",
        r"\\bhow does\\b", r"\\bhow do\\b", r"\\bhow did\\b",
        r"\\bexplain\\b", r"\\bdescribe\\b", r"\\bdefine\\b",
        r"\\btell me about\\b", r"\\bgive me information about\\b",
        r"\\binform me about\\b",
    ]
    for pattern in patterns:
        topic = re.sub(pattern, " ", topic)
    topic = re.sub(
        r"\\b(to an? \\d+(?:st|nd|rd|th)? grader|for class \\d+|"
        r"for grade \\d+|in simple words|in simple language|"
        r"briefly|in short|in detail|for beginners)\\b", " ", topic
    )
    topic = re.sub(r"[?!.,]", " ", topic)
    topic = re.sub(r"\\s+", " ", topic).strip()
    return topic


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
# TEXT NORMALIZATION AND WIKIDATA ENTITY SEARCH
# ============================================================

def normalize(text):
    """Normalize text without discarding meaningful words in parentheses."""
    text = unicodedata.normalize("NFKD", str(text).casefold())
    text = "".join(
        character for character in text
        if not unicodedata.combining(character)
    )
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


@lru_cache(maxsize=128)
def get_wikidata_results(topic):
    response = SESSION.get(
        WIKIDATA_API,
        params={
            "action": "wbsearchentities",
            "search": topic,
            "language": "en",
            "limit": 8,
            "type": "item",
            "format": "json"
        },
        headers=HEADERS,
        timeout=15
    )
    response.raise_for_status()
    return response.json().get("search", [])


def score_entity(entity, topic):
    query = normalize(topic)
    label = normalize(entity.get("label", ""))
    description = normalize(entity.get("description", ""))
    aliases = [normalize(alias) for alias in entity.get("aliases", [])]

    if not query:
        return 0

    score = 0
    if label == query:
        score += 120
    elif query in aliases:
        score += 115
    elif label and query in label:
        score += 75

    query_words = set(query.split())
    label_words = set(label.split())
    description_words = set(description.split())
    alias_words = set(" ".join(aliases).split())

    if query_words:
        score += 30 * len(query_words & label_words) / len(query_words)
        score += 45 * len(query_words & description_words) / len(query_words)
        score += 20 * len(query_words & alias_words) / len(query_words)

    # Exact user qualifiers should outweigh a generic name match.
    if len(query_words) > 1 and query_words & description_words:
        score += 15

    return score


@lru_cache(maxsize=256)
def get_entity_details(entity_id):
    response = requests.get(
        WIKIDATA_API,
        params={
            "action": "wbgetentities",
            "ids": entity_id,
            "props": "labels|aliases|descriptions|sitelinks",
            "languages": "en",
            "format": "json"
        },
        headers=HEADERS,
        timeout=15
    )
    response.raise_for_status()

    entity = response.json().get("entities", {}).get(entity_id, {})
    labels = entity.get("labels", {})
    descriptions = entity.get("descriptions", {})
    aliases = entity.get("aliases", {}).get("en", [])

    return {
        "id": entity_id,
        "label": labels.get("en", {}).get("value", ""),
        "description": descriptions.get("en", {}).get("value", ""),
        "aliases": [item.get("value", "") for item in aliases],
        "wikipedia_title": (
            entity.get("sitelinks", {})
            .get("enwiki", {})
            .get("title")
        )
    }


def search_wikidata(topic):
    """Resolve explicit hints first, then rank Wikidata search candidates."""
    try:
        raw_topic = str(topic).strip().casefold()
        normalized_topic = normalize(topic)

        # Symbols such as the plus signs in C++ disappear during ordinary
        # text normalization, so resolve this spelling before normalization.
        raw_preferred_entities = {
            "c++": "Q2407",
            "ios": "Q48493",
        }
        preferred_id = raw_preferred_entities.get(raw_topic)
        if not preferred_id:
            preferred_id = QUERY_ENTITY_HINTS.get(
                normalized_topic,
                PREFERRED_ENTITIES.get(normalized_topic)
            )

        # Fetch explicit choices directly; they may not appear in search's top results.
        if preferred_id:
            preferred = get_entity_details(preferred_id)
            if preferred.get("label"):
                return preferred

        raw_results = get_wikidata_results(topic)
        entities = []

        for item in raw_results:
            entity_id = item.get("id")
            if not entity_id:
                continue

            details = get_entity_details(entity_id)
            if details.get("label"):
                entities.append(details)

        if not entities:
            return None

        ranked = sorted(
            entities,
            key=lambda entity: score_entity(entity, topic),
            reverse=True
        )

        best = ranked[0]
        if score_entity(best, topic) < 35:
            return None

        return best

    except (requests.RequestException, ValueError, KeyError):
        return None


# ============================================================
# WIKIPEDIA SEARCH AND ARTICLE RETRIEVAL
# ============================================================

@lru_cache(maxsize=128)
def get_wikipedia_results(topic):
    response = requests.get(
        WIKIPEDIA_API,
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
    return response.json().get("query", {}).get("search", [])


@lru_cache(maxsize=128)
def get_article(title):
    response = requests.get(
        WIKIPEDIA_API,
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

    pages = response.json().get("query", {}).get("pages", {})
    for page in pages.values():
        return page.get("extract", "")
    return ""


def search_wikipedia(question):
    topic = extract_topic(question) or question.strip()

    try:
        entity = search_wikidata(topic)
        title = entity.get("wikipedia_title") if entity else None

        # If Wikidata has no matching English article, use Wikipedia's own
        # search results. Prefer an exact title before considering alternatives.
        if not title:
            pages = get_wikipedia_results(topic)
            if not pages:
                return None

            normalized_topic = normalize(topic)
            exact = [
                page for page in pages
                if normalize(page.get("title", "")) == normalized_topic
            ]

            if exact:
                title = exact[0].get("title", "")
            else:
                # Keep fallback conservative: require all meaningful query
                # words to occur in the candidate title.
                query_words = set(normalized_topic.split())
                candidates = [
                    page for page in pages
                    if query_words
                    and query_words.issubset(
                        set(normalize(page.get("title", "")).split())
                    )
                ]
                if not candidates:
                    return None
                title = candidates[0].get("title", "")

        if not title:
            return None

        body = html.unescape(get_article(title))
        body = re.sub(r"\s+", " ", body).strip()

        if len(body) < 80:
            return None

        result = {
            "title": title,
            "body": body,
            "source": "Wikipedia",
            "url": (
                "https://en.wikipedia.org/wiki/"
                + quote(title.replace(" ", "_"))
            ),
            "topic": topic,
            "relevance": score_entity(entity, topic) if entity else 0
        }

        if entity:
            result["wikidata_id"] = entity["id"]
            result["entity_description"] = entity["description"]
            result["entity_label"] = entity["label"]
            result["wikidata_url"] = (
                "https://www.wikidata.org/wiki/" + entity["id"]
            )

        return result

    except (requests.RequestException, ValueError, KeyError):
        return None



# ============================================================
# FIVE-SOURCE KNOWLEDGE SEARCH
# ============================================================

WIKIBOOKS_API = "https://en.wikibooks.org/w/api.php"
WIKISOURCE_API = "https://en.wikisource.org/w/api.php"
DBPEDIA_LOOKUP_API = "https://lookup.dbpedia.org/api/search"


def relevance_score(topic, title, body=""):
    """Prefer precise subject matches over accidental word overlap."""
    query_text = normalize(topic)
    title_text = normalize(title)
    body_text = normalize(body)
    query_words = set(query_text.split())
    title_words = set(title_text.split())
    body_words = set(body_text.split())
    if not query_words or not title_words:
        return 0

    title_coverage = len(query_words & title_words) / len(query_words)
    body_coverage = len(query_words & body_words) / len(query_words)
    title_precision = len(query_words & title_words) / len(title_words)

    score = title_coverage * 65 + body_coverage * 15 + title_precision * 20

    if title_text == query_text:
        score += 100
    elif query_text and (query_text in title_text or title_text in query_text):
        score += 45

    # Penalize titles that merely contain the subject as one word in an
    # unrelated chapter, language lesson, or broad collection.
    extra_title_words = title_words - query_words
    if extra_title_words:
        score -= min(45, len(extra_title_words) * 12)

    # Very short or generic introductions are poor answers even when their
    # titles happen to match.
    if len(body_text) < 100:
        score -= 20
    generic_openings = (
        "welcome to the", "this book is about", "this wikibook",
        "in this chapter", "this page"
    )
    if body_text.startswith(generic_openings):
        score -= 25

    return round(max(0, score), 2)
def select_best_source(question):
    """Search all five sites and reject weak or misleading matches."""
    topic = extract_topic(question) or question.strip()
    searches = (
        lambda: search_wikipedia(question),
        lambda: search_wikidata_source(topic),
        lambda: search_dbpedia(topic),
        lambda: search_mediawiki_site(
            WIKIBOOKS_API, "Wikibooks", topic,
            "https://en.wikibooks.org/wiki/"
        ),
        lambda: search_mediawiki_site(
            WIKISOURCE_API, "Wikisource", topic,
            "https://en.wikisource.org/wiki/"
        ),
    )
    candidates = []
    for search in searches:
        try:
            result = search()
        except Exception:
            result = None
        if not result:
            continue

        # Re-score every source consistently using the cleaned subject.
        result["relevance"] = relevance_score(
            topic, result.get("title", ""), result.get("body", "")
        )
        body = normalize(result.get("body", ""))
        if len(body) < 60 or result["relevance"] < 35:
            continue
        candidates.append(result)

    if not candidates:
        return None

    candidates.sort(
        key=lambda item: (
            item.get("relevance", 0),
            min(len(item.get("body", "")), 1200)
        ),
        reverse=True
    )
    return candidates[0]

