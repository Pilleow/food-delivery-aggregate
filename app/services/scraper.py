import re
import time
import unicodedata
from typing import List, Dict, Any, Optional, Callable
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from app.core.config import settings

unmarketingify = lambda s, lower=False: (lambda t: ((t.lower() if lower else t).strip().rstrip(' .')))(re.sub(r"\s+", " ",re.sub(r"\b(save|oszczędź)\b", "-",re.sub(r"(?i)\b(?:up\s*to|do)\s*(\d{1,3})\s*%(?:\s*(?:off|taniej|zniżki))?\b", r"≤-\1%",re.sub(r"(?i)(?:\b(?:save|oszczędź)\b\s*(\d{1,3})\s*%|\b(\d{1,3})\s*%\s*(?:off|taniej|zniżki)\b)",lambda m: f"-{(m.group(1) or m.group(2))}%",re.sub(r"(?<!\d)\.(?!\d)", "",re.sub(r"\.{2,}", ".",re.sub(r"!+", ".",re.sub(r"(?xi)\s*(?:\$|€|£|pln|zł)\s*", " ",unicodedata.normalize("NFC", s))))))))))


def make_driver(headless: bool = True):
    from selenium.webdriver.chrome.options import Options
    opts = Options()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--window-size=1280,1600")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--lang=pl-PL")
    opts.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
    driver = webdriver.Chrome(options=opts)
    return driver


def parse_rating(score_el, count_el):
    try:
        score_txt = score_el.get_text(strip=True)
        score = int(score_txt[:-1]) / 100.0 if score_txt.endswith("%") else float(score_txt.replace(",", "."))
        count_txt = (count_el.get_text(strip=True) if count_el else "").strip()
        if count_txt.startswith("(") and count_txt.endswith(")"):
            count_txt = count_txt[1:-1]
        return score, count_txt or "0"
    except Exception:
        return -1.0, "0"


def _img_src(node):
    if not node:
        return ""
    return node.get("src") or node.get("data-src") or node.get("srcset", "").split(" ")[0] or ""


def scrape_promotions(
        glovo_url: str,
        pyszne_url: str,
        headless: bool = True,
        wait_seconds: int = 25,
) -> List[Dict[str, Any]]:
    """
    Connects results of your existing `scrape_promotions(...)` (Glovo)
    and the Pyszne function above. Returns a single combined list of cards.
    - Assumes `scrape_promotions` is already defined/imported.
    - Each function manages its own driver (independent).
    - Deduplicates by (store.name, store.url).
    """
    # 1) Glovo
    glovo_cards = scrape_glovo_promotions(
        url=glovo_url,
        headless=headless,
        wait_seconds=wait_seconds
    )

    # 2) Pyszne
    pyszne_cards = scrape_pyszne_promotions(
        url=pyszne_url,
        headless=headless,
        wait_seconds=wait_seconds
    )

    # 3) merge + dedupe
    combined: List[Dict[str, Any]] = []
    seen = set()
    for block in glovo_cards + pyszne_cards:
        key = (
            (block.get("store", {}).get("name") or "").strip().lower(),
            (block.get("store", {}).get("url") or "").strip().lower(),
        )
        if key in seen:
            continue
        seen.add(key)
        combined.append(block)
    return combined


