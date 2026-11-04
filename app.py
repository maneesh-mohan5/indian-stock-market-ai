
import streamlit as st
from datetime import datetime
from zoneinfo import ZoneInfo

st.set_page_config(
    page_title="Indian Stock Market AI",
    page_icon="📈",
    layout="wide"
)

st.title("📈 Indian Stock Market AI")
st.caption("Market Intelligence • Stock Research • Portfolio Management")

now = datetime.now(ZoneInfo("Asia/Kolkata"))

st.info(
    f"Dashboard initialized | "
    f"India time: {now.strftime('%d %b %Y, %I:%M %p')}"
)

# Main navigation
pages = [
    "Market Overview",
    "Market Watcher",
    "Stock Discovery",
    "Forecasting",
    "My Portfolio",
    "Backtesting",
    "Master Brain",
    "Automation Logs"
]

selected = st.sidebar.radio("Navigation", pages)

st.sidebar.divider()
st.sidebar.caption("System status")
st.sidebar.write("🟡 Database connection: Pending")
st.sidebar.write("🟡 Automations: Not activated")

if selected == "Market Overview":
    st.header("Market Overview")
    col1, col2, col3 = st.columns(3)
    col1.metric("NIFTY 50", "Awaiting data")
    col2.metric("BANK NIFTY", "Awaiting data")
    col3.metric("INDIA VIX", "Awaiting data")

    st.subheader("Today's Market Brief")
    st.write("Market intelligence will appear here.")

elif selected == "Market Watcher":
    st.header("Market Watcher")
    st.write("Pre-market, hourly updates and closing reports.")

elif selected == "Stock Discovery":
    st.header("AI Stock Discovery")
    st.write("Fundamental and technical stock screening.")

elif selected == "Forecasting":
    st.header("Stock Forecasting")
    st.write("Forecast scenarios and risk assessments.")

elif selected == "My Portfolio":
    st.header("Portfolio Manager")
    st.write("Your holdings, allocation, P&L and investment decisions.")

elif selected == "Backtesting":
    st.header("Strategy Lab")
    st.write("Historical strategy testing and performance.")

elif selected == "Master Brain":
    st.header("Master Brain")
    st.write("Consolidated research and investment recommendations.")

elif selected == "Automation Logs":
    st.header("Automation Monitor")
    st.write("Scheduled job execution and system health.")

st.divider()
st.caption(
    "Development version — no live market data or trading functionality yet."
)
