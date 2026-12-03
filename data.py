"""data.py - gets company, price, history, currency and news data from Yahoo Finance (free)."""
import pandas as pd
import yfinance as yf

# Some markets quote prices in cents or pence. (currency code -> (real currency, divide by))
MINOR_UNITS = {"GBp": ("GBP", 100), "GBX": ("GBP", 100), "ZAc": ("ZAR", 100), "ILA": ("ILS", 100)}

# The home currency of common countries, used when a foreign company trades in US dollars
COUNTRY_CURRENCY = {
    "Taiwan": "TWD", "Japan": "JPY", "China": "CNY", "Hong Kong": "HKD", "South Korea": "KRW",
    "India": "INR", "United Kingdom": "GBP", "Germany": "EUR", "France": "EUR", "Netherlands": "EUR",
    "Ireland": "EUR", "Spain": "EUR", "Italy": "EUR", "Belgium": "EUR", "Finland": "EUR",
    "Switzerland": "CHF", "Canada": "CAD", "Australia": "AUD", "Brazil": "BRL", "Mexico": "MXN",
    "Israel": "ILS", "Singapore": "SGD", "Denmark": "DKK", "Sweden": "SEK", "Norway": "NOK",
    "South Africa": "ZAR", "Argentina": "ARS", "Indonesia": "IDR", "Thailand": "THB",
}


# Stock exchange endings -> country, used when Yahoo doesn't send the company's country
EXCHANGE_COUNTRY = {
    ".NS": "India", ".BO": "India", ".TW": "Taiwan", ".TWO": "Taiwan", ".T": "Japan", ".HK": "Hong Kong",
    ".SS": "China", ".SZ": "China", ".KS": "South Korea", ".KQ": "South Korea", ".L": "United Kingdom",
    ".DE": "Germany", ".F": "Germany", ".PA": "France", ".AS": "Netherlands", ".MI": "Italy", ".MC": "Spain",
    ".SW": "Switzerland", ".TO": "Canada", ".V": "Canada", ".AX": "Australia", ".SA": "Brazil",
    ".MX": "Mexico", ".SI": "Singapore", ".TA": "Israel", ".CO": "Denmark", ".ST": "Sweden", ".OL": "Norway",
    ".JO": "South Africa", ".JK": "Indonesia", ".BK": "Thailand",
}


def country_from_symbol(symbol):
    """Guess the country from the stock exchange ending, like .NS for India."""
    if "." not in symbol:
        return None
    return EXCHANGE_COUNTRY.get("." + symbol.rsplit(".", 1)[1].upper())


def search_companies(query, limit=8):
    """Find companies matching a name or ticker. Returns a list of (label, symbol)."""
    try:
        quotes = yf.Search(query, max_results=20).quotes
    except Exception:
        return []
    results = []
    for q in quotes:
        if q.get("quoteType") != "EQUITY" or not q.get("symbol"):
            continue
        name = q.get("longname") or q.get("shortname") or q["symbol"]
        exchange = q.get("exchDisp") or q.get("exchange") or ""
        results.append((f"{name} ({q['symbol']}, {exchange})", q["symbol"]))
    return results[:limit]


def usd_rate(currency):
    """How many units of this currency one US dollar buys: now, 1 month ago and 1 year ago.
    Use "INDEX" for the US Dollar Index (the dollar against major world currencies)."""
    if currency == "USD":
        return None
    yahoo_symbol = "DX-Y.NYB" if currency == "INDEX" else f"{currency}=X"
    try:
        hist = yf.Ticker(yahoo_symbol).history(period="1y")["Close"].dropna()
    except Exception:
        return None
    if hist.empty:
        return None
    month_ago = hist.iloc[-22] if len(hist) > 22 else hist.iloc[0]
    return {"now": float(hist.iloc[-1]), "month_ago": float(month_ago), "year_ago": float(hist.iloc[0])}


