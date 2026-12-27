import requests

API = "https://www.wikidata.org/w/api.php"

def search_wikidata(query):
    response = requests.get(
        API,
        params={
            "action": "wbsearchentities",
            "search": query,
            "language": "en",
            "limit": 5,
            "format": "json"
        },
        headers={
            "User-Agent": "WIPM/9.2 educational project"
        },
        timeout=15
    )

    response.raise_for_status()

    results = response.json().get("search", [])

    for item in results:
        print("ID:", item.get("id"))
        print("Name:", item.get("label"))
        print("Description:", item.get("description"))
        print("-" * 40)


search_wikidata("Python")
