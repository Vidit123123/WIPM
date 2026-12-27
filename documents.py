"""Learn from your own text files and answer from them (uses knowledge_base.py)."""

import os
import re

from brain import understand_input
from knowledge_base import KnowledgeBase

SOURCE = "Your documents"
MAX_FILE_BYTES = 2_000_000
CHUNK_CHARS = 1500
MATCH_THRESHOLD = 0.75  # share of the question's key words that must appear

_FILLER = {"explain", "describe", "define", "tell", "about", "am", "did", "it", "s"}

_base = None


def _knowledge():
    global _base
    if _base is None:
        _base = KnowledgeBase()
    return _base


def _chunks(text):
    """Group paragraphs into pieces small enough to show as one answer."""
    pieces, current = [], ""
    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = paragraph.strip()
        while paragraph:
            part, paragraph = paragraph[:CHUNK_CHARS], paragraph[CHUNK_CHARS:]
            if current and len(current) + len(part) + 2 > CHUNK_CHARS:
                pieces.append(current)
                current = ""
            current = f"{current}\n\n{part}".strip()
    if current:
        pieces.append(current)
    return pieces


def learn(path):
    """Add a .txt or .md file. Learning it again replaces the old copy."""
    path = os.path.abspath(os.path.expanduser(path.strip().strip("\"'")))
    if not path.lower().endswith((".txt", ".md")):
        return "I can only learn .txt and .md files."
    try:
        if os.path.getsize(path) > MAX_FILE_BYTES:
            return "That file is larger than 2 MB."
        with open(path, encoding="utf-8-sig") as handle:
            text = handle.read()
    except (OSError, UnicodeDecodeError) as error:
        return f"Could not read the file: {error}"

    pieces = [p for p in _chunks(text) if len(p.strip()) >= 30]
    if not pieces:
        return "That file has too little text to learn."

    forget(os.path.basename(path), path)
    name = os.path.basename(path)
    for number, piece in enumerate(pieces, start=1):
        _knowledge().add_document(f"{name} (part {number})", piece, source=path, url=path)
    return f"Learned {name} ({len(pieces)} part(s))."


def forget(name, path=None):
    """Remove every part of a learned file, by file name or full path."""
    removed = 0
    for doc_id, _title, source in _knowledge().list_documents():
        if source and (source == path if path else os.path.basename(source) == name):
            _knowledge().delete_document(doc_id)
            removed += 1
    return f"Removed {name}." if removed else f"I have no document called {name}."


def listing():
    """Describe what has been learned."""
    names = sorted({os.path.basename(source) if source else title
                    for _id, title, source in _knowledge().list_documents()})
    if not names:
        return "No documents yet. Use /learn path/to/file.txt"
    return "Documents I can answer from:\n" + "\n".join(f"- {n}" for n in names)


def search(question):
    """Return a formatted answer from your documents, or None."""
    words = [w for w in understand_input(question[:10_000]).keywords if w not in _FILLER]
    if not words:
        return None
    result = _knowledge().search(" ".join(words), threshold=MATCH_THRESHOLD)
    if not result:
        return None
    body = _knowledge().answer(question, result)
    return f"ARTICLE: {result['title']}\nSOURCE: {SOURCE}\n{body}"
