# ============================================================
# WIPM V-8.6
# MULTI-SOURCE WEB SEARCH
# BeautifulSoup4 edition
# ============================================================

import re
from urllib.parse import (
    parse_qs,
    unquote,
    urlparse,
)

import requests
from bs4 import BeautifulSoup

# ============================================================
# CONFIGURATION
# ============================================================

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0 Safari/537.36"
)

SEARCH_URL = "https://html.duckduckgo.com/html/"

REQUEST_TIMEOUT = 12
MAX_RESULTS = 5
MAX_PAGE_CHARACTERS = 4500

WEB_SOURCES = {
    "python": [
        "docs.python.org",
        "realpython.com",
    ],

    "cpp": [
        "learncpp.com",
        "en.cppreference.com",
        "isocpp.org",
    ],

    "javascript": [
        "developer.mozilla.org",
        "javascript.info",
    ],

    "html": [
        "developer.mozilla.org",
        "w3schools.com",
    ],

    "science": [
        "science.nasa.gov",
        "nasa.gov",
        "britannica.com",
    ],

    "mathematics": [
        "mathworld.wolfram.com",
        "geogebra.org",
        "britannica.com",
    ],

    "computer_science": [
        "geeksforgeeks.org",
        "developer.mozilla.org",
    ],

    "history": [
        "britannica.com",
        "history.com",
    ],

    "geography": [
        "nationalgeographic.com",
        "britannica.com",
    ],

    "general": [
        "britannica.com",
        "wikipedia.org",
    ],
}


# ============================================================
# HTTP SESSION
# ============================================================

SESSION = requests.Session()

SESSION.headers.update({
    "User-Agent": USER_AGENT,
    "Accept": (
        "text/html,application/xhtml+xml,"
        "application/xml;q=0.9,*/*;q=0.8"
    ),
    "Accept-Language": "en-US,en;q=0.9",
})


# ============================================================
# TOPIC DETECTION
# ============================================================

def detect_topic(query):

    text = query.casefold()

    if any(word in text for word in (
        "python",
        "pip",
        "django",
        "pandas",
    )):
        return "python"

    if any(word in text for word in (
        "c++",
        "cpp",
        "stl",
        "vector",
        "pointer",
        "iostream",
        "namespace",
        "template",
    )):
        return "cpp"

    if any(word in text for word in (
        "javascript",
        "java script",
        "node.js",
    )):
        return "javascript"

    if any(word in text for word in (
        "html",
        "css",
        "website",
        "webpage",
    )):
        return "html"

    if any(word in text for word in (
        "science",
        "physics",
        "chemistry",
        "biology",
        "space",
        "planet",
        "nasa",
        "atom",
        "cell",
    )):
        return "science"

    if any(word in text for word in (
        "math",
        "mathematics",
        "algebra",
        "geometry",
        "calculus",
        "equation",
    )):
        return "mathematics"

    if any(word in text for word in (
        "algorithm",
        "computer science",
        "programming",
        "data structure",
    )):
        return "computer_science"

    if any(word in text for word in (
        "history",
        "historical",
        "civilization",
        "revolution",
    )):
        return "history"

    if any(word in text for word in (
        "geography",
        "continent",
        "country",
        "ocean",
        "mountain",
        "climate",
    )):
        return "geography"

    return "general"


# ============================================================
# URL CLEANING
# ============================================================

def clean_result_url(raw_url):

    if not raw_url:
        return ""

    raw_url = unquote(raw_url.strip())

    parsed = urlparse(raw_url)

    # DuckDuckGo sometimes wraps destination links.
    if "duckduckgo.com" in parsed.netloc.lower():

        redirected = parse_qs(
            parsed.query
        ).get("uddg", [])

        if redirected:
            raw_url = unquote(redirected[0])
            parsed = urlparse(raw_url)

    if parsed.scheme not in ("http", "https"):
        return ""

    if not parsed.netloc:
        return ""

    if "duckduckgo.com" in parsed.netloc.lower():
        return ""

    return raw_url


# ============================================================
# DUCKDUCKGO SEARCH
# ============================================================

def search_engine(query):

    response = SESSION.get(
        SEARCH_URL,
        params={"q": query},
        timeout=REQUEST_TIMEOUT,
    )

    response.raise_for_status()

    soup = BeautifulSoup(
        response.text,
        "html.parser",
    )

    results = []
    used_urls = set()

    result_blocks = soup.select(
        ".result"
    )

    # Some DuckDuckGo layouts may not contain
    # the normal result wrapper.
    if not result_blocks:
        result_blocks = soup.select(
            ".web-result"
        )

    for block in result_blocks:

        title_element = block.select_one(
            "a.result__a"
        )

        if title_element is None:
            continue

        title = title_element.get_text(
            " ",
            strip=True,
        )

        url = clean_result_url(
            title_element.get("href", "")
        )

        if not title or not url:
            continue

        if url in used_urls:
            continue

        snippet_element = block.select_one(
            ".result__snippet"
        )

        snippet = ""

        if snippet_element:
            snippet = snippet_element.get_text(
                " ",
                strip=True,
            )

        used_urls.add(url)

        results.append({
            "title": title,
            "url": url,
            "snippet": snippet,
        })

    return results


# ============================================================
# WEBPAGE CLEANING
# ============================================================

