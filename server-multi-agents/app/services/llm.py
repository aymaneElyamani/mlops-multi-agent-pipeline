"""Configurer le provider LLM, les tools autorisés et les outputs structurés.
"""

from pathlib import Path

from dotenv import load_dotenv
from langchain_groq import ChatGroq

env_path = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(env_path)

llm = ChatGroq(
    model="openai/gpt-oss-120b", temperature=0
)
