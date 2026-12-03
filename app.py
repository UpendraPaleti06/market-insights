"""app.py - Market Insights: a free public website about companies, prices and currencies.
Run on my Mac with:  .venv/bin/streamlit run app.py
"""
import altair as alt
import streamlit as st

import ai
import data

st.set_page_config(page_title="Market Insights", page_icon="📈", layout="wide")
MAX_QUESTIONS = 20   # per visitor, to keep the free AI limit fair for everyone


# Cache results so repeat visitors don't fetch the same data again (15 minutes for prices)
@st.cache_data(ttl=900, show_spinner=False)
def get_report(symbol):
    return data.company_report(symbol)


@st.cache_data(ttl=3600, show_spinner=False)
def get_matches(query):
    return data.search_companies(query)


@st.cache_data(ttl=3600, show_spinner=False)
def get_outlook(symbol, facts):
    return ai.outlook(facts)


def money(value, currency):
    return f"{value:,.2f} {currency}" if value is not None else "not available"


def pct(value):
    return f"{value:+.1f}%" if value is not None else "not available"


# ---------- Top of the page ----------
st.title("Market Insights")
st.write("Search any company in the world. See its price in its own currency and in US dollars, "
         "10 years of history, the latest news, and an AI assistant that explains the risks and positive signs.")
st.caption("For learning only, not financial advice. Prices may be delayed. Data from Yahoo Finance.")

query = st.text_input("Company name or stock symbol", placeholder="For example: Nvidia, TSMC, Toyota, AAPL")
if not query:
    st.stop()

matches = get_matches(query)
if not matches:
    st.warning("No companies found. Try another name, or the stock symbol.")
    st.stop()
label = st.selectbox("Choose the company", [m[0] for m in matches])
symbol = dict(matches)[label]

with st.spinner("Getting the latest data..."):
    report = get_report(symbol)
if not report:
    st.error("Sorry, there is no price data for this company.")
    st.stop()

# ---------- The US dollar against this company's currency ----------
st.subheader("US dollar check")
st.info(data.dollar_trend_sentence(report))

left, right = st.columns([3, 2], gap="large")

# ---------- Left: company facts ----------
with left:
    st.header(report["name"])
    st.write(f"{report['country']}  ·  {report['sector']}  ·  Symbol {report['symbol']}")

    c1, c2, c3 = st.columns(3)
    c1.metric(f"Price in {report['currency']}", money(report["price"], report["currency"]))
    if report["currency"] != "USD":
        c2.metric("Price in US dollars", money(report["price_usd"], "USD"))
    elif report["fx_currency"] != "USD":
        c2.metric(f"Price in {report['fx_currency']} (home currency)", money(report["price_home"], report["fx_currency"]))
    c3.metric("Change in 1 year", pct(report["insights"].get("change_1y_pct")))

    i = report["insights"]
    st.subheader(f"The last {i.get('years_of_data', '?')} years")
    # Build the summary only from the facts we actually have
    parts = []
    if i.get("years_of_data", 0) < 5:
        parts.append(f"Price history on this stock exchange only goes back {i.get('years_of_data', '?')} years.")
    for label, key in (("1 year", "change_1y_pct"), ("5 years", "change_5y_pct"), ("10 years", "change_10y_pct")):
        if i.get(key) is not None:
            parts.append(f"Over {label} the price changed {pct(i[key])}.")
    if i.get("yearly_growth_pct") is not None:
        parts.append(f"That is about {pct(i['yearly_growth_pct'])} a year on average.")
    if i.get("best_year"):
        parts.append(f"Best year: {i['best_year'][0]} ({pct(i['best_year'][1])}). "
                     f"Worst year: {i['worst_year'][0]} ({pct(i['worst_year'][1])}).")
    if i.get("biggest_drop_pct") is not None:
        parts.append(f"Its biggest fall from a high point was {pct(i['biggest_drop_pct'])}.")
    st.write(" ".join(parts))

    # Chart that fits the real prices (doesn't start at zero or stretch into the future)
    chart_data = report["history"].rename("Price").reset_index()
    chart_data.columns = ["Date", "Price"]
    st.altair_chart(
        alt.Chart(chart_data).mark_line().encode(
            x=alt.X("Date:T", title=None),
            y=alt.Y("Price:Q", title=f"Price ({report['currency']})", scale=alt.Scale(zero=False)),
            tooltip=[alt.Tooltip("Date:T", format="%B %Y"), alt.Tooltip("Price:Q", format=",.2f")],
        ),
        width="stretch",
    )
    with st.expander("Year by year table"):
        st.dataframe(data.history_table(report), hide_index=True, width="stretch")

    v = report["valuation"]
    st.subheader("Health check")
    st.write(
        f"Revenue growth: {pct(v['revenue_growth_pct'])}. Profit margin: {pct(v['profit_margin_pct'])}. "
        f"Price to earnings: {v['price_to_earnings']:.1f}. " if v["price_to_earnings"] else
        f"Revenue growth: {pct(v['revenue_growth_pct'])}. Profit margin: {pct(v['profit_margin_pct'])}. "
    )
    if v["debt_to_equity"] is not None:
        st.write(f"Debt compared with the owners' money (debt to equity): {v['debt_to_equity']:.0f}%.")

    st.subheader("Latest news")
    if not report["news"]:
        st.write("No recent news found.")
    for n in report["news"]:
        st.markdown(f"- [{n['title']}]({n['link']}) — {n['source']}, {n['date']}")

# ---------- Right: the AI assistant ----------
with right:
    st.header("AI assistant")
    facts = data.facts_for_ai(report)
    with st.spinner("The assistant is reading the history and the news..."):
        try:
            st.markdown(get_outlook(symbol, facts))
        except ai.AIUnavailable as e:
            st.warning(str(e))
    st.caption("These are signals based on past data and news, not predictions or advice.")

    st.subheader("Ask about this company")
    chats = st.session_state.setdefault("chats", {})
    history = chats.setdefault(symbol, [])
    for msg in history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    asked = st.session_state.get("questions_asked", 0)
    question = st.chat_input(f"Ask about {report['name']}")
    if question:
        if asked >= MAX_QUESTIONS:
            st.warning("You've reached the question limit for this visit. Please come back later.")
        else:
            st.session_state["questions_asked"] = asked + 1
            history.append({"role": "user", "content": question})
            with st.chat_message("user"):
                st.markdown(question)
            with st.chat_message("assistant"):
                try:
                    context = {"role": "user", "content": "Facts about the company:\n" + facts}
                    reply = ai.ask([context, {"role": "assistant", "content": "Understood."}] + history[-10:])
                except ai.AIUnavailable as e:
                    reply = str(e)
                st.markdown(reply)
            history.append({"role": "assistant", "content": reply})
