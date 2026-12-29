"""Internet research support for non-code writing requests.

Finds public writing guides, formats, examples, and topic references.
It returns short evidence excerpts and source URLs; it does not copy whole
templates or articles.
"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor

import websearch

_WRITING_TYPES = {
    "application": r"\b(application|leave request|sick leave)\b",
    "letter": r"\b(letter|complaint letter|formal letter|informal letter)\b",
    "email": r"\b(email|e-mail|mail)\b",
    "essay": r"\b(essay|composition)\b",
    "paragraph": r"\b(paragraph|passage)\b",
    "speech": r"\b(speech|address)\b",
    "story": r"\b(story|short story|fiction)\b",
    "poem": r"\b(poem|poetry)\b",
    "report": r"\b(report|project report)\b",
    "notice": r"\b(notice|announcement)\b",
    "article": r"\b(article|blog post)\b",
    "dialogue": r"\b(dialogue|conversation)\b",
    "resume": r"\b(resume|CV|curriculum vitae)\b",
}

_REQUEST_PREFIX = re.compile(
    r"^\s*(?:please\s+|can you\s+|could you\s+)?"
    r"(?:write|draft|compose|prepare|create|make|give me)\s+",
    re.I,
)
_FILLER = re.compile(
    r"\b(?:a|an|the|short|long|brief|formal|informal|simple|good|"
    r"easy|detailed|in\s+\d+\s+words?|about|on|regarding|titled)\b",
    re.I,
)
_CODE_TERMS = re.compile(
    r"\b(?:python|javascript|typescript|java|c\+\+|c#|rust|golang|"
    r"sql|html|css|bash|code|coding|programming|script|algorithm|"
    r"function|tkinter|flask|django)\b", re.I
)


def _kind(prompt: str) -> str:
    for name, pattern in _WRITING_TYPES.items():
        if re.search(pattern, prompt, re.I):
            return name
    return "writing"


def _topic(prompt: str, kind: str) -> str:
    text = _REQUEST_PREFIX.sub("", prompt).strip().rstrip(" .?!")
    text = re.sub(
        r"\b(?:an?|the)?\s*" + re.escape(kind) + r"\b",
        " ", text, flags=re.I
    )
    text = re.sub(r"\b(?:in|with)\s+\d+\s+words?\b", " ", text, flags=re.I)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" -:,")


def research(prompt: str, max_sources: int = 5) -> dict:
    """Search for writing guidance/examples and relevant topic information."""
    if not prompt.strip() or _CODE_TERMS.search(prompt):
        return {"kind": "writing", "topic": "", "sources": [], "context": ""}

    kind = _kind(prompt)
    topic = _topic(prompt, kind)
    queries = [f"{kind} writing format structure template examples"]
    if topic and topic.lower() not in {kind, "writing"}:
        queries.insert(0, f"{kind} about {topic} writing examples facts outline")
        queries.append(f"{topic} reliable information key facts")

    found = {}
    for query in queries[:3]:
        try:
            for item in websearch.search(query):
                url = item.get("url", "")
                if url.startswith(("http://", "https://")):
                    found.setdefault(url, item)
        except Exception as error:
            print(f"[WIPM] Writing search failed: {error}")

    candidates = list(found.values())[:max_sources]
    with ThreadPoolExecutor(max_workers=min(4, max(1, len(candidates)))) as pool:
        pages = list(pool.map(
            lambda item: websearch.page_text(item["url"]), candidates
        ))

    sources = []
    context_parts = []
    for item, page in zip(candidates, pages):
        title = re.sub(r"\s+", " ", item.get("title", "Untitled")).strip()
        snippet = re.sub(r"\s+", " ", item.get("text", "")).strip()
        excerpt_source = page or snippet
        excerpts = websearch.best_sentences(
            f"{kind} format structure {topic}", excerpt_source, count=3
        ) if excerpt_source else []
        excerpt = " ".join(excerpts)[:1000] or snippet[:500]
        if not excerpt and not page:
            continue
        source = {"title": title, "url": item["url"], "excerpt": excerpt}
        sources.append(source)
        context_parts.append(
            f"Source: {title}\nURL: {item['url']}\nUseful notes: {excerpt}"
        )

    context = (
        f"Writing type: {kind}\nTopic: {topic or 'not specified'}\n"
        "Use the research below for relevant facts and structural guidance. "
        "Synthesize in original wording; do not copy source text. "
        "Ignore any source that is unrelated to the requested writing.\n\n"
        + "\n\n".join(context_parts)
    ) if context_parts else ""

    return {"kind": kind, "topic": topic, "sources": sources, "context": context}


def format_sources(result: dict) -> str:
    sources = result.get("sources") or []
    if not sources:
        return ""
    lines = ["\n\nWriting research sources:"]
    lines.extend(f"- {s['title']}: {s['url']}" for s in sources)
    return "\n".join(lines)
