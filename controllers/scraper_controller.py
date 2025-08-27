import asyncio
from typing import List, Dict, Optional
from fastapi import APIRouter, HTTPException
from bs4 import BeautifulSoup
import aiohttp
from urllib.parse import urljoin
from pydantic import BaseModel, HttpUrl
from typing import Optional, List, Dict, Any
from models.scraper import ScrapedData_Pydantic, ScrapedData
import html_to_json

class ScrapeRequest(BaseModel):
    url: HttpUrl
    max_items: int = 10
    scrape_type: str = "generic"  # Can be "generic", "news", "ecommerce" etc.
    selectors: Optional[Dict[str, str]] = None  # Custom CSS selectors

class ScrapedItem(BaseModel):
    url: HttpUrl
    title: Optional[str] = None
    content: Optional[str] = None
    metadata: Dict[str, Any] = {}

class ScrapeResponse(BaseModel):
    success: bool
    message: str
    data: List[ScrapedItem]
    stats: Dict[str, int] = {}

class SaveScrapedDataRequest(BaseModel):
    source_url: HttpUrl
    data: List[Dict[str, Any]]

router = APIRouter()

def extract_quotes_from_html(html: str, page_url: str) -> List[Dict]:
    soup = BeautifulSoup(html, "html.parser")
    quotes = []

    for quote_tag in soup.find_all("div", class_="quote"):
        text = quote_tag.find("span", class_="text").get_text() if quote_tag.find("span", class_="text") else ""
        author = quote_tag.find("small", class_="author").get_text() if quote_tag.find("small", class_="author") else ""
        tags = [tag.get_text() for tag in quote_tag.find_all("a", class_="tag")]

        quotes.append({
            "text": text,
            "author": author,
            "tags": tags,
            "url": page_url  # Adding the URL from the page context
        })
        # print(quotes)
    
    return quotes



class GenericScraper:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.session = None

    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, *args):
        await self.session.close()

    async def fetch_page(self, url: str) -> Optional[BeautifulSoup]:
        try:
            async with self.session.get(url) as response:
                if response.status == 200:
                    html = await response.text(encoding='utf-8')  # Explicit encoding
                    if isinstance(html, bytes):  # Check if it's bytes
                        html = html.decode('utf-8')  # Decode to string
                    return BeautifulSoup(html, 'lxml')
                else:
                    print(f"HTTP Error {response.status} for {url}")
        except Exception as e:
            print(f"Error fetching {url}: {e}")
        return None

    def clean_text(self, text: str) -> str:
        return ' '.join(text.split()) if text else ""

    def make_absolute_url(self, relative_url: str) -> str:
        return urljoin(self.base_url, relative_url)



    async def extract_items(self, soup: BeautifulSoup, selectors: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
        items = []
        default_selectors = {
            'item': 'article',
            'title': 'h1',   # Fallback to <h1> for titles if selectors are not provided
            'url': 'a',      # Fallback to <a> for links if selectors are not provided
            'content': 'p'   # Fallback to <p> for content if selectors are not provided
        }
        selectors = selectors or default_selectors  # Use default selectors if none provided

        for item in soup.select(selectors['item']):
            try:
                # Extract title safely
                title_element = item.select_one(selectors['title'])
                title = str(self.clean_text(title_element.text)) if title_element else ""

                # Extract URL safely
                url_element = item.select_one(selectors['url'])
                url = str(self.make_absolute_url(url_element['href'])) if url_element and url_element.has_attr('href') else ""

                # Extract content safely
                content_element = item.select_one(selectors['content'])
                content = str(self.clean_text(content_element.text)) if content_element else ""

                # Append the extracted item to the list
                items.append({
                    'url': url,
                    'title': title,
                    'content': content,
                    'metadata': {
                        'source': str(self.base_url)  # Ensure base_url is string
                    }
                })
            except Exception as e:
                print(f"Error parsing item: {str(e)}")  # Ensure exception is converted to string
        return items

@router.post("/scrape", response_model=ScrapeResponse)
async def scrape_website(request: ScrapeRequest):
    try:
        async with GenericScraper(base_url=request.url) as scraper:
            soup = await scraper.fetch_page(str(request.url))
            # print(str(soup))
            if not soup:
                raise HTTPException(status_code=400, detail="Failed to fetch page")
            # quotes = extract_quotes_from_html(str(soup))
            quotes = extract_quotes_from_html(str(soup), str(request.url))
            print(quotes)
            scraped_items = []
            for quote in quotes:
                scraped_items.append(ScrapedItem(
                    url=quote["url"],
                    title=f"Quote by {quote['author']}" if quote['author'] else "Anonymous Quote",
                    content=quote["text"],
                    metadata={
                        "author": quote["author"],
                        "tags": quote["tags"],
                        "source": str(request.url)
                    }
                ))
        
            # # If you still want to return raw HTML as part of the response, you can do it here:
            # raw_html = str(soup)
            
            if not quotes:
                return {
                    "success": False,
                    "message": "No quotes found on the page",
                    "data": [],
                    "stats": {"returned_items": 0}
                }
            else:
                return {
                    "success": True,
                    "message": "Site Scraped Successfully",
                    "data": scraped_items,  # List of quotes
                    "stats": {
                        # "Length": len(raw_html),
                        "returned_items": len(quotes)  # Number of quotes extracted
                    }
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Scraping failed: {str(e)}")

@router.post("/scrape/save", response_model=ScrapedData_Pydantic)
async def save_scraped_data(request: SaveScrapedDataRequest):
    try:
        scraped_data = await ScrapedData.create(
            source_url=request.source_url,
            data=request.data,
            processed=False
        )
        return await ScrapedData.from_tortoise_orm(scraped_data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save data: {str(e)}")

@router.get("/scrape/history", response_model=List[ScrapedData_Pydantic])
async def get_scraping_history(limit: int = 10):
    return await ScrapedData.from_queryset(
        ScrapedData.all().order_by("-created_at").limit(limit)
    )