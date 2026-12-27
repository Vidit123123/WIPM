
from urllib.parse import quote

import requests
from bs4 import BeautifulSoup

API = "https://en.wikipedia.org/w/rest.php/v1"

HEADERS = {
    "User-Agent": "WIPM/8.7 (educational desktop project)"
}


def search_wikipedia(query, limit=5):
    response = requests.get(
        f"{API}/search/page",
        params={
            "q": query,
            "limit": limit
        },
        headers=HEADERS,
        timeout=15
    )

    response.raise_for_status()
    data = response.json()

    return data.get("pages", [])


def get_article(page_key):
    encoded_key = quote(page_key, safe="")

    response = requests.get(
        f"{API}/page/{encoded_key}/with_html",
        headers=HEADERS,
        timeout=20
    )

    response.raise_for_status()
    data = response.json()

    soup = BeautifulSoup(
        data.get("html", ""),
        "html.parser"
    )

    for tag in soup([
        "script", "style", "sup", "table"
    ]):
        tag.decompose()

    content = soup.get_text(" ", strip=True)

    return {
        "title": data.get("title", page_key),
        "content": content[:6000],
        "url": f"https://en.wikipedia.org/wiki/{encoded_key}"
    }


def research(query):
    pages = search_wikipedia(query)

    if not pages:
        return "No matching Wikipedia articles found."

    results = []

    for page in pages[:3]:
        try:
            article = get_article(page["key"])

            results.append(
                f"TITLE: {article['title']}\n"
                f"SOURCE: {article['url']}\n\n"
                f"{article['content']}"
            )

        except requests.RequestException as error:
            print("Article retrieval failed:", error)

    if not results:
        return "Could not retrieve article content."

    return "\n\n" + ("\n" + "=" * 60 + "\n").join(results)


if __name__ == "__main__":
    question = input("Ask WIPM: ")

    try:
        print(research(question))

    except requests.RequestException as error:
        print("API connection error:", error)
