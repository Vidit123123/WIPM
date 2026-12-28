"""Free web search (no API keys): several sources at once, with links."""
import html
import ipaddress
import re
import socket
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs, urlparse

import requests
from bs4 import BeautifulSoup

AGENT = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) WIPM/9.3"}
STOP = set("a an the is are was of in on to for and or what who how why when "
           "where does do did can i me my it about tell latest".split())


def _get(url, **params):
    reply = requests.get(url, params=params, headers=AGENT, timeout=7)
    reply.raise_for_status()
    return reply


def _item(title, url, text=""):
    clean = BeautifulSoup(html.unescape(text or ""), "html.parser").get_text(" ")
    return {"title": html.unescape(title), "url": url, "text": " ".join(clean.split())}


def duckduckgo(q):
    page = BeautifulSoup(_get("https://html.duckduckgo.com/html/", q=q).text, "html.parser")
    found = []
    for block in page.select(".result:not(.result--ad)")[:6]:
        link, snippet = block.select_one("a.result__a"), block.select_one(".result__snippet")
        if link:
            url = link.get("href", "")
            url = parse_qs(urlparse(url).query).get("uddg", [url])[0]
            found.append(_item(link.get_text(), url, snippet.get_text() if snippet else ""))
    return found


def wikipedia(q):
    data = _get("https://en.wikipedia.org/w/api.php", action="query", list="search",
                srsearch=q, srlimit=3, format="json").json()
    return [_item(h["title"], "https://en.wikipedia.org/wiki/" + h["title"].replace(" ", "_"),
                  h["snippet"]) for h in data["query"]["search"]]


def stackoverflow(q):
    data = _get("https://api.stackexchange.com/2.3/search/advanced", q=q,
                site="stackoverflow", order="desc", sort="relevance", pagesize=3).json()
    return [_item(i["title"], i["link"]) for i in data["items"]]


def news(q):
    feed = ET.fromstring(_get("https://news.google.com/rss/search", q=q,
                              hl="en-IN", gl="IN", ceid="IN:en").content)
    return [_item(i.findtext("title", ""), i.findtext("link", ""), i.findtext("title", ""))
            for i in feed.findall(".//item")[:5]]


# Add your own sources here: each takes a query and returns _item(...) results.
def sources_for(q):
    chosen = [duckduckgo, wikipedia]
    if re.search(r"\b(?:news|latest|today|yesterday|this week)\b", q, re.I):
        chosen.insert(0, news)
    if re.search(
        r"\b(?:python|code|coding|programming|javascript|typescript|java|c\+\+|"
        r"rust|sql|html|css|bash|linux|traceback|exception|syntax|pip|npm|git|"
        r"algorithm|function)\b",
        q, re.I,
    ):
        chosen.append(stackoverflow)
    return chosen


def safe(url):
    """Only public web addresses, never this computer or the local network."""
    parts = urlparse(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return False
    try:
        return all(ipaddress.ip_address(a[4][0]).is_global
                   for a in socket.getaddrinfo(parts.hostname, None))
    except (OSError, ValueError):
        return False


def page_text(url):
    try:
        if not safe(url):
            return ""
        with requests.get(url, headers=AGENT, timeout=6, stream=True,
                          allow_redirects=False) as reply:
            if reply.status_code != 200 or "html" not in reply.headers.get("content-type", ""):
                return ""
            raw = reply.raw.read(600_000, decode_content=True)
        page = BeautifulSoup(raw, "html.parser")
        return " ".join(p.get_text(" ", strip=True) for p in page.find_all("p"))[:20000]
    except (requests.RequestException, OSError, ValueError):
        return ""


def words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower())) - STOP


def best_sentences(query, text, count=4):
    wanted = words(query)
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text) if 40 <= len(s) <= 400]
    need = min(2, len(wanted))
    ranked = sorted((s for s in set(sentences) if len(wanted & words(s)) >= need),
                    key=lambda s: (-len(wanted & words(s)), sentences.index(s)))
    return ranked[:count]


def search(query):
    def run(source):
        try:
            return source(query)
        except Exception as error:  # one broken site must not stop the rest
            print(f"[WIPM] {source.__name__} failed: {error}")
            return []
    with ThreadPoolExecutor(4) as pool:
        groups = list(pool.map(run, sources_for(query)))
    merged = {}
    for rank in range(6):  # take turns, so every source is represented
        for group in groups:
            if rank < len(group) and group[rank]["url"].startswith("http"):
                merged.setdefault(group[rank]["url"], group[rank])
    wanted = words(query)

    def relevance(item):
        title_w = words(item["title"])
        text_w = words(item["text"])
        return 3 * len(wanted & title_w) + len(wanted & text_w)

    filtered = [r for r in merged.values() if relevance(r) > 0]
    filtered.sort(key=relevance, reverse=True)
    return filtered[:6]


def answer(query, summarise=None):
    """An answer with numbered source links, or None."""
    results = search(query)
    if not results:
        return None
    with ThreadPoolExecutor(3) as pool:
        pages = list(pool.map(page_text, [r["url"] for r in results[:3]]))
    notes = [r["text"] for r in results if r["text"]]
    text = " ".join(best_sentences(query, " ".join(pages)) or notes[:3])
    if not text:
        text = "I found these pages but could not read a clear answer from them."
    source = " ".join(notes[:3])[:800] + " " + text
    reply = summarise(source) if summarise else None
    links = "\n".join(f"{n}. {r['title']}\n{r['url']}" for n, r in enumerate(results[:3], 1))
    lead = reply or "Here's what I found: " + text
    return f"{lead}\n\nSources:\n{links}"
