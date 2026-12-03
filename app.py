"""app.py - Market Insights: a free public website about companies, prices and currencies.
Run on my Mac with:  .venv/bin/streamlit run app.py
"""
import altair as alt
import streamlit as st

import ai
import data

st.set_page_config(page_title="Market Insights - stock prices, currency and AI outlook",
                   page_icon="📈", layout="wide")
MAX_QUESTIONS = 20   # per visitor, to keep the free AI limit fair for everyone
POPULAR = ["Nvidia", "Apple", "Taiwan Semiconductor", "Toyota", "Reliance Industries", "Samsung Electronics"]
UP, DOWN = "#16A34A", "#DC2626"

# Small style touches on top of the theme in .streamlit/config.toml
st.markdown("""
<style>
.hero {background: linear-gradient(120deg, #1D4ED8 0%, #2563EB 45%, #0EA5E9 100%);
       color: white; padding: 2rem 2.2rem; border-radius: 1rem; margin-bottom: 1.2rem;}
.hero h1 {color: white; margin: 0 0 .4rem 0; font-size: 2.4rem;}
.hero p {color: #E0ECFF; margin: 0; font-size: 1.05rem;}
.tag {display: inline-block; background: #E8EEF8; color: #1E3A8A; border-radius: 999px;
      padding: .15rem .7rem; margin: 0 .35rem .35rem 0; font-size: .85rem;}
.mood {display: inline-block; color: white; border-radius: 999px; padding: .2rem .9rem; font-weight: 600;}
div[data-testid="stMetricValue"] {font-size: 1.7rem;}
.stApp {background: linear-gradient(180deg, #C9DBFF 0%, #DCE8FF 35%, #E9F0FF 100%);}
[class*="st-key-card_"] {background: #FFFFFF; border-radius: 1rem; padding: .4rem .6rem;
                          box-shadow: 0 4px 18px rgba(30, 64, 175, .10); border-color: #C7D7F5 !important;}
</style>
""", unsafe_allow_html=True)


# Cache results so repeat visitors don't fetch the same data again (15 minutes for prices)
@st.cache_data(ttl=900, show_spinner=False)
def get_report(symbol):
    return data.company_report(symbol, profile_lookup=get_profile)


@st.cache_data(ttl=900, show_spinner=False)
def get_overview():
    return data.market_overview()


@st.cache_data(ttl=86400, show_spinner=False)
def get_profile(name, symbol):
    return ai.company_profile(name, symbol)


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


def change(new, old):
    return (new / old - 1) * 100 if new and old else None


def split_outlook(text):
    """Split the AI's outlook into its parts, so each can get its own colored box."""
    parts = {"positive": [], "risks": [], "watch": [], "mood": ""}
    section = None
    for line in text.splitlines():
        clean = line.strip().strip("*").strip()
        low = clean.lower()
        if low.startswith("positive signs"):
            section = "positive"
        elif low.startswith("risks"):
            section = "risks"
        elif low.startswith("what to watch"):
            section = "watch"
        elif low.startswith("overall mood"):
            parts["mood"] = clean.split(":", 1)[-1].strip()
            section = "mood"
        elif clean and section in ("positive", "risks", "watch"):
            parts[section].append(clean.lstrip("-•* ").strip())
        elif clean and section == "mood":
            parts["mood"] += " " + clean
    return parts


def dollar_metric(column, label, value):
    """Show 'Stronger' or 'Weaker' with the percentage underneath (grey: a stronger dollar isn't good or bad)."""
    if value is None:
        column.metric(label, "not available")
    else:
        column.metric(label, "Stronger" if value > 0 else "Weaker", delta=pct(value), delta_color="off")


def pick(company):
    st.session_state["query"] = company


# ---------- Header ----------
st.markdown("""
<div class="hero">
  <h1>📈 Market Insights</h1>
  <p>Search any company in the world. See its price in its own currency and in US dollars,
  whether the dollar is rising or falling, 10 years of history, the latest news,
  and an AI assistant that explains the risks and positive signs.</p>
</div>
""", unsafe_allow_html=True)

query = st.text_input("Company name or stock symbol", key="query",
                      placeholder="For example: Nvidia, TSMC, Toyota, AAPL")
