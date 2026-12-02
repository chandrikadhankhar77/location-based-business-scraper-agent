import re
from typing import TypedDict, List, Dict
import requests
from langgraph.graph import StateGraph, END
from playwright.sync_api import sync_playwright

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

def scrape_businesses_node(state: ScraperState) -> ScraperState:
    results = []
    location = state["location"]
    max_per_cat = state.get("max_results", 5)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        for category in state["categories"]:
            query = f"{category} in {location}".replace(" ", "+")
            url = f"https://google.com{query}"
            page.goto(url, timeout=60000)
            page.wait_for_timeout(3500)

            cards = page.locator("div.Nv2PK").all()[:max_per_cat]
            for card in cards:
                try:
                    text = card.inner_text()
                    lines = [line.strip() for line in text.split("\n") if line.strip()]
                    name = lines[0] if lines else "N/A"

                    rating_match = re.search(r"(\d\.\d)\s*\(", text)
                    rating = rating_match.group(1) if rating_match else "N/A"

                    phone_match = re.search(r"(\+91[\s-]?\d{5}[\s-]?\d{5}|0\d{2,4}[\s-]?\d{6,8}|\d{10})", text)
                    phone = phone_match.group(0) if phone_match else "Not Available"

                    website = "Not Available"
                    link_loc = card.locator("a[data-value='Website']")
                    if link_loc.count() > 0:
                        website = link_loc.first.get_attribute("href") or "Not Available"

                    address = lines[2] if len(lines) > 2 else location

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

        browser.close()

    return {**state, "raw_data": results}

def clean_and_structure_node(state: ScraperState) -> ScraperState:
    seen = set()
    cleaned = []
    for item in state["raw_data"]:
        key = (item["Business Name"].lower(), item["Category"].lower())
        if key not in seen and item["Business Name"] != "N/A":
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
