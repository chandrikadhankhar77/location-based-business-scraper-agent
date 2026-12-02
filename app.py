import io
import json
import pandas as pd
import streamlit as st
from agent import build_scraper_agent, detect_live_location

st.set_page_config(page_title="Location-Based Business Scraper Agent", layout="wide")
st.title("📍 Location-Based Business Data Scraper Agent")
st.caption("Powered by Python, LangGraph & Playwright")

with st.sidebar:
    st.header("Search Settings")
    loc_mode = st.radio("Location Input Mode", ["Auto-Detect Live Location", "Enter City / Coordinates"])
    if loc_mode == "Auto-Detect Live Location":
        location = detect_live_location()
        st.success(f"Detected Location: {location}")
    else:
        location = st.text_input("City, Area, or Coordinates (lat, lng)", value="Pratap Nagar, Jaipur")

    categories_input = st.text_input(
        "Categories (comma-separated)",
        value="Gyms, Jewellery Shops, Restaurants"
    )
    max_results = st.slider("Results per Category", min_value=2, max_value=15, value=5)
    run_btn = st.button("🚀 Run Scraper Agent", type="primary")

if run_btn:
    categories = [c.strip() for c in categories_input.split(",") if c.strip()]
    if not location or not categories:
        st.error("Please provide both a location and at least one category.")
    else:
        with st.spinner(f"AI Agent is scraping {', '.join(categories)} near {location}..."):
            agent = build_scraper_agent()
            final_state = agent.invoke({
                "location": location,
                "categories": categories,
                "max_results": max_results,
                "raw_data": [],
                "cleaned_data": []
            })
            data = final_state["cleaned_data"]

        if data:
            df = pd.DataFrame(data)
            st.success(f"Found {len(df)} businesses!")
            st.dataframe(df, use_container_width=True)

            col1, col2, col3 = st.columns(3)

            # 1. JSON Download
            json_str = json.dumps(data, indent=2, ensure_ascii=False)
            col1.download_button(
                label="⬇️ Download JSON",
                data=json_str,
                file_name="business_data.json",
                mime="application/json"
            )

            # 2. CSV Download
            csv_data = df.to_csv(index=False).encode("utf-8")
            col2.download_button(
                label="⬇️ Download CSV",
                data=csv_data,
                file_name="business_data.csv",
                mime="text/csv"
            )

            # 3. Excel (.xlsx) Download
            excel_buffer = io.BytesIO()
            with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
                df.to_excel(writer, index=False, sheet_name="Businesses")
            col3.download_button(
                label="⬇️ Download Excel (.xlsx)",
                data=excel_buffer.getvalue(),
                file_name="business_data.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
        else:
            st.warning("No businesses found. Try a broader city name or check your internet connection.")