def scrape_glovo_promotions(
        url: str = settings.DEFAULT_GLOVO_URL,
        headless: bool = True, wait_seconds: int = 20,
        progress_cb=None,
        cancel_cb: Optional[Callable[[], bool]] = None):
    driver = make_driver(headless=headless)
    cards = []
    try:
        driver.get(url)
        WebDriverWait(driver, wait_seconds).until(EC.presence_of_element_located((By.CSS_SELECTOR, "a")))
        time.sleep(1)
        soup = BeautifulSoup(driver.page_source, "lxml")

        all_cards = [a for a in soup.select("a[href].store-card") if a.select("div.store-card-promo")]
        total = len(all_cards)
        done = 0

        for a in all_cards:
            if cancel_cb and cancel_cb():
                break

            if not a.select("div.store-card-promo"):
                continue

            store_url = a.get("href") or ""
            full_url = urljoin("https://glovoapp.com", store_url)
            rating_score_el = a.select_one("span.store-card-rating__label")
            rating_count_el = a.select_one("span.store-card-rating__label--secondary")
            has_rating = rating_score_el is not None and rating_score_el.get_text(strip=True) != "--"
            score, count_txt = parse_rating(rating_score_el, rating_count_el) if has_rating else (-1.0, "0")

            store_img_el = a.select_one("img.store-card__image__inner")
            store_fee_el = a.select_one("div.store-card-service-fee__price")
            store_eta_el = a.select_one("div.eta")
            store_tag_el = a.select_one("div.store-card__footer__tag")
            store_name_el = a.select_one("h3.store-card__footer__title")

            promotions: List[dict] = []

            # visit store with small retry
            for attempt in range(2):
                try:
                    driver.get(full_url)
                    WebDriverWait(driver, wait_seconds).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, "div.store__body__dynamic-content"))
                    )
                    time.sleep(1)
                    break
                except Exception:
                    if attempt == 1:
                        raise
                    time.sleep(2)

            store_soup = BeautifulSoup(driver.page_source, "lxml")
            if cancel_cb and cancel_cb():
                break

            # layout 1: list
            found = False
            for block in store_soup.select("div.list"):
                title = block.select_one("p.list__title")
                if title and title.get_text(strip=True).lower() == "promocje":
                    for p in block.select("div.product-row"):
                        picture = _img_src(p.select_one("img.product-row__picture"))
                        name = (p.select_one("div.product-row__name span span") or p.select_one(
                            "div.product-row__name")).get_text(strip=True) if p.select_one(
                            "div.product-row__name") else ""
                        promo_badge = p.select_one("div.promotions-wrapper .product-row__info__promotion")
                        promo_price = p.select_one("span.product-price__effective")
                        original_price = p.select_one("span.product-price__original")
                        description = p.select_one("span.product-row__info__description")
                        promotions.append({
                            "image": picture,
                            "name": unmarketingify(name),
                            "description": unmarketingify(description.get_text(strip=True)) if description else "",
                            "promotion": promo_badge.get_text(strip=True) if promo_badge else "",
                            "promo_price": promo_price.get_text(strip=True) if promo_price else "",
                            "original_price": original_price.get_text(strip=True) if original_price else "",
                            "is_prime_only": p.select_one("div.tag-text--prime") is not None
                        })
                    found = True
                    break

            # layout 2: grid
            if not found:
                for block in store_soup.select("div.grid"):
                    title = block.select_one("p.grid__title")
                    if title and title.get_text(strip=True).lower() == "promocje":
                        for p in block.select("div.product-row, div.tile"):
                            picture = _img_src(p.select_one("img.tile__image.store-product-image") or p.select_one(
                                "img.product-row__picture"))
                            name_el = p.select_one("span.tile__description span") or p.select_one(
                                "div.product-row__name span span")
                            promo_badge = p.select_one("div.tag-text__text") or p.select_one(
                                "div.promotions-wrapper .product-row__info__promotion")
                            promo_price = p.select_one("span.product-price__effective")
                            original_price = p.select_one("span.product-price__original")
                            promotions.append({
                                "image": picture,
                                "name": unmarketingify(name_el.get_text(strip=True)) if name_el else "",
                                "description": "",
                                "promotion": promo_badge.get_text(strip=True) if promo_badge else "",
                                "promo_price": promo_price.get_text(strip=True) if promo_price else "",
                                "original_price": original_price.get_text(strip=True) if original_price else "",
                                "is_prime_only": p.select_one("div.tag-text--prime") is not None
                            })
                        break

            if promotions:
                cards.append({
                    "promotions": promotions,
                    "store": {
                        "name": unmarketingify(store_name_el.get_text(strip=True)) if store_name_el else "",
                        "url": store_url,
                        "img": _img_src(store_img_el) or "https://glovoapp.com/images/svg/bckg-pattern.svg",
                        "fee": unmarketingify(store_fee_el.get_text(strip=True)) if store_fee_el else "",
                        "eta": unmarketingify(store_eta_el.get_text(strip=True)) if store_eta_el else "",
                        "tag": unmarketingify(store_tag_el.get_text(strip=True)) if store_tag_el else "",
                        "provider": "glovo"
                    },
                    "rating": {"score": score, "count": count_txt}
                })

            done += 1
            if progress_cb: progress_cb(done, total)

        return cards
    finally:
        driver.quit()


