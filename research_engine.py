
import html
import re
import time
import unicodedata
from functools import lru_cache
from urllib.parse import quote

import requests
from bs4 import BeautifulSoup
from ddgs import DDGS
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
        r"\bwhat happens? if\b", r"\bwhat will happen if\b",
        r"\bwhy do we\b", r"\bwhy does\b", r"\bwhy do\b",
        r"\bwhat is\b", r"\bwhat are\b",
        r"\bwho is\b", r"\bwho was\b", r"\bwho were\b",
        r"\bwho wrote\b", r"\bwho invented\b",
        r"\bwho discovered\b", r"\bwhen was\b",
        r"\bwhen did\b", r"\bwhere is\b", r"\bwhere was\b",
        r"\bhow does\b", r"\bhow do\b", r"\bhow did\b",
        r"\bexplain\b", r"\bdescribe\b", r"\bdefine\b",
        r"\btell me about\b", r"\bgive me information about\b",
        r"\binform me about\b",
    ]
    for pattern in patterns:
        topic = re.sub(pattern, " ", topic)
    topic = re.sub(
        r"\b(to an? \d+(?:st|nd|rd|th)? grader|for class \d+|"
        r"for grade \d+|in simple words|in simple language|"
        r"briefly|in short|in detail|for beginners)\b", " ", topic
    )
    topic = re.sub(r"[?!.,]", " ", topic)
    topic = re.sub(r"\s+", " ", topic).strip()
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
            "exintro": 0,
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


def search_wikipedia(question, topic=None):
    topic = str(topic or extract_topic(question) or question).strip()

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


SEARCH_STOPWORDS = {
    "a", "an", "the", "of", "for", "to", "in", "on", "at", "by", "with",
    "is", "are", "was", "were", "what", "who", "when", "where", "why",
    "how", "does", "do", "did", "can", "could", "would", "should",
    "please", "tell", "me", "about", "explain", "describe", "define",
    "latest", "recent", "current", "new", "newest", "stable", "version",
    "versions", "include", "including", "source", "sources", "article",
    "articles", "find", "three", "independent", "compare", "comparison",
    "difference", "between", "developments", "development", "programme",
    "program", "programmes", "programs", "explain"
}


def optimized_search_topic(question, topic=None):
    """Turn natural-language questions into focused search queries."""
    text = normalize(question)

    # Version questions must search for the language's official release,
    # not generic pages containing words such as "latest" or "sources".
    if re.search(r"\bpython\b", text) and re.search(
        r"\b(latest|newest|current|stable)\b", text
    ) and re.search(r"\b(version|release)\b", text):
        return "Python programming language latest stable release"

    match = re.search(
        r"who is (?:the )?(?:current )?ceo of (.+)", text
    )
    if match:
        company = re.sub(
            r"\\b(?:include|with|give|provide)\\b.*$",
            "",
            match.group(1)
        ).strip()
        return company or match.group(1).strip()

    if "quantum computing" in text:
        return "quantum computing recent research breakthroughs"

    if "black hole" in text and re.search(r"\b(form|formation|formed)\b", text):
        return "black hole formation"

    cleaned = normalize(topic or extract_topic(question))
    words = [word for word in cleaned.split() if word not in SEARCH_STOPWORDS]
    return " ".join(words) or cleaned