def remove_unwanted_elements(soup):

    unwanted_tags = [
        "script",
        "style",
        "nav",
        "footer",
        "header",
        "form",
        "noscript",
        "svg",
        "iframe",
        "button",
        "input",
        "aside",
    ]

    for tag in unwanted_tags:

        for element in soup.find_all(tag):
            element.decompose()

    unwanted_selectors = [
        ".mw-navigation",
        ".mw-footer",
        ".mw-editsection",
        ".catlinks",
        ".navbox",
        ".toc",
        ".references",
        ".reflist",
        ".sidebar",
        ".metadata",
        ".advertisement",
        ".ads",
        ".cookie-banner",
        ".social-share",
        ".comments",
        ".related-articles",
        ".breadcrumb",
        ".pagination",
    ]

    for selector in unwanted_selectors:

        for element in soup.select(selector):
            element.decompose()

    return soup


# ============================================================
# EXTRACT MAIN ARTICLE TEXT
# ============================================================

def extract_page_text(html):

    soup = BeautifulSoup(
        html,
        "html.parser",
    )

    soup = remove_unwanted_elements(soup)

    # Prefer the main article area instead of
    # extracting the entire webpage.
    main = (
        soup.select_one("#mw-content-text")
        or soup.select_one("article")
        or soup.select_one("main")
        or soup.select_one("[role='main']")
        or soup.body
        or soup
    )

    # Remove repeated navigation and metadata
    # that may exist inside the article container.
    for element in main.select(
        "nav, footer, header, aside, form"
    ):
        element.decompose()

    text = main.get_text(
        separator=" ",
        strip=True,
    )

    text = re.sub(
        r"\s+",
        " ",
        text,
    ).strip()

    return text


# ============================================================
# READ A WEBPAGE
# ============================================================

def read_page(url):

    url = clean_result_url(url)

    if not url:
        return ""

    response = SESSION.get(
        url,
        timeout=REQUEST_TIMEOUT,
        allow_redirects=True,
    )

    response.raise_for_status()

    content_type = response.headers.get(
        "Content-Type",
        "",
    ).lower()

    if "html" not in content_type:
        return ""

    # Avoid attempting to parse an unusually
    # large page into memory.
    if len(response.content) > 5_000_000:
        return ""

    text = extract_page_text(
        response.text
    )

    return text[:MAX_PAGE_CHARACTERS]


# ============================================================
# BUILD PREFERRED-SITE SEARCH QUERY
# ============================================================

def build_search_query(query, topic):

    domains = WEB_SOURCES.get(
        topic,
        WEB_SOURCES["general"],
    )

    site_query = " OR ".join(
        f"site:{domain}"
        for domain in domains
    )

    return f"{query} ({site_query})"


# ============================================================
# MAIN WEB RESEARCH FUNCTION
# ============================================================

def search_web(query):

    query = query.strip()

    if not query:
        return "Please enter a search question."

    topic = detect_topic(query)

    domains = WEB_SOURCES.get(
        topic,
        WEB_SOURCES["general"],
    )

    # Search preferred educational/scientific
    # websites first.
    try:

        preferred_query = build_search_query(
            query,
            topic,
        )

        results = search_engine(
            preferred_query
        )

    except requests.RequestException:
        results = []

    # If preferred-site search returns nothing,
    # try a normal search.
    if not results:

        try:
            results = search_engine(query)

        except requests.RequestException:

            return (
                "I couldn't connect to the search engine.\n\n"
                "Please check your internet connection "
                "and try again."
            )

    if not results:

        return (
            "I couldn't find matching web results.\n\n"
            "Try using different keywords."
        )

    output = []

    output.append("WIPM WEB RESEARCH")

    output.append(
        f"Topic: {topic.replace('_', ' ').title()}"
    )

    output.append(
        f"Search query: {query}"
    )

    output.append(
        "Preferred websites: "
        + ", ".join(domains)
    )

    output.append("=" * 60)

    successful_sources = 0

    for result in results[:MAX_RESULTS]:

        title = result["title"]
        url = result["url"]
        snippet = result["snippet"]

        page_text = ""
        page_error = False

        try:

            page_text = read_page(url)

        except requests.RequestException:

            page_error = True

        except Exception:

            page_error = True

        # Don't save a result that contains
        # neither readable page text nor a snippet.
        if not page_text and not snippet:
            continue

        successful_sources += 1

        output.append(
            f"\nSOURCE {successful_sources}: {title}"
        )

        output.append(
            f"LINK: {url}"
        )

        if page_text:

            output.append(
                "\nPAGE CONTENT:\n"
                + page_text[:3500]
            )

        else:

            output.append(
                "\nSEARCH RESULT SUMMARY:\n"
                + snippet
            )

            if page_error:

                output.append(
                    "\nNote: The full webpage "
                    "could not be retrieved."
                )

        output.append(
            "\n" + "-" * 60
        )

    if successful_sources == 0:

        return (
            "Search results were found, but I couldn't "
            "retrieve useful page content or summaries.\n\n"
            "Try a different search query."
        )

    output.append(
        "\nEnd of web research."
    )

    return "\n".join(output)


# ============================================================
# INTERNET CONNECTION CHECK
# ============================================================

def is_online():

    try:

        response = SESSION.get(
            "https://www.google.com/generate_204",
            timeout=4,
        )

        return response.status_code in (
            200,
            204,
        )

    except requests.RequestException:

        return False


# ============================================================
# QUICK TEST
# ============================================================

if __name__ == "__main__":

    print("WIPM Web Search Test")
    print("-" * 40)

    question = input(
        "Enter a research question: "
    ).strip()

    if question:

        print("\nSearching...\n")

        try:

            result = search_web(question)
            print(result)

        except Exception as error:

            print(
                "Search failed:",
                error,
            )

    else:

        print("No question entered.")