WORLD_MARKETS = {
    "^GSPC": "🇺🇸 S&P 500 (USA)", "^IXIC": "🇺🇸 Nasdaq (USA)", "^N225": "🇯🇵 Nikkei 225 (Japan)",
    "^BSESN": "🇮🇳 Sensex (India)", "^HSI": "🇭🇰 Hang Seng (Hong Kong)", "^STOXX50E": "🇪🇺 Euro Stoxx 50 (Europe)",
}
WORLD_CURRENCIES = {"EUR": "🇪🇺 Euro", "JPY": "🇯🇵 Japanese yen", "INR": "🇮🇳 Indian rupee",
                    "CNY": "🇨🇳 Chinese yuan", "GBP": "🇬🇧 British pound", "TWD": "🇹🇼 Taiwan dollar"}

# Flags for the countries the site knows about
FLAGS = {
    "United States": "🇺🇸", "Taiwan": "🇹🇼", "Japan": "🇯🇵", "China": "🇨🇳", "Hong Kong": "🇭🇰",
    "South Korea": "🇰🇷", "India": "🇮🇳", "United Kingdom": "🇬🇧", "Germany": "🇩🇪", "France": "🇫🇷",
    "Netherlands": "🇳🇱", "Ireland": "🇮🇪", "Spain": "🇪🇸", "Italy": "🇮🇹", "Belgium": "🇧🇪", "Finland": "🇫🇮",
    "Switzerland": "🇨🇭", "Canada": "🇨🇦", "Australia": "🇦🇺", "Brazil": "🇧🇷", "Mexico": "🇲🇽", "Israel": "🇮🇱",
    "Singapore": "🇸🇬", "Denmark": "🇩🇰", "Sweden": "🇸🇪", "Norway": "🇳🇴", "South Africa": "🇿🇦",
    "Argentina": "🇦🇷", "Indonesia": "🇮🇩", "Thailand": "🇹🇭",
}


def market_overview():
    """Front page: today's change for major stock markets, and the US dollar against major currencies."""
    markets = []
    for symbol, name in WORLD_MARKETS.items():
        try:
            close = yf.Ticker(symbol).history(period="5d")["Close"].dropna()
            if len(close) >= 2:
                markets.append({"name": name, "level": float(close.iloc[-1]),
                                "change_pct": (close.iloc[-1] / close.iloc[-2] - 1) * 100})
        except Exception:
            pass
    currencies = []
    for code, name in WORLD_CURRENCIES.items():
        rate = usd_rate(code)
        if rate:
            currencies.append({"code": code, "name": name, "now": rate["now"],
                               "year_change_pct": (rate["now"] / rate["year_ago"] - 1) * 100})
    return {"markets": markets, "currencies": currencies}


def history_insights(monthly_close):
    """Turn up to 10 years of monthly prices into plain facts."""
    c = monthly_close.dropna()
    if len(c) < 13:
        return {}
    years = (c.index[-1] - c.index[0]).days / 365.25

    def change(months):
        return (c.iloc[-1] / c.iloc[-months - 1] - 1) * 100 if len(c) > months else None

    yearly = c.groupby(c.index.year).last().pct_change().dropna() * 100
    drawdown = (c / c.cummax() - 1).min() * 100
    return {
        "years_of_data": round(years, 1),
        "change_1y_pct": change(12),
        "change_5y_pct": change(60),
        "change_10y_pct": change(len(c) - 1) if years > 9 else None,
        "yearly_growth_pct": ((c.iloc[-1] / c.iloc[0]) ** (1 / years) - 1) * 100 if years >= 2 else None,
        "best_year": (int(yearly.idxmax()), float(yearly.max())) if len(yearly) >= 2 else None,
        "worst_year": (int(yearly.idxmin()), float(yearly.min())) if len(yearly) >= 2 else None,
        "biggest_drop_pct": float(drawdown),
    }


