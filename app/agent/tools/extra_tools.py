import requests
from bs4 import BeautifulSoup
from langchain_core.tools import tool
from youtube_transcript_api import YouTubeTranscriptApi

@tool
def summarize_youtube(url: str) -> str:
    """Summarize a YouTube video from its URL. Use this when a user sends a YouTube link."""
    try:
        video_id = url.split("v=")[-1].split("&")[0]
        transcript = YouTubeTranscriptApi.get_transcript(video_id)
        # Taking more text but staying within token limits
        text = " ".join([t["text"] for t in transcript[:100]]) 
        return f"📺 Video Content: {text}"
    except Exception as e:
        return f"Error fetching transcript: {str(e)}"

@tool
def summarize_url(url: str) -> str:
    """Fetch and summarize any webpage. Use this for general website links."""
    try:
        res = requests.get(url, timeout=10, headers={'User-Agent': 'Mozilla/5.0'})
        soup = BeautifulSoup(res.text, "html.parser")
        # Remove script and style elements
        for script in soup(["script", "style"]):
            script.extract()
        text = soup.get_text()
        return text[:3000] # Return first 3000 chars for the agent to process
    except Exception as e:
        return f"Error reading URL: {str(e)}"

@tool
def get_latest_news(topic: str) -> str:
    """Get the latest news about a specific topic."""
    # This uses a public search API or a specific news API like NewsAPI
    # For now, we can route this to your existing web search tool if available
    return f"Searching news for: {topic}"

@tool
def analyze_image_description(description: str) -> str:
    """Analyze a visual description of an image. Note: Current model uses text descriptions."""
    return f"Analyzing image: {description}"