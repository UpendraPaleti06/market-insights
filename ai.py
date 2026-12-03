"""ai.py - the website's AI brain.

Online (public website): uses Groq's free API, which runs open models such as gpt-oss. Needs GROQ_API_KEY.
On my Mac without a key: falls back to Llama through Ollama, so I can test for free.
"""
import os

import requests

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]   # best first, then backups
OLLAMA_MODEL = "llama3.2"

SYSTEM_PROMPT = (
    "You are Market Insights, an assistant on a free public website about companies and stocks. "
    "Use ONLY the facts provided and well-known general knowledge. If something is not in the facts, say you don't know. "
    "Never promise what a stock will do and never tell anyone to buy or sell. Talk about risks, positive signs "
    "and what to watch, and always give the reason. Keep answers short, clear and in plain English. "
    "Mention prices in the local currency and in US dollars when relevant."
)

SIGNALS_PROMPT = (
    "Using the facts below, write a short outlook in exactly this format:\n"
    "Positive signs:\n- (3 points, each with the fact behind it)\n"
    "Risks:\n- (3 points, each with the fact behind it)\n"
    "What to watch next:\n- (2 points, for example upcoming news, currency moves or government decisions)\n"
    "Overall mood: one word (Positive, Mixed or Cautious) and one sentence why.\n"
    "Do not use markdown headings or bold. This is not financial advice.\n\nFacts:\n"
)


class AIUnavailable(Exception):
    pass


def _groq_key():
    try:
        import streamlit as st
        if "GROQ_API_KEY" in st.secrets:
            return st.secrets["GROQ_API_KEY"]
    except Exception:
        pass
    return os.environ.get("GROQ_API_KEY")


def ask(messages):
    """Send a conversation to the AI and return its reply text."""
    full = [{"role": "system", "content": SYSTEM_PROMPT}] + messages
    key = _groq_key()
    if key:
        for model in GROQ_MODELS:
            r = requests.post(GROQ_URL, headers={"Authorization": f"Bearer {key}"},
                              json={"model": model, "messages": full, "temperature": 0.3}, timeout=60)
            if r.status_code == 200:
                return r.json()["choices"][0]["message"]["content"]
            if r.status_code == 429:
                raise AIUnavailable("The assistant has reached today's free limit. Please try again later.")
        raise AIUnavailable("The assistant is not available right now. Please try again later.")
    try:
        import ollama
        return ollama.chat(model=OLLAMA_MODEL, messages=full)["message"]["content"]
    except Exception:
        raise AIUnavailable("The AI assistant is not set up yet.")


def company_profile(name, symbol):
    """Backup when Yahoo withholds details: ask the AI for the company's home country, sector and industry."""
    import json
    question = (
        f"For the listed company {name} (stock symbol {symbol}), reply with ONLY a JSON object with the keys "
        '"country" (the country where its headquarters are, for example "Taiwan" or "United States"), '
        '"sector" and "industry". Use null for anything you are not sure about.'
    )
    try:
        text = ask([{"role": "user", "content": question}])
        return json.loads(text[text.find("{"): text.rfind("}") + 1])
    except Exception:
        return {}


def outlook(facts):
    """Positive signs, risks and what to watch, based on the facts."""
    return ask([{"role": "user", "content": SIGNALS_PROMPT + facts}])