def news(ticker, limit=8):
    """Recent news headlines: (title, summary, source, date, link)."""
    items = []
    for n in (ticker.news or [])[:limit]:
        c = n.get("content", n)
        link = (c.get("canonicalUrl") or {}).get("url") or c.get("link")
        items.append({
            "title": c.get("title", ""),
            "summary": (c.get("summary") or c.get("description") or "")[:300],
            "source": (c.get("provider") or {}).get("displayName", c.get("publisher", "")),
            "date": (c.get("pubDate") or "")[:10],
            "link": link,
        })
    return [i for i in items if i["title"]]


def statement_health(ticker):
    """Backup health check from the yearly financial statements (used when Yahoo withholds the summary)."""
    health = {"revenue_growth": None, "profit_margin": None, "debt_to_equity": None}
    try:
        income = ticker.income_stmt
        revenue = income.loc["Total Revenue"].dropna()
        profit = income.loc["Net Income"].dropna()
        if len(revenue) >= 2 and revenue.iloc[1]:
            health["revenue_growth"] = revenue.iloc[0] / revenue.iloc[1] - 1
        if len(revenue) and len(profit) and revenue.iloc[0]:
            health["profit_margin"] = profit.iloc[0] / revenue.iloc[0]
        sheet = ticker.balance_sheet
        debt = sheet.loc["Total Debt"].dropna()
        equity = sheet.loc["Stockholders Equity"].dropna()
        if len(debt) and len(equity) and equity.iloc[0]:
            health["debt_to_equity"] = debt.iloc[0] / equity.iloc[0] * 100
    except Exception:
        pass
    return health


def company_report(symbol, profile_lookup=None):
    """Everything the website shows about one company.
    profile_lookup(name, symbol) is an optional backup that returns country, sector and industry."""
    t = yf.Ticker(symbol)
    hist = t.history(period="10y", interval="1mo")["Close"].dropna()
    if hist.empty:
        return None
    meta = t.history_metadata or {}   # comes with the price history, so it is always available
    try:
        info = t.info or {}           # extra details; Yahoo sometimes refuses these on cloud servers
    except Exception:
        info = {}

    # The currency must come from the price data itself, never be guessed
    listed_currency = meta.get("currency") or info.get("currency") or "USD"
    currency, divide = MINOR_UNITS.get(listed_currency, (listed_currency, 1))
    price = (meta.get("regularMarketPrice") or info.get("currentPrice") or float(hist.iloc[-1])) / divide
    hist = hist / divide
    name = info.get("longName") or meta.get("longName") or info.get("shortName") or meta.get("shortName") or symbol
    country, sector, industry = info.get("country"), info.get("sector"), info.get("industry")
    if not (country and sector) and profile_lookup:
        profile = profile_lookup(name, symbol) or {}
        country = country or profile.get("country")
        sector = sector or profile.get("sector")
        industry = industry or profile.get("industry")
    country = country or country_from_symbol(symbol) or "Unknown"

    # Health check: the summary if Yahoo sends it, otherwise the yearly statements
    backup = statement_health(t) if info.get("revenueGrowth") is None else {}
    revenue_growth = info.get("revenueGrowth", backup.get("revenue_growth"))
    profit_margin = info.get("profitMargins", backup.get("profit_margin"))
    debt_to_equity = info.get("debtToEquity", backup.get("debt_to_equity"))
    home_currency = COUNTRY_CURRENCY.get(country, currency)

    # The currency compared with the US dollar: the listing currency, or the home currency for
    # foreign companies that trade in dollars (for example TSMC's US shares)
    fx_currency = currency if currency != "USD" else home_currency
    fx = usd_rate(fx_currency) if fx_currency != "USD" else None
    if currency == "USD":
        price_usd = price
        price_home = price * fx["now"] if fx else None
    else:
        price_usd = price / fx["now"] if fx else None
        price_home = price

    return {
        "symbol": symbol,
        "name": name,
        "country": country,
        "sector": sector or "Unknown",
        "industry": industry or "",
        "about": (info.get("longBusinessSummary") or "")[:600],
        "currency": currency,
        "fx_currency": fx_currency,
        "price": price,
        "price_usd": price_usd,
        "price_home": price_home,
        "fx": fx,
        "dollar_index": usd_rate("INDEX") if fx is None else None,
        "history": hist,
        "insights": history_insights(hist),
        "valuation": {
            "price_to_earnings": info.get("trailingPE"),
            "revenue_growth_pct": revenue_growth * 100 if revenue_growth is not None else None,
            "profit_margin_pct": profit_margin * 100 if profit_margin is not None else None,
            "debt_to_equity": debt_to_equity,
            "high_52_weeks": (info.get("fiftyTwoWeekHigh") or 0) / divide or None,
            "low_52_weeks": (info.get("fiftyTwoWeekLow") or 0) / divide or None,
        },
        "news": news(t),
    }


