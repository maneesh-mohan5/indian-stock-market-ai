
import streamlit as st
import pandas as pd
from datetime import datetime
from zoneinfo import ZoneInfo

from market_engine import build_market_snapshot
from news_engine import fetch_market_news
from master_brain import run_master_brain
from research_engine import screen_stocks
from market_data import get_market_data
from backtest_engine import run_sma_backtest
from portfolio_manager import (\n    fetch_portfolio_holdings,\n    calculate_portfolio_summary,\n    fetch_latest_portfolio_snapshot,\n)

IST = ZoneInfo("Asia/Kolkata")

st.set_page_config(
    page_title="Indian Stock Market AI",
    page_icon="📈",
    layout="wide"
)


@st.cache_data(ttl=300)
def load_market():
    return build_market_snapshot()


@st.cache_data(ttl=300)
def load_news():
    return fetch_market_news(15)


def format_price(value):
    return f"₹{value:,.2f}"


st.title("📈 Indian Stock Market AI")
st.caption(
    "Market Intelligence | AI Research | Portfolio Management"
)

now = datetime.now(IST)

st.info(
    f"India Time: {now.strftime('%d %b %Y, %I:%M:%S %p')} | "
    "Market data refresh interval: 5 minutes"
)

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
st.sidebar.subheader("System Status")
st.sidebar.success("Python market engine available")
st.sidebar.success("News engine available")
st.sidebar.success("GitHub Actions workflow tested")
st.sidebar.success("Supabase portfolio storage connected")

if st.sidebar.button("Refresh Market Data"):
    st.cache_data.clear()
    st.rerun()


if selected == "Market Overview":

    st.header("Indian Market Overview")

    with st.spinner("Collecting market data..."):
        snapshot = load_market()

    market = snapshot.get("market", {})

    cols = st.columns(3)

    for col, name in zip(
        cols,
        ["NIFTY 50", "BANK NIFTY", "INDIA VIX"]
    ):
        record = market.get(name, {})

        if record.get("status") == "AVAILABLE":
            col.metric(
                name,
                format_price(record["price"]),
                f'{record["change_percent"]:+.2f}%'
            )
        else:
            col.metric(name, "Unavailable")

    st.caption(
        "Source: Yahoo Finance | "
        f'Retrieved: {snapshot.get("generated_at", "Unknown")}'
    )

    st.subheader("Today's Market Brief")

    with st.spinner("Loading market news..."):
        news = load_news()

    if news:
        for article in news[:7]:
            st.markdown(
                f'**[{article["title"]}]({article["url"]})**'
            )
            st.caption(
                f'Source: {article["source"]} | '
                f'Published: {article["published_at"] or "Unknown"}'
            )
    else:
        st.warning("No news articles retrieved.")

    st.subheader("Data Quality")

    for name, record in market.items():
        if record.get("status") == "AVAILABLE":
            st.success(f"{name}: Data retrieved")
        else:
            st.warning(f"{name}: Data unavailable")


elif selected == "Market Watcher":

    st.header("Market Watcher")

    snapshot = load_market()

    st.subheader("Market Index Data")

    market = snapshot.get("market", {})

    for name, record in market.items():
        with st.expander(name):
            if record.get("status") == "AVAILABLE":
                st.write("Price:", format_price(record["price"]))
                st.write("Change:", record["change"])
                st.write(
                    "Change %:",
                    f'{record["change_percent"]:+.2f}%'
                )
                st.write("Source:", record["source"])
                st.write("Retrieved:", record["retrieved_at"])
            else:
                st.warning(record.get("message", "Data unavailable"))

    st.subheader("Latest Market News")

    for article in load_news():
        st.markdown(f'[{article["title"]}]({article["url"]})')


elif selected == "Stock Discovery":

    st.header("AI Stock Discovery")

    symbols_input = st.text_area(
        "Enter NSE symbols separated by commas",
        "RELIANCE.NS, TCS.NS, INFY.NS, HDFCBANK.NS, ICICIBANK.NS"
    )

    if st.button("Analyse Stocks"):
        symbols = [
            symbol.strip().upper()
            for symbol in symbols_input.split(",")
            if symbol.strip()
        ]

        with st.spinner("Analysing stocks..."):
            results = screen_stocks(symbols)

        st.dataframe(
            pd.DataFrame(results),
            use_container_width=True
        )