def scrape_pyszne_promotions(
        url: str,
        headless: bool = True,
        wait_seconds: int = 20,
        progress_cb=None,
        cancel_cb: Optional[Callable[[], bool]] = None,
) -> List[Dict[str, Any]]:
    """
    Scrapes ONLY the listing page. For each card that shows an offer badge,
    returns a 'card' shaped like your Glovo mapping. The 'promotions' field
    contains a single summary entry built from the listing's offer text.
    """

    # Reuse your patterns
    RATING_RE = re.compile(r"(\d+[.,]?\d*)\s*stars?.*?\((\d+)\)", re.IGNORECASE)

    def _img_src(el) -> str:
        if not el:
            return ""
        # Prefer explicit src
        src = el.get("src") or ""
        if src:
            return src
        # Fallback to first URL in srcset
        srcset = el.get("srcset") or ""
        if srcset:
            return (srcset.split(",")[0] or "").split()[0]
        return ""

    def _parse_rating(block) -> tuple[float, str]:
        # Accept both aria-label and visible text
        aria = block.get("aria-label", "") if block else ""
        txt = aria or (block.get_text(" ", strip=True) if block else "")
        # Try strict pattern: "4,4 stars from 500+ reviews"
        m = RATING_RE.search(txt)
        if not m:
            # Looser fallback: pick first two numbers as (score, count)
            nums = re.findall(r"\d+[.,]?\d*", txt)
            score = nums[0] if nums else ""
            count = nums[1] if len(nums) > 1 else "0"
            try:
                return (float(score.replace(",", ".")) if score else -1.0, count or "0")
            except Exception:
                return (-1.0, "0")
        score_s, count_s = m.group(1), m.group(2)
        try:
            return (float(score_s.replace(",", ".")), count_s)
        except Exception:
            return (-1.0, count_s or "0")

    def _click_cookies_if_present(driver):
        try:
            time.sleep(0.5)
            for sel in [
                "#onetrust-accept-btn-handler",
                "button[aria-label*='accept' i]",
                "button[aria-label*='zgadz' i]",
                "button[title*='Accept' i]",
                "button[title*='Akceptuj' i]",
            ]:
                for b in driver.find_elements(By.CSS_SELECTOR, sel):
                    try:
                        b.click()
                        time.sleep(0.4)
                        return
                    except Exception:
                        pass
        except Exception:
            pass

    def _scroll_until_cards_loaded(driver, max_rounds: int = 40, pause: float = 0.7):
        last_h, stable = 0, 0
        WebDriverWait(driver, wait_seconds).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "body"))
        )
        _click_cookies_if_present(driver)
        time.sleep(0.8)
        for _ in range(max_rounds):
            if cancel_cb and cancel_cb():
                break
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(pause)
            h = driver.execute_script("return document.body.scrollHeight") or 0
            if h == last_h:
                stable += 1
            else:
                stable = 0
            last_h = h
            # consider it loaded when we scrolled twice without growth
            if stable >= 2:
                break
        # small jiggle
        for _ in range(2):
            driver.execute_script("window.scrollBy(0, -200);")
            time.sleep(0.2)
            driver.execute_script("window.scrollBy(0,  400);")
            time.sleep(0.2)

    driver = make_driver(headless=headless)
    try:
        driver.get(url)
        _scroll_until_cards_loaded(driver)
        soup = BeautifulSoup(driver.page_source, "lxml")

        cards: List[Dict[str, Any]] = []
        base = "https://www.pyszne.pl"

        # policz total PRZED pętlą (tylko te z badge i w ramach limitu)
        all_cards = soup.select("div.restaurant-card-shell_card__IMerh[data-qa='restaurant-card']")
        eligible = []
        for card in all_cards:
            offer_container = card.select_one(".restaurant-card_offer-text-body__NX9_O, [data-qa='restaurant-offer']")
            if offer_container:
                eligible.append(card)
        total = len(eligible)
        done = 0

        for card in eligible:
            if cancel_cb and cancel_cb():
                break

            a = card.select_one("a[href]")
            if not a:
                done += 1
                if progress_cb: progress_cb(done, total)
                continue

            offer_container = card.select_one(".restaurant-card_offer-text-body__NX9_O, [data-qa='restaurant-offer']")
            offer_text_el = offer_container.select_one(".restaurant-offer_offer-text__ifRFN") or offer_container
            offer_text = offer_text_el.get_text(strip=True) if offer_text_el else ""

            # Store fields...
            store_url = a.get("href") or ""
            full_url = urljoin(base, store_url)
            store_name_el = card.select_one("[data-qa='restaurant-info-name'], .restaurant-card_restaurant-name__lEVVi")
            store_name = store_name_el.get_text(strip=True) if store_name_el else (a.get("title") or "")

            rating_el = card.select_one("[data-qa='restaurant-ratings'], [aria-label*='stars']")
            score, count_txt = _parse_rating(rating_el) if rating_el else (-1.0, "0")

            store_fee_el = card.select_one("[data-qa='restaurant-delivery-fee']")
            store_eta_el = card.select_one("[data-qa='restaurant-eta']")
            store_tag_el = card.select_one("[data-qa='restaurant-cuisine']")

            store_logo_el = card.select_one("img.restaurant-logo_card-logo__sZ8bu")
            store_img_el = store_logo_el or card.select_one("picture img")
            store_img = _img_src(store_img_el) or "https://glovoapp.com/images/svg/bckg-pattern.svg"

            promotions = [{
                "image": "",
                "name": "",
                "description": "",
                "promotion": unmarketingify(offer_text),
                "promo_price": "",
                "original_price": "",
                "is_prime_only": False
            }]

            cards.append({
                "promotions": promotions,
                "store": {
                    "name": unmarketingify(store_name) or "",
                    "url": full_url,
                    "img": store_img,
                    "fee": unmarketingify(store_fee_el.get_text(strip=True)) if store_fee_el else "",
                    "eta": unmarketingify(store_eta_el.get_text(strip=True)) if store_eta_el else "",
                    "tag": unmarketingify(store_tag_el.get_text(strip=True)) if store_tag_el else "",
                    "provider": "pyszne"
                },
                "rating": {"score": score, "count": count_txt},
            })

            done += 1
            if progress_cb: progress_cb(done, total)

        return cards

    finally:
        try: driver.quit()
        except Exception: pass
