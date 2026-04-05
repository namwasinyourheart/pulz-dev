from rich import print
from firecrawl import Firecrawl
from dotenv import load_dotenv
import os

# Load environment variables from .env file
load_dotenv()

# Get API key from environment
api_key = os.environ.get("FIRECRAWL_API_KEY")
if not api_key:
    raise ValueError("FIRECRAWL_API_KEY not set. Please set it in .env file or environment variable.")

app = Firecrawl(api_key=api_key)

data = app.scrape(
    # "tldr.tech/ai/04-03-2026",
    "https://www.therundown.ai/p/ai-just-made-the-billion-dollar-solo-founder-real",
    only_main_content=False,
    max_age=172800000,
    parsers=["pdf"],
    formats=["markdown"]
)

print(data.markdown)