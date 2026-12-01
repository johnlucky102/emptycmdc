"""Parsing of books.toscrape.com listing pages."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from urllib.parse import urljoin

from bs4 import BeautifulSoup

RATING_WORDS = {
    "One": 1,
    "Two": 2,
    "Three": 3,
    "Four": 4,
    "Five": 5,
}


@dataclass(frozen=True)
class Book:
    title: str
    price: Decimal
    rating: int
    in_stock: bool
    url: str


@dataclass(frozen=True)
class PageResult:
    books: list[Book]
    next_url: str | None


class ParseError(Exception):
    """Raised when a card in a listing page cannot be parsed."""

    def __init__(self, message: str, page_url: str) -> None:
        super().__init__(f"{message} (page: {page_url})")
        self.page_url = page_url


def _parse_card(card, index: int, page_url: str) -> Book:
    where = f"card {index}"

    link = card.select_one("h3 a")
    if link is None or not link.get("href"):
        raise ParseError(f"{where} is missing its title link", page_url)
    title = (link.get("title") or "").strip()
    if not title:
        raise ParseError(f"{where} has an empty title", page_url)
    url = urljoin(page_url, link["href"])

    price_el = card.select_one("p.price_color")
    if price_el is None:
        raise ParseError(f"{where} ({title!r}) is missing its price", page_url)
    price_text = (
        price_el.get_text().strip().replace("\xa0", "").replace("£", "").strip()
    )
    try:
        price = Decimal(price_text)
    except InvalidOperation as exc:
        raise ParseError(
            f"{where} ({title!r}) has an unparseable price {price_text!r}", page_url
        ) from exc

    rating_el = card.select_one("p.star-rating")
    rating = None
    if rating_el is not None:
        for class_name in rating_el.get("class", []):
            if class_name in RATING_WORDS:
                rating = RATING_WORDS[class_name]
                break
    if rating is None:
        raise ParseError(f"{where} ({title!r}) has an invalid star rating", page_url)

    availability_el = card.select_one("p.instock.availability")
    if availability_el is None:
        raise ParseError(
            f"{where} ({title!r}) is missing its availability", page_url
        )
    availability = availability_el.get_text(" ", strip=True)
    if "In stock" in availability:
        in_stock = True
    elif "Out of stock" in availability:
        in_stock = False
    else:
        raise ParseError(
            f"{where} ({title!r}) has an unrecognised availability {availability!r}",
            page_url,
        )

    return Book(title=title, price=price, rating=rating, in_stock=in_stock, url=url)


def _next_url(soup, page_url: str) -> str | None:
    """Return the absolute URL of the next listing page, or ``None`` on the last page."""
    next_link = soup.select_one("li.next a")
    if next_link is None:
        return None
    href = next_link.get("href")
    if not href:
        return None
    return urljoin(page_url, href)


def parse_page(html: str, page_url: str) -> PageResult:
    """Parse every book card on one listing page.

    ``next_url`` is the absolute URL of the following listing page, or ``None``
    when the page has no ``li.next`` link (i.e. it is the last page). A page with
    no book cards at all, or any card with an unusable field, raises
    :class:`ParseError` carrying ``page_url``.
    """
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("article.product_pod")
    if not cards:
        raise ParseError("no book cards found on the page", page_url)
    books = [_parse_card(card, index, page_url) for index, card in enumerate(cards)]
    return PageResult(books=books, next_url=_next_url(soup, page_url))
