import os
from langchain_tavily import TavilySearch
from dotenv import load_dotenv

load_dotenv()

web_search_tool = TavilySearch(
    max_results=5,
    description="Search the web for current information. News or any topic."
)