def relevance_score(topic, title, body=""):
    """Score meaningful topical overlap, ignoring generic question wording."""
    query_text = normalize(topic)
    title_text = normalize(title)
    body_text = normalize(body)

    query_words = {
        word for word in query_text.split()
        if word not in SEARCH_STOPWORDS
    }
    title_words = set(title_text.split())
    body_words = set(body_text.split())

    if not query_words or not title_words:
        return 0

    # Search modifiers describe the requested angle, not the subject itself.
    # Excluding them prevents words such as "explanation" from lowering recall.
    modifiers = {
        "explanation", "explain", "process", "mechanism", "biology",
        "function", "importance", "types", "type", "examples", "example",
        "research", "overview", "definition", "study", "working"
    }
    core_words = query_words - modifiers
    if not core_words:
        core_words = query_words

    title_matches = core_words & title_words
    body_matches = core_words & body_words
    all_matches = title_matches | body_matches

    # A match in the title is stronger, but a clear match in the snippet
    # can still identify a relevant subtopic whose title uses different words.
    coverage = len(all_matches) / len(core_words)
    title_coverage = len(title_matches) / len(core_words)
    body_coverage = len(body_matches) / len(core_words)

    score = coverage * 65 + title_coverage * 20 + body_coverage * 15

    if title_text == query_text:
        score += 25
    elif query_text and query_text in title_text:
        score += 15

    # Reward a complete multiword subject phrase in the title or snippet.
    if len(core_words) > 1:
        core_phrase = " ".join(word for word in query_text.split()
                               if word in core_words)
        if core_phrase and (core_phrase in title_text or core_phrase in body_text):
            score += 10

    # Keep a modest penalty for very broad titles, without rejecting related
    # pages simply because their title contains extra descriptive words.
    if title_words and not title_matches:
        score -= 10

    if len(body_text) < 40:
        score -= 10

    return round(max(0, min(100, score)), 2)

def search_mediawiki_site(api_url, site_name, topic, base_url):
    """Search a Wikimedia sister project and retrieve its lead text."""
    try:
        response = SESSION.get(
            api_url,
            params={"action": "query", "list": "search",
                    "srsearch": topic, "srlimit": 5, "format": "json"},
            timeout=15
        )
        response.raise_for_status()
        pages = response.json().get("query", {}).get("search", [])
        best = None
        for page in pages:
            title = page.get("title", "")
            if not title:
                continue
            article_response = SESSION.get(
                api_url,
                params={"action": "query", "prop": "extracts",
                        "explaintext": 1, "exintro": 1, "exchars": 3500,
                        "redirects": 1, "titles": title, "format": "json"},
                timeout=15
            )
            article_response.raise_for_status()
            page_data = article_response.json().get("query", {}).get("pages", {})
            body = next(
                (item.get("extract", "") for item in page_data.values()), ""
            )
            body = html.unescape(re.sub(r"\s+", " ", body)).strip()
            if len(body) < 40:
                continue
            score = relevance_score(topic, title, body)
            candidate = {
                "title": title, "body": body, "source": site_name,
                "url": base_url + quote(title.replace(" ", "_")),
                "topic": topic, "relevance": score
            }
            if best is None or score > best["relevance"]:
                best = candidate
        return best
    except (requests.RequestException, ValueError, KeyError):
        return None


def search_dbpedia(topic):
    """Retrieve a description from DBpedia's lookup service."""
    try:
        response = SESSION.get(
            DBPEDIA_LOOKUP_API,
            params={"query": topic, "format": "JSON", "maxResults": 5},
            headers={**HEADERS, "Accept": "application/json"},
            timeout=15
        )
        response.raise_for_status()
        docs = response.json().get("docs", [])
        best = None
        for item in docs:
            title = item.get("label", [""])[0]
            description = item.get("comment", [""])[0]
            resource = item.get("resource", [""])[0]
            if not title or not description:
                continue
            score = relevance_score(topic, title, description)
            candidate = {
                "title": title, "body": html.unescape(description),
                "source": "DBpedia",
                "url": resource or "https://www.dbpedia.org/",
                "topic": topic, "relevance": score
            }
            if best is None or score > best["relevance"]:
                best = candidate
        return best
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return None


def search_wikidata_source(topic):
    """Use Wikidata's structured entity description as a result."""
    entity = search_wikidata(topic)
    if not entity or not entity.get("description"):
        return None
    description = entity["description"].strip()
    return {
        "title": entity["label"], "body": description,
        "source": "Wikidata",
        "url": "https://www.wikidata.org/wiki/" + entity["id"],
        "topic": topic,
        "relevance": relevance_score(topic, entity["label"], description),
        "wikidata_id": entity["id"],
        "entity_description": description,
        "entity_label": entity["label"]
    }