st.write("Popular:")
cols = st.columns(len(POPULAR))
for col, company in zip(cols, POPULAR):
    col.button(company, on_click=pick, args=(company,), width="stretch")
st.caption("For learning only, not financial advice. Prices may be delayed. Data from Yahoo Finance.")

if not query:
    # Front page: show today's markets, so there is something useful before anyone searches
    with st.spinner("Loading today's markets..."):
        overview = get_overview()
    st.info("👆 Type a company above, or click a Popular button, to see its full report: price in two "
            "currencies, 10-year chart, health check, news and the AI outlook.")
    with st.container(border=True, key="card_1"):
        st.subheader("🌍 Today's stock markets")
        cols = st.columns(3)
        for n, m in enumerate(overview["markets"]):
            cols[n % 3].metric(m["name"], f"{m['level']:,.0f}", delta=pct(m["change_pct"]))
    with st.container(border=True, key="card_2"):
        st.subheader("💵 The US dollar around the world")
        st.caption("How much 1 US dollar buys. Arrow up: the dollar got stronger over the past year. "
                   "Arrow down: the dollar got weaker.")
        cols = st.columns(3)
        for n, c in enumerate(overview["currencies"]):
            cols[n % 3].metric(f"{c['name']} ({c['code']})", f"{c['now']:,.2f} {c['code']}",
                               delta=f"{pct(c['year_change_pct'])} dollar "
                                     f"{'stronger' if c['year_change_pct'] > 0 else 'weaker'} in 1 year",
                               delta_color="off")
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
with st.container(border=True, key="card_3"):
    st.subheader("💵 US dollar check")
    fx, cur = report["fx"], report["fx_currency"]
    d1, d2, d3 = st.columns(3)
    if fx:
        d1.metric(f"1 US dollar buys", f"{fx['now']:,.2f} {cur}")
        dollar_metric(d2, "Dollar vs 1 year ago", change(fx["now"], fx["year_ago"]))
        dollar_metric(d3, "Dollar vs 1 month ago", change(fx["now"], fx["month_ago"]))
    elif report.get("dollar_index"):
        idx = report["dollar_index"]
        d1.metric("US Dollar Index", f"{idx['now']:.1f}")
        dollar_metric(d2, "Dollar vs 1 year ago", change(idx["now"], idx["year_ago"]))
        dollar_metric(d3, "Dollar vs 1 month ago", change(idx["now"], idx["month_ago"]))
    st.write(data.dollar_trend_sentence(report))

left, right = st.columns([3, 2], gap="large")