def dollar_trend_sentence(report):
    """Plain-English sentence: is the US dollar getting stronger or weaker against this currency?"""
    fx, cur = report["fx"], report["fx_currency"]
    if not fx:
        index = report.get("dollar_index")
        if not index:
            return "This company trades in US dollars, so no currency conversion is needed."
        year_change = (index["now"] / index["year_ago"] - 1) * 100
        month_change = (index["now"] / index["month_ago"] - 1) * 100
        direction = "stronger" if year_change > 0 else "weaker"
        return (
            f"This company trades in US dollars. Against the world's major currencies, the US dollar got "
            f"{direction} over the past year ({year_change:+.1f}%). Past month: {month_change:+.1f}%. "
            f"(US Dollar Index: {index['now']:.1f})"
        )
    year_change = (fx["now"] / fx["year_ago"] - 1) * 100
    month_change = (fx["now"] / fx["month_ago"] - 1) * 100
    direction = "stronger" if year_change > 0 else "weaker"
    return (
        f"1 US dollar = {fx['now']:,.2f} {cur}. Over the past year the US dollar got {direction} "
        f"against the {cur} ({year_change:+.1f}%). Past month: {month_change:+.1f}%."
    )


def facts_for_ai(report):
    """A compact text version of the report, for the AI to read."""
    r, i, v = report, report["insights"], report["valuation"]

    def pct(x):
        return f"{x:+.1f}%" if x is not None else "unknown"

    lines = [
        f"Company: {r['name']} ({r['symbol']}), country: {r['country']}, sector: {r['sector']} {r['industry']}",
        f"Price: {r['price']:,.2f} {r['currency']}" + (f" = {r['price_usd']:,.2f} USD" if r["price_usd"] and r["currency"] != "USD" else ""),
        f"Currency: {dollar_trend_sentence(r)}",
        f"Price change: 1 year {pct(i.get('change_1y_pct'))}, 5 years {pct(i.get('change_5y_pct'))}, "
        f"10 years {pct(i.get('change_10y_pct'))}, average per year {pct(i.get('yearly_growth_pct'))}",
        (f"Best year: {i['best_year'][0]} ({pct(i['best_year'][1])}), worst year: {i['worst_year'][0]} "
         f"({pct(i['worst_year'][1])}), " if i.get("best_year") else "")
        + f"biggest drop from a peak: {pct(i.get('biggest_drop_pct'))}",
        f"Valuation: P/E {v['price_to_earnings']}, revenue growth {pct(v['revenue_growth_pct'])}, "
        f"profit margin {pct(v['profit_margin_pct'])}, "
        + (f"debt to equity {v['debt_to_equity']:.0f}% (under 50% is usually low, over 150% is high)"
           if v["debt_to_equity"] is not None else "debt to equity unknown"),
        f"About: {r['about']}",
        "Recent news:",
    ]
    lines += [f"- {n['date']} {n['source']}: {n['title']}. {n['summary']}" for n in r["news"]]
    return "\n".join(lines)


def history_table(report):
    """Price at the end of each year, for a screen-reader-friendly table."""
    h = report["history"]
    yearly = h.groupby(h.index.year).last()
    change = yearly.pct_change() * 100
    return pd.DataFrame({
        "Year": yearly.index.astype(str),
        f"Price ({report['currency']})": yearly.round(2).values,
        "Change in year": [f"{x:+.1f}%" if pd.notna(x) else "" for x in change.values],
    })