def search_duckduckgo_source(topic):
    """Search DuckDuckGo and retrieve the most relevant readable result."""
    try:
        search_results = list(DDGS().text(
            topic,
            max_results=6,
            safesearch="moderate",
        ))
    except Exception:
        return None

    candidates = []
    for item in search_results:
        title = str(item.get("title", "")).strip()
        url = str(item.get("href", "")).strip()
        snippet = str(item.get("body", "")).strip()

        if not title or not url or not url.startswith(("http://", "https://")):
            continue

        body = snippet
        try:
            response = SESSION.get(url, timeout=10, allow_redirects=True)
            response.raise_for_status()
            content_type = response.headers.get("Content-Type", "").lower()
            if "text/html" in content_type:
                soup = BeautifulSoup(response.text, "html.parser")
                for element in soup(["script", "style", "nav", "footer",
                                     "header", "aside", "form", "noscript"]):
                    element.decompose()

                article = soup.find("article") or soup.find("main") or soup.body
                if article:
                    extracted = " ".join(article.stripped_strings)
                    if len(extracted) > len(body):
                        body = extracted[:12000]
        except requests.RequestException:
            pass

        body = html.unescape(re.sub(r"\s+", " ", body)).strip()
        if len(body) < 40:
            continue

        score = relevance_score(topic, title, body)
        candidates.append({
            "title": title,
            "body": body,
            "source": "DuckDuckGo",
            "url": url,
            "topic": topic,
            "relevance": score,
        })

    if not candidates:
        return None

    return max(candidates, key=lambda result: result["relevance"])


