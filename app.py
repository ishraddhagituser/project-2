import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import numpy as np
from datetime import datetime
import urllib.parse
import re

# ==========================================
# 1. PAGE SETUP & THEME
# ==========================================
st.set_page_config(page_title="AI Price Comparator", page_icon="🔍", layout="wide")

# Removed the hardcoded white background from .stMetric
st.markdown("""
    <style>
    /* Let Streamlit handle the background based on light/dark mode */
    .stMetric { padding: 10px; border-radius: 10px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); border: 1px solid rgba(255,255,255,0.1); }
    .buy-btn { text-align: center; }
    </style>
    """, unsafe_allow_html=True)


# ==========================================
# 2. ENHANCED STORE LINK LOGIC
# ==========================================
def get_store_link(platform_name, product_name):
    """Generates direct search links for specific Indian e-commerce platforms."""
    plat = str(platform_name).lower().strip()
    query = urllib.parse.quote_plus(str(product_name))

    if "amazon" in plat:
        return f"https://www.amazon.in/s?k={query}"
    elif "myntra" in plat:
        return f"https://www.myntra.com/{query}"
    elif "zepto" in plat:
        return f"https://www.zeptonow.com/search?q={query}"
    elif "flipkart" in plat:
        return f"https://www.flipkart.com/search?q={query}"
    elif "ajio" in plat:
        return f"https://www.ajio.com/search/?text={query}"
    else:
        return f"https://www.google.com/search?tbm=shop&q={query}"


def clean_price(price_val):
    if isinstance(price_val, str):
        # Removes ₹, commas, and extra spaces
        price_val = re.sub(r'[^\d.]', '', price_val)
    try:
        return float(price_val)
    except:
        return 0.0


# ==========================================
# 3. DATA LOADING (WITH AMAZON/MYNTRA/ZEPTO SUPPORT)
# ==========================================
@st.cache_data
def load_data():
    try:
        df = pd.read_csv("balanced_dataset.csv")
    except FileNotFoundError:
        # Generate Dummy Data including Amazon, Myntra, Zepto
        dates = pd.date_range(end=datetime.today(), periods=30)
        platforms = ['Amazon', 'Myntra', 'Zepto', 'Flipkart']
        data = []
        for p in ['iPhone 15', 'Levi s Jeans', 'Milk (1L)']:
            for plat in platforms:
                base_price = 70000 if 'iPhone' in p else (2000 if 'Levi' in p else 60)
                for d in dates:
                    data.append({
                        'Date': d,
                        'Product_Name': p,
                        'Platform': plat,
                        'Price': base_price + np.random.randint(-500, 500)
                    })
        df = pd.DataFrame(data)

    df.columns = [col.strip().title() for col in df.columns]

    # Dynamic Mapping
    cols = df.columns.tolist()
    mapping = {
        'product': next((c for c in cols if c in ['Product_Name', 'Product', 'Item']), cols[0]),
        'price': next((c for c in cols if c in ['Price', 'Cost', 'Sale_Price']), None),
        'platform': next((c for c in cols if c in ['Platform', 'Store', 'Website']), None),
        'date': next((c for c in cols if c in ['Date', 'Timestamp']), None)
    }

    if mapping['price']: df[mapping['price']] = df[mapping['price']].apply(clean_price)
    if mapping['date']: df[mapping['date']] = pd.to_datetime(df[mapping['date']], errors='coerce')

    return df.dropna(subset=[mapping['price']]), mapping


df, col_map = load_data()
P_COL, PR_COL, PL_COL, DT_COL = col_map['product'], col_map['price'], col_map['platform'], col_map['date']

# ==========================================
# 4. SIDEBAR FILTERS
# ==========================================
st.sidebar.header("🏬 Market Selection")
all_plats = df[PL_COL].unique()
selected_plats = st.sidebar.multiselect("Select Stores", all_plats, default=all_plats)

# Sidebar Quick Navigation
st.sidebar.markdown("---")
st.sidebar.info("This AI monitors Amazon, Myntra, and Zepto to find the best price trends.")

# ==========================================
# 5. MAIN INTERFACE
# ==========================================
st.title("🛍️ AI Price Comparator: India Edition")
st.markdown(f"**Currently Monitoring:** {', '.join(selected_plats)}")

product_list = df[P_COL].unique()
selected_product = st.selectbox("🔍 Search Product:", product_list)

# Filter Logic
filtered_df = df[(df[P_COL] == selected_product) & (df[PL_COL].isin(selected_plats))].sort_values(DT_COL)

if filtered_df.empty:
    st.error("No data available for the selected platform/product combination.")
    st.stop()

# Layout
col1, col2 = st.columns([2, 1])

with col1:
    st.subheader("📈 Historical Price Trend")
    fig = px.line(filtered_df, x=DT_COL, y=PR_COL, color=PL_COL,
                  markers=True, template="plotly_dark" if st.get_option("theme.base") == "dark" else "plotly_white",
                  color_discrete_map={"Amazon": "#FF9900", "Myntra": "#ff3f6c", "Zepto": "#512da8",
                                      "Flipkart": "#2874f0"})
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("📊 Live Comparison Table")
    latest_prices = filtered_df.groupby(PL_COL).tail(1).copy()
    latest_prices['Link'] = latest_prices[PL_COL].apply(lambda p: get_store_link(p, selected_product))

    st.dataframe(
        latest_prices[[PL_COL, PR_COL, 'Link']],
        column_config={
            PR_COL: st.column_config.NumberColumn("Latest Price", format="₹%.2f"),
            "Link": st.column_config.LinkColumn("Shop Link", display_text="Visit Store 🛒")
        },
        hide_index=True, use_container_width=True
    )

with col2:
    st.subheader("🤖 AI Smart Recommendation")

    best_row = latest_prices.loc[latest_prices[PR_COL].idxmin()]
    curr_p = best_row[PR_COL]
    best_p = best_row[PL_COL]

    # Visual Badge for Platform
    color_map = {"Amazon": "orange", "Myntra": "red", "Zepto": "purple", "Flipkart": "blue"}
    p_color = color_map.get(best_p, "green")

    st.markdown(f"### Best Match: :{p_color}[{best_p}]")
    st.metric("Lowest Found", f"₹{curr_p:,.2f}")

    # AI Trend Prediction (Mock Logic)
    avg_7d = filtered_df[PR_COL].tail(7).mean()
    diff = curr_p - avg_7d

    if diff < 0:
        st.success(f"🔥 **PRICE DROP DETECTED!** This is ₹{abs(diff):,.2f} lower than last week's average.")
        st.balloons()
    else:
        st.warning(f"⏳ **WAITING SUGGESTED:** Price is currently ₹{diff:,.2f} above recent lows.")

    st.link_button(f"Buy from {best_p} now", get_store_link(best_p, selected_product), type="primary")

# ==========================================
# 6. SIMULATOR
# ==========================================
st.markdown("---")
st.header("🎛️ Price Prediction Simulator")
sim_val = st.slider("Test AI Response (Simulate Price):",
                    min_value=int(curr_p * 0.7),
                    max_value=int(curr_p * 1.3),
                    value=int(curr_p))

if sim_val < avg_7d * 0.9:
    st.write("🤖 AI Analysis: **'STRONG BUY'** - This price is rare!")
elif sim_val > avg_7d * 1.1:
    st.write("🤖 AI Analysis: **'AVOID'** - Price is inflated compared to history.")
else:
    st.write("🤖 AI Analysis: **'STABLE'** - Standard market price.")
