# Market Insights

A free public website: search any company in the world and see

- its share price in its own currency and in US dollars
- whether the US dollar is getting stronger or weaker against that currency
- 10 years of price history, the best and worst years, and the biggest fall
- a health check (revenue growth, profit margin, debt)
- the latest news
- an AI assistant that lists positive signs, risks and what to watch next, and answers questions

For learning only, not financial advice.

## How it works
- Data: Yahoo Finance via `yfinance` (free, no key)
- AI: open models (gpt-oss) through Groq's free API online, or Llama through Ollama on my Mac
- Website: Streamlit, hosted free on Streamlit Community Cloud

## Run on my Mac
1. python3 -m venv .venv
2. .venv/bin/pip install -r requirements.txt ollama
3. ollama pull llama3.2   (only needed when there's no Groq key)
4. .venv/bin/streamlit run app.py

## Publish online
Add the Groq key in Streamlit Cloud under the app's Settings, then Secrets:

    GROQ_API_KEY = "your-key-here"