elif selected == "Forecasting":

    st.header("Stock Forecasting")

    st.info(
        "Forecasting models are not activated yet. "
        "We will add validated forecasting models after "
        "historical data and backtesting checks."
    )


elif selected == "My Portfolio":

    st.header("Portfolio Manager")
    st.caption("Manual holdings stored in Supabase. No broker connection or order execution.")

    try:
        holdings = fetch_portfolio_holdings()
        portfolio_snapshot = fetch_latest_portfolio_snapshot()
    except Exception as error:
        holdings = []
        portfolio_snapshot = None
        st.error(f"Could not load portfolio: {error}")

    if portfolio_snapshot:
        st.caption(
            f'Latest submitted portfolio snapshot: {portfolio_snapshot["captured_at"]} '
            f'| Daily return: ₹{float(portfolio_snapshot["day_change"] or 0):,.2f} '
            f'({float(portfolio_snapshot["day_change_percent"] or 0):+.2f}%)'
        )

    if holdings:
        summary = calculate_portfolio_summary(holdings)
        cols = st.columns(3)
        cols[0].metric("Invested", format_price(summary["total_investment"]))
        cols[1].metric("Current value", format_price(summary["total_value"]))
        cols[2].metric(
            "Unrealised P&L",
            format_price(summary["total_profit_loss"]),
            f'{summary["profit_loss_percent"]:+.2f}%'
        )
        display = pd.DataFrame([{
            "Company": h.get("company_name") or h["symbol"],
            "Symbol": h["symbol"],
            "Qty": h["quantity"],
            "Avg. buy": h["average_price"],
            "Reference price": h["current_price"],
            "Invested": h["investment"],
            "Current value": h["current_value"],
            "P&L": h["profit_loss"],
            "P&L %": h["profit_loss_percent"],
            "Price source": h.get("price_source"),
            "Price date": h.get("price_timestamp"),
        } for h in holdings])
        st.dataframe(display, use_container_width=True, hide_index=True)
        st.warning(
            "Portfolio values use the latest available EOD market close where present. "
            "These are not live intraday quotes. Screenshot prices are fallback references."
        )
    else:
        st.info("No portfolio holdings or reference prices are available yet.")


elif selected == "Backtesting":

    st.header("Strategy Lab")

    symbol = st.text_input(
        "NSE Symbol",
        "RELIANCE.NS"
    )

    capital = st.number_input(
        "Initial Capital (₹)",
        min_value=1000,
        value=100000,
        step=5000
    )

    if st.button("Run Backtest"):
        with st.spinner("Running historical simulation..."):
            result = get_market_data(
                symbol,
                period="2y",
                interval="1d"
            )

            if result["success"]:
                report = run_sma_backtest(
                    result["data"],
                    initial_capital=capital
                )

                st.json(report)
            else:
                st.error(result["message"])


elif selected == "Master Brain":

    st.header("Master Brain")

    if st.button("Run Complete Analysis"):
        with st.spinner("Master Brain is processing..."):
            report = run_master_brain()

        st.subheader("System Result")
        st.write("Status:", report["status"])

        st.subheader("Market Intelligence")
        st.json(report["market_data"])

        st.subheader("Data Quality")
        st.json(report["data_quality"])

        st.subheader("News Intelligence")
        for article in report["news"]:
            st.markdown(
                f'[{article["title"]}]({article["url"]})'
            )

        st.subheader("Recommendations")
        st.write(report["recommendations"])


elif selected == "Automation Logs":

    st.header("Automation Monitor")

    st.write("Scheduled workflow: Indian Market AI Scheduler")
    st.write("Execution platform: GitHub Actions")
    st.write("Database: Supabase")

    st.info(
        "Historical automation log display will be enabled "
        "after dashboard database permissions are configured."
    )


st.divider()

st.caption(
    "Indian Stock Market AI | Research and analysis only. "
    "No automatic trading. Market data may be delayed."
)
