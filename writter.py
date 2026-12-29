"""WIPM Independent Writer (writter.py) — zero AI APIs, zero LLMs.

Composes essays, passages, paragraphs, and formal applications/letters on its
own using free online dictionaries and public encyclopaedia sources:
    * Free Dictionary API (dictionaryapi.dev) for definitions & synonyms.
    * Wikipedia API for verified factual background sentences.
    * Existing ``websearch.py`` as an optional fallback for broader topics.
    * Structured templates for formal applications and letters.

Groq and Ollama are NEVER called by this module.
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import requests

import writing_research

AGENT = {"User-Agent": "WIPM/9.3 (educational research project)"}
DICT_API = "https://api.dictionaryapi.dev/api/v2/entries/en/"
WIKI_API = "https://en.wikipedia.org/w/api.php"

_WRITING_REQUEST = re.compile(
    r"^\s*(?:please\s+|can you\s+|could you\s+)?"
    r"(?:write|draft|compose|prepare|give me)\s+"
    r"(?:a|an|some|short|long|brief|formal|informal|simple|good|\d+\s+words?|\s)*"
    r"\b(?:paragraph|passage|essay|application|letter|email|mail|notice|speech|composition)\b",
    re.IGNORECASE,
)

_CODE_EXCLUSION = re.compile(
    r"\b(?:python|javascript|typescript|java|c\+\+|c#|rust|golang|sql|html|css|"
    r"bash|code|script|program|function|algorithm|gui|tkinter|flask|django|"
    r"android|ios|web\s+app(?:lication)?|desktop\s+app(?:lication)?|"
    r"mobile\s+app(?:lication)?|calculator\s+app(?:lication)?)\b",
    re.IGNORECASE,
)

_STOP = frozenset(
    "a an the is are was were of in on to for and or about with by from at as "
    "write draft compose prepare give me short long brief formal informal simple "
    "good essay passage paragraph composition article please can you could".split()
)


def is_writing_request(message: str) -> bool:
    """True for essays/passages/paragraphs/applications/letters (never coding)."""
    text = message.strip()
    if not text or _CODE_EXCLUSION.search(text):
        return False
    return bool(_WRITING_REQUEST.match(text))


# --------------------------------------------------------------------------
# Topic extraction & text cleaning
# --------------------------------------------------------------------------

def extract_topic(prompt: str) -> str:
    """Pull the subject phrase out of 'write an essay on plants' -> 'plants'."""
    text = prompt.strip().rstrip(".?!")
    match = re.search(
        r"\b(?:on|about|regarding|for|titled)\s+(?:the\s+|a\s+|an\s+)?(.+)$",
        text,
        re.IGNORECASE,
    )
    candidate = match.group(1) if match else text
    # Strip trailing qualifiers like "in 200 words"
    candidate = re.sub(r"\s+in\s+(?:about\s+)?\d+\s+words?\b.*$", "", candidate, flags=re.I)
    candidate = re.sub(r"\s+with\s+(?:simple|easy)\s+words?\b.*$", "", candidate, flags=re.I)
    return " ".join(candidate.split()).strip()


def _clean_text(text: str) -> str:
    """Remove Wikipedia footnote markers like [1], [note 1] and tidy spaces."""
    cleaned = re.sub(r"\[\s*(?:note\s+)?\d+\s*\]", "", text, flags=re.I)
    cleaned = re.sub(r"\s+([.,;:!?])", r"\1", cleaned)
    cleaned = re.sub(r"\(\s*\)", "", cleaned)
    return " ".join(cleaned.split()).strip()


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", _clean_text(text))
    return [
        p.strip() for p in parts
        if 45 <= len(p.strip()) <= 320 and not p.strip().startswith(("See also", "References"))
    ]


def _word_set(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 2 and w not in _STOP}


def _dedupe_sentences(sentences: list[str], limit: int = 8) -> list[str]:
    """Keep distinct, informative sentences (skip near-duplicates)."""
    chosen: list[str] = []
    chosen_sets: list[set[str]] = []
    for sent in sentences:
        ws = _word_set(sent)
        if not ws:
            continue
        if any(len(ws & prev) / max(1, min(len(ws), len(prev))) >= 0.7 for prev in chosen_sets):
            continue
        chosen.append(sent)
        chosen_sets.append(ws)
        if len(chosen) >= limit:
            break
    return chosen


# --------------------------------------------------------------------------
# Free online sources (Dictionary API + Wikipedia + optional websearch)
# --------------------------------------------------------------------------

def fetch_dictionary(topic: str) -> dict:
    """Fetch definition, part of speech, example, and synonyms from dictionaryapi.dev."""
    word = topic.split()[0].lower().strip(".,?!") if topic else ""
    candidates = [word]
    if word.endswith("s") and len(word) > 3:
        candidates.append(word[:-1])
    for term in candidates:
        try:
            reply = requests.get(DICT_API + quote(term), headers=AGENT, timeout=6)
            if reply.status_code != 200:
                continue
            entries = reply.json()
            if not isinstance(entries, list) or not entries:
                continue
            meanings = entries[0].get("meanings") or []
            if not meanings:
                continue
            meaning = meanings[0]
            defs = meaning.get("definitions") or []
            if not defs:
                continue
            synonyms: list[str] = []
            for m in meanings:
                synonyms.extend(m.get("synonyms") or [])
                for d in (m.get("definitions") or []):
                    synonyms.extend(d.get("synonyms") or [])
            return {
                "word": term,
                "part_of_speech": meaning.get("partOfSpeech", ""),
                "definition": _clean_text(defs[0].get("definition", "")),
                "example": _clean_text(defs[0].get("example", "")),
                "synonyms": list(dict.fromkeys(s for s in synonyms if s.isalpha()))[:5],
                "source": f"https://api.dictionaryapi.dev/api/v2/entries/en/{quote(term)}",
            }
        except (requests.RequestException, ValueError, KeyError, IndexError):
            continue
    return {}


def fetch_wikipedia(topic: str) -> dict:
    """Fetch plain-text introductory extract from English Wikipedia."""
    if not topic:
        return {}
    try:
        search_reply = requests.get(
            WIKI_API,
            params={
                "action": "query",
                "list": "search",
                "srsearch": topic,
                "srlimit": 3,
                "format": "json",
            },
            headers=AGENT,
            timeout=7,
        )
        search_reply.raise_for_status()
        hits = (search_reply.json().get("query") or {}).get("search") or []
        if not hits:
            return {}
        # Prefer exact/closest title match
        topic_words = _word_set(topic)
        best = max(
            hits,
            key=lambda h: (
                3 * len(topic_words & _word_set(h.get("title", "")))
                + len(topic_words & _word_set(h.get("snippet", "")))
            ),
        )
        title = best["title"]
        ext_reply = requests.get(
            WIKI_API,
            params={
                "action": "query",
                "prop": "extracts",
                "exintro": True,
                "explaintext": True,
                "titles": title,
                "format": "json",
            },
            headers=AGENT,
            timeout=7,
        )
        ext_reply.raise_for_status()
        pages = (ext_reply.json().get("query") or {}).get("pages") or {}
        page = next(iter(pages.values()), {})
        extract = _clean_text(page.get("extract", ""))
        if not extract:
            return {}
        return {
            "title": title,
            "extract": extract,
            "sentences": _split_sentences(extract),
            "url": f"https://en.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}",
        }
    except (requests.RequestException, ValueError, KeyError, StopIteration):
        return {}


def _fetch_web_fallback(topic: str) -> list[str]:
    try:
        import websearch
        results = websearch.search(topic)
        texts = [r["text"] for r in results[:3] if r.get("text")]
        return _split_sentences(" ".join(texts))
    except Exception:
        return []


# --------------------------------------------------------------------------
# Formal application / letter composer (offline template, zero APIs)
# --------------------------------------------------------------------------

def _target_words(prompt: str) -> int | None:
    """Extract requested word count like 'in 120 words', if given."""
    match = re.search(r"\b(?:in|about|around|under)?\s*(\d{2,4})\s+words?\b", prompt, re.I)
    if not match:
        return None
    count = int(match.group(1))
    return max(40, min(600, count))


def _trim_to_words(sentences: list[str], target: int | None) -> list[str]:
    if not target or not sentences:
        return sentences
    kept: list[str] = []
    total = 0
    for sent in sentences:
        w = len(sent.split())
        if kept and total + w > target + 20:
            break
        kept.append(sent)
        total += w
        if total >= target:
            break
    return kept or sentences[:1]


def _write_application(prompt: str) -> str:
    lower = prompt.lower()

    # Notice template
    if re.search(r"\bnotice\b", lower):
        topic = extract_topic(prompt) or "upcoming event"
        return (
            "[SCHOOL / ORGANIZATION NAME]\n"
            "NOTICE\n"
            "[Date]\n\n"
            f"Subject: {topic.title()}\n\n"
            f"This is to inform all students/members about {topic}. "
            "Everyone concerned is requested to take note of the schedule and participate on time.\n\n"
            "For further details, please contact the undersigned.\n\n"
            "[Your Name]\n"
            "[Designation]"
        )

    # Email template
    if re.search(r"\b(?:email|mail)\b", lower):
        topic = extract_topic(prompt) or "follow-up"
        return (
            f"Subject: {topic.title()}\n\n"
            "Dear [Recipient Name],\n\n"
            f"I hope you are doing well. I am writing regarding {topic}. "
            "I would appreciate it if you could review this and let me know your thoughts or next steps at your convenience.\n\n"
            "Please feel free to reach out if you need any additional information.\n\n"
            "Best regards,\n"
            "[Your Name]"
        )

    # Recipient for formal letters / applications
    if re.search(r"\b(?:manager|hr|boss|company|office|employer)\b", lower):
        recipient = "The Manager\n[Company Name]\n[Company Address]"
    elif re.search(r"\b(?:teacher|class teacher)\b", lower):
        recipient = "The Class Teacher\n[School Name]\n[School Address]"
    elif re.search(r"\b(?:editor|newspaper)\b", lower):
        recipient = "The Editor\n[Newspaper Name]\n[City]"
    else:
        recipient = "The Principal\n[School Name]\n[School Address]"

    # Duration
    dur_match = re.search(
        r"\b(\d+|one|two|three|four|five|six|seven)\s+(day|days|week|weeks)\b",
        lower,
    )
    duration = f"{dur_match.group(1)} {dur_match.group(2)}" if dur_match else "two days"

    # Subject & reason
    if "complaint" in lower:
        issue = extract_topic(prompt) or "an ongoing issue"
        subject = f"Complaint Regarding {issue.title()}"
        body = (
            f"I am writing to formally bring to your attention a problem concerning {issue}. "
            "Despite earlier attempts to resolve this matter, the issue continues to cause inconvenience.\n\n"
            "I kindly request you to look into this promptly and take the necessary corrective action. "
            "I would appreciate a response confirming how this will be addressed."
        )
    elif "sick" in lower or "fever" in lower or "ill" in lower or "health" in lower or "medical" in lower:
        subject = f"Application for {duration.title()} Sick Leave"
        body = (
            f"I am writing to inform you that I am unwell and have been advised to take rest. "
            f"Because of my health condition, I will not be able to attend for {duration}.\n\n"
            f"Therefore, I kindly request you to grant me leave for {duration}, from [Start Date] to [End Date]. "
            f"I will make sure to complete all pending work once I return."
        )
    elif "job" in lower or "position" in lower or "internship" in lower:
        role_match = re.search(r"\bfor\s+(?:the\s+|a\s+|an\s+)?([a-zA-Z ]+?)\s+(?:job|position|role|internship)\b", prompt, re.I)
        role = role_match.group(1).strip() if role_match else "[Position Title]"
        subject = f"Application for the Position of {role.title()}"
        body = (
            f"I am writing to express my strong interest in the {role} opportunity at your organization. "
            f"I bring relevant skills, dedication, and a willingness to learn and contribute effectively to your team.\n\n"
            f"I have enclosed my details for your review and would welcome the chance to discuss how I can add value. "
            f"Thank you for your time and consideration."
        )
    elif "urgent" in lower or "family" in lower or "personal" in lower or "wedding" in lower:
        reason = "a wedding in the family" if "wedding" in lower else "an urgent personal matter"
        subject = f"Application for {duration.title()} Leave"
        body = (
            f"I respectfully request leave for {duration} due to {reason}. "
            f"I will be unavailable from [Start Date] to [End Date].\n\n"
            f"I assure you that I will catch up on any missed work promptly after returning. "
            f"I kindly ask for your approval."
        )
    else:
        topic = extract_topic(prompt) or "leave"
        subject = f"Application Regarding {topic.title()}"
        body = (
            f"I am writing to respectfully submit this application regarding {topic}. "
            f"I request your kind attention and approval in this matter.\n\n"
            f"I remain available to provide any additional details needed. "
            f"Thank you for your time and support."
        )

    return (
        "[Your Name]\n"
        "[Class / Department]\n"
        "[Date]\n\n"
        f"To,\n{recipient}\n\n"
        f"Subject: {subject}\n\n"
        "Respected Sir/Madam,\n\n"
        f"{body}\n\n"
        "Yours faithfully,\n"
        "[Your Name]"
    )


# --------------------------------------------------------------------------
# Independent essay / passage composer
# --------------------------------------------------------------------------

def write_essay(prompt: str, short: bool = False) -> str:
    """Research a topic using free dictionaries + Wikipedia and write an essay."""
    topic = extract_topic(prompt)
    if not topic:
        return "Please tell me the topic, e.g.: write an essay on plants"

    with ThreadPoolExecutor(2) as pool:
        dict_future = pool.submit(fetch_dictionary, topic)
        wiki_future = pool.submit(fetch_wikipedia, topic)
        dict_info = dict_future.result()
        wiki_info = wiki_future.result()

    sentences = list(wiki_info.get("sentences") or [])
    if not sentences:
        sentences = _fetch_web_fallback(topic)
    target = _target_words(prompt)
    is_speech = bool(re.search(r"\bspeech\b", prompt, re.I))
    sentences = _dedupe_sentences(sentences, limit=4 if short else 10)
    sentences = _trim_to_words(sentences, target)

    if not dict_info and not sentences:
        return (
            f"I could not gather enough dictionary or encyclopaedia details about '{topic}' "
            "to write a reliable essay right now. Check your internet connection or try a simpler topic."
        )

    display_topic = topic.strip()
    title = display_topic.title() if len(display_topic.split()) <= 5 else (wiki_info.get("title") or display_topic.title())
    parts: list[str] = []

    if is_speech:
        parts.append(f"Good morning everyone. Today, I would like to share a few words about {display_topic}.")

    # 1. Introduction (combining dictionary meaning + opening fact)
    intro_bits: list[str] = []
    if dict_info and dict_info.get("definition"):
        pos = f" ({dict_info['part_of_speech']})" if dict_info.get("part_of_speech") else ""
        defn = dict_info["definition"].rstrip(".")
        intro_bits.append(f"By definition, {dict_info['word']}{pos} refers to: {defn}.")
    if sentences:
        intro_bits.append(sentences[0])
    if intro_bits:
        parts.append(" ".join(intro_bits))

    # 2. Body paragraphs with smooth transitions
    remaining = sentences[1:]
    if not short and remaining:
        mid = max(1, (len(remaining) + 1) // 2)
        parts.append("Furthermore, " + remaining[0][0].lower() + remaining[0][1:] if remaining[0][:1].isupper() and not remaining[0].startswith(("I ", "NASA", "ISRO")) else remaining[0])
        if mid > 1:
            parts[-1] += " " + " ".join(remaining[1:mid])
        if remaining[mid:]:
            first_next = remaining[mid]
            lead = "In addition, " + first_next[0].lower() + first_next[1:] if first_next[:1].isupper() and not first_next.startswith(("I ", "NASA", "ISRO")) else first_next
            tail = " ".join(remaining[mid + 1:])
            parts.append((lead + " " + tail).strip())
    elif short and remaining:
        parts.append(" ".join(remaining[:2]))

    # 3. Vocabulary note / conclusion using natural topic phrase (e.g. "plants", not "plant")
    closing_bits: list[str] = []
    if dict_info and dict_info.get("synonyms") and not short:
        syns = ", ".join(dict_info["synonyms"][:4])
        closing_bits.append(f"Related terms often associated with this subject include {syns}.")
    if is_speech:
        closing_bits.append(f"In conclusion, understanding {display_topic.lower()} helps us make more informed choices. Thank you for listening.")
    else:
        closing_bits.append(
            f"In conclusion, learning more about {display_topic.lower()} helps us understand its role and importance in the world around us."
        )
    parts.append(" ".join(closing_bits))

    sources: list[str] = []
    if dict_info.get("source"):
        sources.append(f"- Dictionary: {dict_info['source']}")
    if wiki_info.get("url"):
        sources.append(f"- Wikipedia: {wiki_info['url']}")

    essay = f"{title}\n\n" + "\n\n".join(parts)
    if sources:
        essay += "\n\nSources:\n" + "\n".join(sources)
    return essay


def write(prompt: str) -> str:
    """Write independently, using internet writing research when available."""
    text = prompt.strip()
    if not text:
        return "Usage: /write an essay on plants   or   /write an application for sick leave"

    research = writing_research.research(text)
    lower = text.lower()
    if re.search(r"\b(?:application|letter|email|mail|notice)\b", lower):
        result = _write_application(text)
    else:
        short = bool(re.search(r"\b(?:short|brief|paragraph|passage)\b", lower)) and "essay" not in lower
        result = write_essay(text, short=short)

    return result + writing_research.format_sources(research)
