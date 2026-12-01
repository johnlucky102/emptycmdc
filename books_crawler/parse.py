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


def _parse_card(card, page_url: str) -> Book:
    link = card.select_one("h3 a")
    if link is None or not link.get("title") or not link.get("href"):
        raise ParseError("card is missing its title link", page_url)
    title = link["title"]
    url = urljoin(page_url, link["href"])

    price_el = card.select_one("p.price_color")
    if price_el is None:
        raise ParseError(f"card {title!r} is missing its price", page_url)
    price_text = price_el.get_text().strip().replace("\xa0", "").replace("£", "")
    try:
        price = Decimal(price_text)
    except InvalidOperation as exc:
        raise ParseError(f"card {title!r} has an unparseable price {price_text!r}", page_url) from exc

    rating_el = card.select_one("p.star-rating")
    rating = None
    if rating_el is not None:
        for class_name in rating_el.get("class", []):
            if class_name in RATING_WORDS:
                rating = RATING_WORDS[class_name]
                break
    if rating is None:
        raise ParseError(f"card {title!r} is missing its star rating", page_url)

    availability_el = card.select_one("p.instock.availability")
    if availability_el is None:
        raise ParseError(f"card {title!r} is missing its availability", page_url)
    in_stock = "In stock" in availability_el.get_text()

    return Book(title=title, price=price, rating=rating, in_stock=in_stock, url=url)


def parse_page(html: str, page_url: str) -> PageResult:
    """Parse every book card on one listing page.

    Pagination is not handled yet, so ``next_url`` is always ``None``.
    """
    soup = BeautifulSoup(html, "html.parser")
    books = [_parse_card(card, page_url) for card in soup.select("article.product_pod")]
    return PageResult(books=books, next_url=None)
