"""
core/llm.py
═══════════
Shared LLM instance (Groq) used across all agents.
"""

from langchain_groq import ChatGroq
from config.settings import GROQ_API_KEY

llm = ChatGroq(
    model="llama-3.3-70b-versatile",
    api_key=GROQ_API_KEY,
    temperature=0.3,
)
