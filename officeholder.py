"""Answer "who is the <office>?" with the person, from Wikipedia's infobox."""
import re

import requests

API = "https://en.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "WIPM/9.2 (personal assistant project)"}
QUESTION = re.compile(
    r"^(?:who\s+is|who's|who\s+are|name)\s+(?:the\s+)?(?:(?:current|present)\s+)?"
    r"(.*\b(?:chief justice|chief minister|prime minister|president|governor|"
    r"mayor|speaker|chief executive|ceo|chairman|chairperson)\b.*?)"
    r"(?:\s+(?:now|today|currently))?[\s?.!]*$", re.IGNORECASE)


def _get(**params):
    params.update(format="json", formatversion=2)
    reply = requests.get(API, params=params, headers=HEADERS, timeout=10)
    reply.raise_for_status()
    return reply.json()


def incumbent_from(wikitext):
    """Name in the infobox's 'incumbent' field, or None."""
    found = re.search(r"\|[ \t]*incumbent[ \t]*=[ \t]*([^\n]+)", wikitext)
    if not found:
        return None
    value = re.sub(r"<!--.*?-->|<ref.*", "", found.group(1))
    link = re.search(r"\[\[(?!File:|Image:)([^\]|]+)(?:\|([^\]]+))?\]\]", value)
    if link:
        return (link.group(2) or link.group(1)).strip()
    value = re.sub(r"\{\{.*?\}\}|'{2,}", "", value).strip()
    return value if value and not value.startswith(("{", "|")) else None


def answer(question):
    """Formatted answer, or None to let the normal research handle it."""
    match = QUESTION.match(question.strip())
    if not match:
        return None
    office = match.group(1)
    wanted = set(re.findall(r"\w+", office.lower())) - {"of", "the"}
    try:
        hits = _get(action="query", list="search", srsearch=office,
                    srlimit=5)["query"]["search"]
    except (requests.RequestException, KeyError, ValueError):
        hits = []
    # The exact title (with redirects) first, then matching search results.
    titles = [office[:1].upper() + office[1:]] + [
        hit["title"] for hit in hits
        if wanted <= set(re.findall(r"\w+", hit["title"].lower()))]
    for title in titles:
        try:
            page = _get(action="parse", page=title, prop="wikitext",
                        section=0, redirects=1)["parse"]
            name = incumbent_from(page["wikitext"])
        except (requests.RequestException, KeyError, ValueError):
            continue
        if name:
            title = page.get("title", title)
            break
    else:
        return None
    return (f"ARTICLE: {title}\nSOURCE: Wikipedia\n"
            f"The current holder of this post is {name}.")


_SHORT = ((r"\bCJI\b", "Chief Justice of India"),
          (r"\bCM(?= of\b)", "Chief Minister"),
          (r"\bPM(?= of\b)", "Prime Minister"),
          (r"\bRBI\b", "Reserve Bank of India"),
          (r"\bISRO\b", "Indian Space Research Organisation"))


def expand(question):
    """Spell out short forms so searches find the right page."""
    for pattern, full in _SHORT:
        question = re.sub(pattern, full, question, flags=re.IGNORECASE)
    return question


_OWNER = re.compile(
    r"^(?:who\s+(?:is|are)\s+(?:the\s+)?(owner|founder)s?\s+of|who\s+(owns|founded|created|invented|developed|made))"
    r"\s+(.+?)[\s?.!]*$", re.IGNORECASE)


def _plain(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def field_from(wikitext, names):
    """First non-empty infobox field among names, as readable text."""
    for name in names:
        found = re.search(
            r"\n\s*\|\s*" + name + r"\s*=(.*?)(?=\n\s*\||\n\}\})", wikitext, re.S)
        if not found:
            continue
        value = re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->", "",
                       found.group(1), flags=re.S)
        links = re.findall(r"\[\[(?!File:|Image:)(?:[^\]|]*\|)?([^\]]+)\]\]", value)
        value = ", ".join(links) if links else re.sub(r"\{\{.*?\}\}|'{2,}", "", value)
        if value.strip(" \n*|{}"):
            return value.strip()
    return None


def owner(question):
    """"Who owns X?" from the infobox of X's own page, or None."""
    match = _OWNER.match(question.strip())
    if not match:
        return None
    verb = (match.group(1) or match.group(2)).lower()
    founder = "found" in verb
    creator = verb in ("created", "invented", "developed", "made")
    thing = re.sub(r"^the\s+", "", match.group(3), flags=re.IGNORECASE)
    try:
        hits = _get(action="query", list="search", srsearch=thing,
                    srlimit=5)["query"]["search"]
        # "parleG" and "Parle-G" count as the same name.
        for title in [thing] + [h["title"] for h in hits
                                if _plain(h["title"]).startswith(_plain(thing))]:
            reply = _get(action="parse", page=title, prop="wikitext",
                         section=0, redirects=1)
            if "parse" not in reply:
                continue
            page = reply["parse"]
            names = (("founders?",) if founder else
                     ("designer", "creator", "inventor", "author", "developer",
                      "founders?", "manufacturer") if creator else
                     ("owners?", "currentowner", "parent", "manufacturer"))
            value = field_from(page["wikitext"], names)
            if value:
                label = ("Founder" if founder else
                         "Creator" if creator else "Owner or maker")
                return (f"ARTICLE: {page['title']}\nSOURCE: Wikipedia\n"
                        f"{label}: {value}.")
    except (requests.RequestException, KeyError, ValueError):
        pass
    return None