# ---------- Left: company facts ----------
with left:
    with st.container(border=True, key="card_4"):
        st.header(report["name"])
        flag = data.FLAGS.get(report["country"], "🌐")
        tags = [f"{flag} {report['country']}", report["sector"], report["industry"], f"Symbol {report['symbol']}"]
        st.markdown("".join(f'<span class="tag">{t}</span>' for t in tags if t and "Unknown" not in t),
                    unsafe_allow_html=True)

        i = report["insights"]
        one_year = i.get("change_1y_pct")
        c1, c2, c3 = st.columns(3)
        c1.metric(f"Price in {report['currency']}", money(report["price"], report["currency"]))
        if report["currency"] != "USD":
            c2.metric("Price in US dollars", money(report["price_usd"], "USD"))
        elif report["fx_currency"] != "USD":
            c2.metric(f"Price in {report['fx_currency']} (home currency)",
                      money(report["price_home"], report["fx_currency"]))
        c3.metric("Price in 1 year", ("Up" if one_year >= 0 else "Down") if one_year is not None else "not available",
                  delta=pct(one_year) if one_year is not None else None)

    with st.container(border=True, key="card_5"):
        st.subheader(f"📅 The last {i.get('years_of_data', '?')} years")
        # Build the summary only from the facts we actually have
        parts = []
        if i.get("years_of_data", 0) < 5:
            parts.append(f"Price history on this stock exchange only goes back {i.get('years_of_data', '?')} years.")
        for span, key in (("1 year", "change_1y_pct"), ("5 years", "change_5y_pct"), ("10 years", "change_10y_pct")):
            if i.get(key) is not None:
                parts.append(f"Over {span} the price changed {pct(i[key])}.")
        if i.get("yearly_growth_pct") is not None:
            parts.append(f"That is about {pct(i['yearly_growth_pct'])} a year on average.")
        if i.get("best_year"):
            parts.append(f"Best year: {i['best_year'][0]} ({pct(i['best_year'][1])}). "
                         f"Worst year: {i['worst_year'][0]} ({pct(i['worst_year'][1])}).")
        if i.get("biggest_drop_pct") is not None:
            parts.append(f"Its biggest fall from a high point was {pct(i['biggest_drop_pct'])}.")
        st.write(" ".join(parts))

        # Chart that fits the real prices; green if the price rose over the period, red if it fell
        hist = report["history"]
        color = UP if hist.iloc[-1] >= hist.iloc[0] else DOWN
        chart_data = hist.rename("Price").reset_index()
        chart_data.columns = ["Date", "Price"]
        base = alt.Chart(chart_data).encode(
            x=alt.X("Date:T", title=None),
            y=alt.Y("Price:Q", title=f"Price ({report['currency']})", scale=alt.Scale(zero=False)),
            tooltip=[alt.Tooltip("Date:T", format="%B %Y"), alt.Tooltip("Price:Q", format=",.2f")],
        )
        chart = (base.mark_area(color=color, opacity=0.12) + base.mark_line(color=color, strokeWidth=2.5))
        st.altair_chart(chart.properties(background="white"), width="stretch")
        with st.expander("Year by year table"):
            st.dataframe(data.history_table(report), hide_index=True, width="stretch")

    v = report["valuation"]
    with st.container(border=True, key="card_6"):
        st.subheader("🩺 Health check")
        h1, h2, h3 = st.columns(3)
        h1.metric("Sales growth (1 year)", pct(v["revenue_growth_pct"]))
        h2.metric("Profit margin", pct(v["profit_margin_pct"]).lstrip("+"))
        h3.metric("Debt to equity", f"{v['debt_to_equity']:.0f}%" if v["debt_to_equity"] is not None else "not available",
                  help="Debt compared with the owners' money. Under 50% is usually low, over 150% is high.")
        if v["price_to_earnings"]:
            st.caption(f"Price to earnings: {v['price_to_earnings']:.1f}")

    with st.container(border=True, key="card_7"):
        st.subheader("📰 Latest news")
        if not report["news"]:
            st.write("No recent news found.")
        for n in report["news"]:
            st.markdown(f"**[{n['title']}]({n['link']})**  \n{n['source']} · {n['date']}")

# ---------- Right: the AI assistant ----------
with right:
    with st.container(border=True, key="card_8"):
        st.header("🤖 AI assistant")
        facts = data.facts_for_ai(report)
        with st.spinner("The assistant is reading the history and the news..."):
            try:
                outlook = split_outlook(get_outlook(symbol, facts))
                if outlook["mood"]:
                    word = outlook["mood"].split()[0].strip(".,–-").lower()
                    mood_color = {"positive": UP, "cautious": DOWN}.get(word, "#D97706")
                    st.markdown(f'Overall mood: <span class="mood" style="background:{mood_color}">'
                                f'{word.capitalize()}</span>', unsafe_allow_html=True)
                    reason = outlook["mood"].split(" ", 1)[1].lstrip("–-—: ") if " " in outlook["mood"] else ""
                    st.write(reason[:1].upper() + reason[1:])
                if outlook["positive"]:
                    st.success("**Positive signs**\n\n" + "\n".join(f"- {p}" for p in outlook["positive"]))
                if outlook["risks"]:
                    st.error("**Risks**\n\n" + "\n".join(f"- {p}" for p in outlook["risks"]))
                if outlook["watch"]:
                    st.info("**What to watch next**\n\n" + "\n".join(f"- {p}" for p in outlook["watch"]))
            except ai.AIUnavailable as e:
                st.warning(str(e))
        st.caption("These are signals based on past data and news, not predictions or advice.")

    with st.container(border=True, key="card_9"):
        st.subheader("💬 Ask about this company")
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