def select_best_source(question, topic=None):
    """Search providers using a focused topic and reject weak matches."""
    topic = optimized_search_topic(question, topic)
    searches = (
        lambda: search_duckduckgo_source(topic),
        lambda: search_wikipedia(question, topic),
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
        title_text = normalize(result.get("title", ""))
        if len(body) < 60 or result["relevance"] < 48:
            continue

        # Definition questions require an exact subject title or an opening
        # sentence that starts by defining the requested subject. A single
        # shared word (for example, "pornography" in a film title) is not enough.
        if detect_intent(question) == "definition":
            subject = normalize(topic)
            opening_text = body[:500].strip()
            first_sentence = re.split(r"(?<=[.!?])\\s+", opening_text, maxsplit=1)[0]
            first_sentence = normalize(first_sentence)
            title_match = title_text == subject
            opening_match = bool(
                subject and (
                    first_sentence.startswith(subject + " is ")
                    or first_sentence.startswith(subject + " refers to ")
                    or first_sentence.startswith(subject + " is the ")
                )
            )
            if not (title_match or opening_match):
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
        "python programming language": (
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

        "porn": (
            "Pornography is sexually explicit material made primarily "
            "for adults. It is not a reliable source of information about "
            "real relationships, consent, or sexual health."
        ),
        "pornography": (
            "Pornography is sexually explicit material made primarily "
            "for adults. It is not a reliable source of information about "
            "real relationships, consent, or sexual health."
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


def generate_answer(question, result, topic=None, intent=None):
    """
    Build a concise, question-focused answer from retrieved source text.
    This is extractive and rule-based: it does not invent missing facts.
    """
    body = re.sub(r"\s+", " ", str(result.get("body", ""))).strip()
    if not body:
        return ""

    sentences = [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", body)
        if sentence.strip()
    ]
    if not sentences:
        return ""

    question_text = normalize(question)
    intent = intent or detect_intent(question)

    # Questions asking who created/invented something need the sentence
    # that names the creator, not merely the article's opening definition.
    if intent in ("inventor", "discoverer", "author"):
        patterns = {
            "inventor": (
                r"\b(invented|created|developed|designed|built|"
                r"programmed|founded|originated|began working on)\b",
                r"\b(by|creator|inventor|developed by|created by)\b",
            ),
            "discoverer": (
                r"\b(discovered|identified|observed|first described)\b",
                r"\b(by|discovered by|identified by)\b",
            ),
            "author": (
                r"\b(written by|wrote|authored|author)\b",
                r"\b(by|written by|authored by)\b",
            ),
        }
        primary, secondary = patterns[intent]
        matches = [
            sentence for sentence in sentences
            if re.search(primary, sentence, re.IGNORECASE)
            and re.search(secondary, sentence, re.IGNORECASE)
        ]
        if matches:
            return shorten_answer(" ".join(matches[:2]), max_sentences=2, max_chars=500)

        # Common factual wording in the Python article.
        if normalize(topic or "") == "python" and intent == "inventor":
            for sentence in sentences:
                if "guido van rossum" in sentence.casefold() and re.search(
                    r"\b(began working|created|developed|designed)\b",
                    sentence,
                    re.IGNORECASE,
                ):
                    return "Python was created by Guido van Rossum. " + sentence

    # For person questions, the article's lead normally identifies the
    # person. Return a short lead rather than the entire biography.
    if re.match(r"^(who|what)\b", question_text):
        lead = sentences[:3]
        return shorten_answer(" ".join(lead), max_sentences=3, max_chars=650)

    # General questions: select a few source sentences containing the
    # subject's key terms, preserving their original order.
    subject_words = set(normalize(topic or "").split())
    ranked = []
    for index, sentence in enumerate(sentences):
        words = set(normalize(sentence).split())
        overlap = len(subject_words & words)
        score = overlap * 3
        if index == 0:
            score += 2
        if re.search(r"\b(is|are|means|refers to|because|therefore)\b", sentence, re.I):
            score += 1
        ranked.append((score, index, sentence))

    chosen = sorted(ranked, key=lambda item: (-item[0], item[1]))[:3]
    chosen.sort(key=lambda item: item[1])
    return shorten_answer(" ".join(item[2] for item in chosen), max_sentences=3, max_chars=650)


def search_related_wikipedia(topic, angle):
    """Find several substantial, distinct Wikipedia articles about the subject."""
    topic_words = set(normalize(topic).split())
    if not topic_words:
        return []

    queries = (f"{topic} {angle}", topic, f"{angle} of {topic}")
    candidates = {}
    try:
        for query in queries:
            for page in get_wikipedia_results(query):
                title = page.get("title", "").strip()
                title_key = normalize(title)
                title_words = set(title_key.split())
                if not title or not (topic_words & title_words):
                    continue

                if len(topic_words) > 1:
                    overlap = len(topic_words & title_words) / len(topic_words)
                    if overlap < 0.5:
                        continue

                score = relevance_score(topic, title, page.get("snippet", ""))
                previous = candidates.get(title_key)
                if previous is None or score > previous["relevance"]:
                    candidates[title_key] = {"title": title, "relevance": score}

        ranked = sorted(candidates.values(),
                        key=lambda item: item["relevance"], reverse=True)
        results = []
        for item in ranked:
            title = item["title"]
            body = get_article(title)
            body = html.unescape(re.sub(r"\s+", " ", body)).strip()
            if len(body.split()) < 80:
                continue

            results.append({
                "title": title,
                "body": body,
                "source": "Wikipedia",
                "url": "https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_")),
                "topic": title,
                "relevance": item["relevance"],
            })
            if len(results) >= 3:
                break
        return results
    except (requests.RequestException, ValueError, KeyError):
        return []


def expand_research(topic, primary_result, minimum_words=3000):
    """Combine substantial, distinct related articles until the target is met."""
    primary_body = primary_result.get("body", "").strip()
    combined_parts = [primary_body] if primary_body else []
    word_count = len(primary_body.split())

    if word_count >= minimum_words:
        primary_result["research_expanded"] = False
        primary_result["research_word_count"] = word_count
        primary_result["research_target_reached"] = True
        return primary_result

    angles = (
        "process", "stages", "types", "importance", "applications",
        "examples", "history", "biology", "chemical reactions", "ecology",
    )
    related_sources = []
    seen_titles = {normalize(primary_result.get("title", ""))}

    for angle in angles:
        for candidate in search_related_wikipedia(topic, angle):
            title = candidate.get("title", "").strip()
            title_key = normalize(title)
            if not title_key or title_key in seen_titles:
                continue

            body = candidate.get("body", "").strip()
            body_words = len(body.split())
            if body_words < 80:
                continue

            seen_titles.add(title_key)
            combined_parts.append(body)
            word_count += body_words
            related_sources.append({
                "title": title,
                "source": candidate.get("source", ""),
                "url": candidate.get("url", ""),
                "topic": title,
            })
            if word_count >= minimum_words:
                break
        if word_count >= minimum_words:
            break

    primary_result["body"] = "\n\n".join(combined_parts)
    primary_result["research_expanded"] = bool(related_sources)
    primary_result["research_word_count"] = word_count
    primary_result["research_target_reached"] = word_count >= minimum_words
    primary_result["expanded_topics"] = [item["topic"] for item in related_sources]
    primary_result["related_sources"] = related_sources
    return primary_result


def search_current_officeholder(question):
    """Resolve supported current national officeholders from Wikidata statements."""
    normalized = normalize(question)

    countries = {
        "united states": ("Q30", "P35", "President of the United States"),
        "usa": ("Q30", "P35", "President of the United States"),
        "us": ("Q30", "P35", "President of the United States"),
        "america": ("Q30", "P35", "President of the United States"),
        "india": ("Q668", "P6", "Prime Minister of India"),
    }

    if not re.search(r"\bwho is\b|\bwho s the\b", normalized):
        return None

    is_president = "president" in normalized
    is_prime_minister = "prime minister" in normalized
    if not (is_president or is_prime_minister):
        return None

    selected = None
    for country, details in countries.items():
        if country in normalized:
            selected = details
            break
    if not selected:
        return None

    country_id, property_id, position = selected
    if is_president and property_id != "P35":
        return None
    if is_prime_minister and property_id != "P6":
        return None

    try:
        response = SESSION.get(
            WIKIDATA_API,
            params={
                "action": "wbgetentities",
                "ids": country_id,
                "props": "claims",
                "format": "json"
            },
            timeout=15
        )
        response.raise_for_status()
        entity = response.json().get("entities", {}).get(country_id, {})
        statements = entity.get("claims", {}).get(property_id, [])

        # Prefer the preferred-rank statement, then a normal-rank statement.
        statements.sort(
            key=lambda statement: (
                statement.get("rank") == "preferred",
                statement.get("rank") == "normal"
            ),
            reverse=True
        )
        person_id = None
        for statement in statements:
            value = (
                statement.get("mainsnak", {})
                .get("datavalue", {})
                .get("value", {})
            )
            if isinstance(value, dict) and value.get("id"):
                person_id = value["id"]
                break

        if not person_id:
            return None

        person = get_entity_details(person_id)
        if not person.get("label"):
            return None

        return {
            "title": position,
            "body": f"{person['label']} is the current officeholder for {position}.",
            "source": "Wikidata",
            "url": f"https://www.wikidata.org/wiki/{person_id}",
            "topic": position,
            "relevance": 100,
            "wikidata_id": person_id,
            "entity_description": person.get("description", ""),
            "entity_label": person["label"],
            "answer": f"The current {position} is {person['label']}.",
            "intent": "current_officeholder",
        }
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return None



def search_company_leadership(question):
    """Resolve company founders, CEOs, and chairpersons from Wikidata."""
    normalized = normalize(question)
    patterns = (
        ("founder", r"who is (?:the )?founder of (.+)"),
        ("founder", r"who founded (.+)"),
        ("ceo", r"who is (?:the )?(?:current )?ceo of (.+)"),
        ("chairperson", r"who is (?:the )?(?:current )?chairperson of (.+)"),
        ("chairperson", r"who is (?:the )?chairman of (.+)"),
    )

    relation = None
    company_name = None
    for candidate_relation, pattern in patterns:
        match = re.fullmatch(pattern, normalized)
        if match:
            relation = candidate_relation
            company_name = match.group(1).strip()
            break

    if not relation or not company_name:
        return None

    property_ids = {
        "founder": "P112",
        "ceo": "P169",
        "chairperson": "P488",
    }

    try:
        company = search_wikidata(company_name)
        if not company or not company.get("id"):
            return None

        response = SESSION.get(
            WIKIDATA_API,
            params={
                "action": "wbgetentities",
                "ids": company["id"],
                "props": "claims",
                "format": "json",
            },
            timeout=15,
        )
        response.raise_for_status()
        entity = response.json().get("entities", {}).get(company["id"], {})
        statements = entity.get("claims", {}).get(property_ids[relation], [])

        statements = sorted(
            statements,
            key=lambda statement: (
                statement.get("rank") == "preferred",
                statement.get("rank") == "normal",
            ),
            reverse=True,
        )

        people = []
        seen_ids = set()
        for statement in statements:
            value = (
                statement.get("mainsnak", {})
                .get("datavalue", {})
                .get("value", {})
            )
            person_id = value.get("id") if isinstance(value, dict) else None
            if not person_id or person_id in seen_ids:
                continue
            seen_ids.add(person_id)
            person = get_entity_details(person_id)
            if person.get("label"):
                people.append(person)

        if not people:
            return None

        names = [person["label"] for person in people]
        if relation == "founder":
            role = "founder" if len(names) == 1 else "founders"
            answer = f"{company['label']} was founded by " + ", ".join(names) + "."
            title = f"Founders of {company['label']}"
        else:
            role_name = "CEO" if relation == "ceo" else "chairperson"
            answer = f"The {role_name} of {company['label']} is {names[0]}."
            title = f"{role_name} of {company['label']}"

        return {
            "title": title,
            "body": answer,
            "source": "Wikidata",
            "url": "https://www.wikidata.org/wiki/" + company["id"],
            "topic": company["label"],
            "relevance": 100,
            "wikidata_id": company["id"],
            "entity_description": company.get("description", ""),
            "entity_label": company["label"],
            "answer": answer,
            "intent": "company_" + relation,
        }
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return None


DEFINITION_TOPIC_ALIASES = {
    "porn": "pornography",
    "ai": "artificial intelligence",
    "python programming language": "python",
}


def search_latest_python_release():
    """Read the latest stable Python 3.x release from Python.org itself."""
    try:
        response = SESSION.get("https://www.python.org/downloads/", timeout=20)
        response.raise_for_status()
        page_text = BeautifulSoup(response.text, "html.parser").get_text(" ", strip=True)
        versions = re.findall(r"\bPython\s+(3\.\d+\.\d+)\b", page_text)
        if not versions:
            return None

        version = max(
            versions,
            key=lambda value: tuple(int(part) for part in value.split("."))
        )
        return {
            "title": f"Python {version}",
            "body": f"Python.org lists Python {version} as its latest stable Python 3 release.",
            "source": "Python.org",
            "url": "https://www.python.org/downloads/",
            "topic": "Python latest stable release",
            "relevance": 100,
            "answer": f"According to the official Python.org downloads page, the latest stable Python 3 release listed is Python {version}.",
            "intent": "current_version",
        }
    except (requests.RequestException, ValueError):
        return None


def research_question(question, topic=None):
    question = correct_question(question)
    topic = str(topic or extract_topic(question)).strip()
    intent = detect_intent(question)
    normalized_topic = normalize(topic)
    topic = DEFINITION_TOPIC_ALIASES.get(normalized_topic, topic)

    # Prefer the authoritative release page for Python version questions.
    if (
        re.search(r"\bpython\b", normalize(question))
        and re.search(r"\b(latest|newest|current|stable)\b", normalize(question))
        and re.search(r"\b(version|release)\b", normalize(question))
    ):
        release = search_latest_python_release()
        if release:
            return release

    detailed_request = bool(re.search(
        r"\b(in detail|in depth|detailed|more detail|more details|"
        r"elaborate|thoroughly|comprehensive)\b",
        normalize(question)
    ))

    # Built-in definitions must not depend on external article retrieval.
    # Otherwise a valid local explanation is lost whenever every source
    # rejects the topic or the network is unavailable.
    builtin_answer = (
        simple_explanation(topic)
        if intent in ("definition", "general") and not detailed_request
        else None
    )
    if builtin_answer:
        return {
            "title": topic.title(),
            "body": builtin_answer,
            "source": "WIPM Built-in Knowledge",
            "url": "",
            "topic": topic,
            "relevance": 100,
            "answer": builtin_answer,
            "intent": intent,
        }

    # Resolve current officeholders from structured, live Wikidata statements.
    current_officeholder = search_current_officeholder(question)
    if current_officeholder:
        return current_officeholder

    # Resolve company founders and executives from structured Wikidata claims.
    company_leadership = search_company_leadership(question)
    if company_leadership:
        return company_leadership

    # Handle common capital-of-country questions directly rather than
    # allowing a broad search to select an unrelated result.
    normalized_question = normalize(question)
    india_capital_question = bool(re.fullmatch(
        r"(what is the )?capital of india|india s capital|indias capital",
        normalized_question
    ))
    usa_capital_question = bool(re.fullmatch(
        r"(what is the )?capital of (the )?(usa|us|united states|america)|"
        r"(what is )?(the )?capital of america|"
        r"america s capital|americas capital|"
        r"(what is )?(the )?capital of the united states",
        normalized_question
    ))

    if india_capital_question or usa_capital_question:
        country_capital = "New Delhi" if india_capital_question else "Washington, D.C."
        result = search_wikipedia(country_capital)
        if not result:
            return None
        if india_capital_question:
            result["answer"] = (
                "New Delhi is the capital of India. It is the seat of "
                "the Government of India."
            )
        else:
            result["answer"] = (
                "Washington, D.C. is the capital of the United States "
                "of America."
            )
        result["intent"] = "location"
        return result

    result = select_best_source(question, topic)

    if not result:
        return None

    # Preserve the primary article before optional research expansion.
    primary_body = result.get("body", "")

    # Expand short source material with related research topics.
    # Many extra downloads: only worth it when detail was asked for.
    if detailed_request:
        result = expand_research(topic, result, minimum_words=1000)

    # Detailed requests use several sentences from the primary source.
    # Short definition requests may use concise built-in explanations.
    if detailed_request:
        answer = shorten_answer(
            primary_body, max_sentences=8, max_chars=1500
        )
    else:
        answer = (
            simple_explanation(topic)
            if intent in ("definition", "general")
            else None
        )
    used_builtin_explanation = bool(answer)

    # Keep the book-author example.
    if (
        intent == "author"
        and normalize(topic) == "the hobbit"
    ):
        answer = (
            "The Hobbit was written by J. R. R. Tolkien "
            "and first published in 1937."
        )

    # Generate a concise answer focused on the user's actual question.
    if not answer:
        answer = generate_answer(
            question, result, topic=topic, intent=intent
        )

    # Add a short related-research note only for explanatory questions.
    elif (
        not used_builtin_explanation
        and result.get("research_expanded")
        and intent in ("definition", "process", "reason", "general")
    ):
        related_summary = shorten_answer(
            result["body"], max_sentences=3, max_chars=500
        )
        if related_summary and related_summary not in answer:
            answer = answer + "\n\nFurther reading: " + related_summary

    if not answer:
        return None

    result["answer"] = answer
    result["intent"] = intent

    return result


# ============================================================
# OUTPUT FORMATTING
# ============================================================

_CACHE = {}
_research_fresh = research_question


def research_question(question, topic=None):
    """Reuse a successful answer for an hour instead of searching again."""
    key = (normalize(question), normalize(str(topic or "")))
    saved = _CACHE.get(key)
    if saved and time.monotonic() - saved[0] < 3600:
        return dict(saved[1])
    result = _research_fresh(question, topic=topic)
    if result:
        if len(_CACHE) >= 100:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = (time.monotonic(), dict(result))
    return result


def format_research(result):
    if not result:
        return (
            "\nWIPM couldn't find a sufficiently relevant article.\n"
            "Try asking with a more specific topic.\n"
        )

    return (
        "\n=======================================================\n"
        f"RESEARCH: {result['title']}\n"
        f"Source: {result.get('source', 'Wikipedia')}\n"
        f"Intent: {result['intent']}\n"
        + (
            f"Identified as: {result['entity_description']} "
            f"(Wikidata {result['wikidata_id']})\n"
            if result.get("wikidata_id") else ""
        )
        + "\nANSWER:\n"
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
