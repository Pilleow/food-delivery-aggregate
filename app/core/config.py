import os

from dotenv import load_dotenv

load_dotenv()

class Settings:
    DEFAULT_GLOVO_URL: str = "https://glovoapp.com/pl/pl/krakow/jedzenie_1/promotions/"
    DEFAULT_PYSZNE_URL: str = "https://www.pyszne.pl/en/delivery/food/30-084?filter=tasty-deals&filter=offers"
    DATABASE_URL: str = os.getenv("DATABASE_URL")
    API_KEY: str = os.getenv("SCRAPER_API_KEY")
    CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS").split(",")]

settings = Settings()
