import os
import requests
from langchain_core.tools import tool

@tool
def get_weather(city: str) -> str:
    """Get  current weather for a city."""
    api_key = os.getenv("OPENWEATHER_API_KEY")
    url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={api_key}&units=metric"

    try:
        res = requests.get(url).json()
        if res.get("cod") != 200:
            return f"Could not find weather for {city}."
        
        name    = res["name"]
        temp    = res["main"]["temp"]
        feels   = res["main"]["feels_like"]
        desc    = res["weather"][0]["description"]
        humidity = res["main"]["humidity"]

        return (
            f"🌤 Weather in {name}:\n"
            f"🌡 Temp: {temp}°C (feels like {feels}°C)\n"
            f"💧 Humidity: {humidity}%\n"
            f"☁️ {desc.capitalize()}"
        )

    except Exception as e:
        return f"Weather fetch failed:{str(e)}"
