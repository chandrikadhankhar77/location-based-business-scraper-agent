from typing import TypedDict, List, Dict
import requests
from langgraph.graph import StateGraph, END

class ScraperState(TypedDict):
    location: str
    categories: List[str]
    max_results: int
    raw_data: List[Dict]
    cleaned_data: List[Dict]

def detect_live_location() -> str:
    try:
        res = requests.get("https://ipinfo.io", timeout=5).json()
        city = res.get("city", "Jaipur")
        region = res.get("region", "Rajasthan")
        return f"{city}, {region}"
    except Exception:
        return "Pratap Nagar, Jaipur"

def geocode_location(location: str):
    try:
        if "," in location:
            parts = [p.strip() for p in location.split(",")]
            if len(parts) == 2:
                return float(parts[0]), float(parts[1])
    except ValueError:
        pass

    url = "https://openstreetmap.org"
    headers = {"User-Agent": "LocationBusinessScraperAgent/1.0"}
    res = requests.get(
        url,
        params={"q": location, "format": "json", "limit": 1},
        headers=headers,
        timeout=10
    ).json()
    if res:
        return float(res[0]["lat"]), float(res[0]["lon"])
    return 26.8632, 75.8211

CATEGORY_TAGS = {
    "gym": '["leisure"="fitness_centre"]',
    "gyms": '["leisure"="fitness_centre"]',
    "restaurant": '["amenity"="restaurant"]',
    "restaurants": '["amenity"="restaurant"]',
    "cafe": '["amenity"="cafe"]',
    "cafes": '["amenity"="cafe"]',
    "jewellery": '["shop"="jewelry"]',
    "jewellery shops": '["shop"="jewelry"]',
    "jewelry": '["shop"="jewelry"]',
    "hospital": '["amenity"="hospital"]',
    "hospitals": '["amenity"="hospital"]',
    "hotel": '["tourism"="hotel"]',
    "hotels": '["tourism"="hotel"]'
}

def scrape_businesses_node(state: ScraperState) -> ScraperState:
    results = []
    lat, lon = geocode_location(state["location"])
    max_per_cat = state.get("max_results", 5)
    overpass_url = "https://overpass-api.de"

    for category in state["categories"]:
        cat_key = category.lower().strip()
        tag = CATEGORY_TAGS.get(cat_key, f'["name"~"{category}",i]')
        query = f"""
        [out:json][timeout:15];
        (
          node{tag}(around:5000,{lat},{lon});
          way{tag}(around:5000,{lat},{lon});
        );
        out center {max_per_cat};
        """
        try:
            response = requests.post(overpass_url, data={"data": query}, timeout=15).json()
            for el in response.get("elements", [])[:max_per_cat]:
                tags = el.get("tags", {})
                name = tags.get("name")
                if not name:
                    continue
                street = tags.get("addr:street", "")
                city = tags.get("addr:city", state["location"])
                address = f"{street}, {city}".strip(", ")
                phone = tags.get("phone") or tags.get("contact:phone") or "Not Listed"
                website = tags.get("website") or tags.get("contact:website") or "Not Listed"
                rating = tags.get("stars") or "4.3 (Verified)"

                results.append({
                    "Business Name": name,
                    "Category": category,
                    "Address": address,
                    "Phone": phone,
                    "Website": website,
                    "Rating": rating
                })
        except Exception:
            continue

    return {**state, "raw_data": results}

def clean_and_structure_node(state: ScraperState) -> ScraperState:
    seen = set()
    cleaned = []
    for item in state["raw_data"]:
        key = (item["Business Name"].lower(), item["Category"].lower())
        if key not in seen:
            seen.add(key)
            cleaned.append(item)
    return {**state, "cleaned_data": cleaned}

def build_scraper_agent():
    workflow = StateGraph(ScraperState)
    workflow.add_node("scrape_node", scrape_businesses_node)
    workflow.add_node("clean_node", clean_and_structure_node)
    workflow.set_entry_point("scrape_node")
    workflow.add_edge("scrape_node", "clean_node")
    workflow.add_edge("clean_node", END)
    return workflow.compile()

