# Books to Scrape Crawler Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Crawl toàn bộ 1000 sách của books.toscrape.com thành CSV 5 cột (title, price, rating, in_stock, url), có test offline và một lệnh chạy thật.

**Architecture:** Bốn module tách lớp — `parse.py` (hàm thuần, HTML → `Book`/`PageResult`), `fetch.py` (nơi duy nhất chạm mạng, lo UA/timeout/delay/retry), `crawl.py` (đi theo `next_url`), `cli.py` (argparse + ghi CSV streaming). Test dùng HTML thật đã lưu và client giả, không gọi mạng.

**Tech Stack:** Python 3.11+, `requests`, `beautifulsoup4` (`html.parser`), `pytest`.

**Spec:** `docs/superpowers/specs/2026-12-01-books-crawler-design.md`

## Global Constraints

- Python 3.11+; package ở root repo là `books_crawler/` (không `src/`), chạy được `python -m books_crawler.cli` mà không cần install.
- Dependency: `requests`, `beautifulsoup4`, `pytest`. Không dùng `lxml`.
- `BASE_URL = "https://books.toscrape.com/"`.
- User-Agent chính xác: `books-crawler/1.0 (learning project for superpowers workflow)`.
- Timeout 15.0 giây; delay mặc định 1.0 giây giữa hai trang (không delay trước request đầu, không delay sau request cuối).
- Retry: tối đa 3 lần thử cho timeout / lỗi mạng / 5xx, backoff 1s rồi 2s, backoff thay cho delay (không cộng dồn). 4xx không retry.
- Header CSV chính xác: `title,price,rating,in_stock,url`; `price` format `f"{price:.2f}"`; `in_stock` là `true`/`false`; file mở `encoding="utf-8"`, `newline=""`.
- Toàn bộ pytest phải chạy được khi tắt mạng. Không test nào chạm mạng.
- Site là sandbox cho scraping, không có `robots.txt`; vẫn giữ delay + UA ở mọi request thật.

## Review Focus

Những kiểu đầu vào / sự cố mà spec ngầm đòi nhưng dễ làm hỏng chương trình — mỗi dòng đã có test ở task tương ứng.

1. Trang cuối không có nút `next` → crawler phải dừng, không lặp vô hạn (Task 2, Task 5).
2. Site trả 404 khi URL đổi → lỗi ngay, không retry, không sinh CSV rỗng im lặng (Task 4).
3. Chữ hiển thị của title bị cắt `...` → phải đọc attribute `title` (Task 1).
4. Giá có `£`/chuỗi lạ → `Decimal` đúng, CSV không còn `£`; giá không parse được là lỗi to (Task 1, Task 2, Task 6).
5. Rớt mạng giữa chừng → giữ các dòng đã ghi, stderr có số dòng + URL, exit 1 (Task 7).

---

## Task 1: Scaffold, fixtures, parse trường của một card

**Files:**
- Create: `pyproject.toml`
- Create: `books_crawler/__init__.py` (rỗng)
- Create: `books_crawler/parse.py`
- Create: `tests/fixtures/page-1.html`, `tests/fixtures/page-2.html`, `tests/fixtures/page-50.html`
- Create: `tests/test_parse.py`
- Modify: `.gitignore` (thêm `books.csv`, `.pytest_cache/`, `__pycache__/`)

**Interfaces:**
- Produces: `Book(title: str, price: Decimal, rating: int, in_stock: bool, url: str)` — frozen dataclass; `PageResult(books: list[Book], next_url: str | None)`; `ParseError(Exception)` với attribute `page_url`; `parse_page(html: str, page_url: str) -> PageResult`.

- [ ] **Step 1: Tạo scaffold và tải fixture**

`pyproject.toml`:

```toml
[project]
name = "books-crawler"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = ["requests", "beautifulsoup4"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
```

```powershell
pip install requests beautifulsoup4 pytest
New-Item -ItemType Directory -Force tests/fixtures | Out-Null
python -c "import pathlib,requests; pages={'page-1.html':'https://books.toscrape.com/','page-2.html':'https://books.toscrape.com/catalogue/page-2.html','page-50.html':'https://books.toscrape.com/catalogue/page-50.html'}; [pathlib.Path('tests/fixtures',n).write_bytes(requests.get(u, headers={'User-Agent':'books-crawler/1.0 (learning project for superpowers workflow)'}, timeout=15).content) for n,u in pages.items()]"
```

Kiểm: mỗi file fixture > 50KB và `page-1.html` chứa 20 lần `article class="product_pod"`.

- [ ] **Step 2: Viết test đỏ cho parse**

`tests/test_parse.py`:

```python
import pathlib
from decimal import Decimal

from books_crawler.parse import Book, parse_page

BASE = "https://books.toscrape.com/"
FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_page_1_has_20_books():
    assert len(parse_page(read("page-1.html"), BASE).books) == 20


def test_first_book_matches_site():
    book = parse_page(read("page-1.html"), BASE).books[0]
    assert book == Book(
        title="A Light in the Attic",
        price=Decimal("51.77"),
        rating=3,
        in_stock=True,
        url="https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html",
    )


def test_titles_come_from_attribute_not_truncated_text():
    books = parse_page(read("page-1.html"), BASE).books
    assert not any(b.title.endswith("...") for b in books)


def test_html_entities_are_decoded():
    titles = [b.title for b in parse_page(read("page-1.html"), BASE).books]
    assert "Shakespeare's Sonnets" in titles


def test_ratings_are_one_to_five():
    books = parse_page(read("page-1.html"), BASE).books
    assert {b.rating for b in books} <= {1, 2, 3, 4, 5}
    assert max(b.rating for b in books) == 5
```

- [ ] **Step 3: Chạy test, xác nhận fail**

Run: `pytest tests/test_parse.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'books_crawler'`.

- [ ] **Step 4: Viết `parse.py` tối thiểu**

Signature bắt buộc:

```python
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
    def __init__(self, message: str, page_url: str) -> None: ...


def parse_page(html: str, page_url: str) -> PageResult
```

Lấy dữ liệu: card là `html.parser` + `BeautifulSoup`, selector `article.product_pod`; title là `h3 a["title"]`; price là `p.price_color` text bỏ `£` rồi `Decimal`; rating là từ thứ hai trong class `star-rating {One..Five}` map sang 1..5; `in_stock` là `"In stock"` có trong `p.instock.availability`; url là `urljoin(page_url, h3 a["href"])`. Trong task này `next_url` luôn `None` (Task 2 làm phân trang).

- [ ] **Step 5: Chạy test, xác nhận pass**

Run: `pytest tests/test_parse.py -v`
Expected: 5 passed.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml books_crawler tests .gitignore
git commit -m "feat: parse book cards from listing HTML"
```

## Task 2: Phân trang và lỗi parse

**Files:**
- Modify: `books_crawler/parse.py`
- Test: `tests/test_parse.py`

**Interfaces:**
- Consumes: `parse_page`, `ParseError`, `PageResult` từ Task 1.
- Produces: `PageResult.next_url` là URL tuyệt đối của trang kế tiếp hoặc `None`; `ParseError.page_url` luôn có giá trị.

- [ ] **Step 1: Viết test đỏ cho `next_url` và các lỗi**

Thêm vào `tests/test_parse.py`:

```python
import pytest

from books_crawler.parse import ParseError, parse_page

PAGE_2 = "https://books.toscrape.com/catalogue/page-2.html"
PAGE_50 = "https://books.toscrape.com/catalogue/page-50.html"

CARD = """<article class="product_pod">
<h3><a href="catalogue/x_1/index.html" title="X">X</a></h3>
<p class="star-rating Three"></p>
<p class="price_color">{price}</p>
<p class="instock availability">In stock</p>
</article>"""


def test_next_url_from_root_page():
    assert parse_page(read("page-1.html"), BASE).next_url == PAGE_2


def test_next_url_resolves_relative_to_current_page():
    assert parse_page(read("page-2.html"), PAGE_2).next_url == (
        "https://books.toscrape.com/catalogue/page-3.html"
    )


def test_last_page_has_no_next_url():
    assert parse_page(read("page-50.html"), PAGE_50).next_url is None


def test_page_without_cards_raises():
    with pytest.raises(ParseError) as excinfo:
        parse_page("<html><body>no products here</body></html>", BASE)
    assert excinfo.value.page_url == BASE


def test_bad_price_raises_with_page_url():
    with pytest.raises(ParseError) as excinfo:
        parse_page(CARD.format(price="not a price"), BASE)
    assert "price" in str(excinfo.value)
    assert excinfo.value.page_url == BASE
```

- [ ] **Step 2: Chạy test, xác nhận fail**

Run: `pytest tests/test_parse.py -v`
Expected: FAIL ở 4 test mới (`next_url` là `None`; không raise).

- [ ] **Step 3: Cài phân trang và lỗi**

`next_url` lấy href của `li.next a` rồi `urljoin(page_url, href)`; không có `li.next` thì `None`. Raise `ParseError(message, page_url)` khi: không có card nào; price không chuyển được sang `Decimal`; rating class lạ; title rỗng; availability không chứa "In stock"/"Out of stock". Message nêu field và vị trí card (index).

- [ ] **Step 4: Chạy test, xác nhận pass**

Run: `pytest tests/test_parse.py -v`
Expected: 10 passed.

- [ ] **Step 5: Commit**

```bash
git add books_crawler/parse.py tests/test_parse.py
git commit -m "feat: resolve next page URL and fail loudly on bad cards"
```

## Task 3: HttpClient — UA, timeout, decode, delay

**Files:**
- Create: `books_crawler/fetch.py`
- Test: `tests/test_fetch.py`

**Interfaces:**
- Consumes: không.
- Produces: `HttpClient(user_agent: str, delay: float = 1.0, timeout: float = 15.0, session=None, sleep=time.sleep, clock=time.monotonic)` với `get(url: str) -> str`; `FetchError(Exception)`.

- [ ] **Step 1: Viết test đỏ**

`tests/test_fetch.py`:

```python
import pytest

from books_crawler.fetch import FetchError, HttpClient

UA = "books-crawler/1.0 (learning project for superpowers workflow)"


class FakeResponse:
    def __init__(self, body: bytes = b"", status_code: int = 200):
        self.content = body
        self.status_code = status_code


class FakeSession:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, headers=None, timeout=None):
        self.calls.append({"url": url, "headers": headers, "timeout": timeout})
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class FakeClock:
    def __init__(self, value: float = 0.0):
        self.value = value

    def __call__(self) -> float:
        return self.value


def test_get_decodes_utf8():
    session = FakeSession(FakeResponse("£51.77 O’Brien".encode("utf-8")))
    client = HttpClient(UA, session=session, sleep=lambda s: None, clock=FakeClock())
    assert client.get("https://example.test/") == "£51.77 O’Brien"


def test_sends_user_agent_and_timeout():
    session = FakeSession(FakeResponse(b"ok"))
    client = HttpClient(UA, session=session, sleep=lambda s: None, clock=FakeClock())
    client.get("https://example.test/")
    assert session.calls[0]["headers"]["User-Agent"] == UA
    assert session.calls[0]["timeout"] == 15.0


def test_waits_between_requests():
    slept = []
    clock = FakeClock(0.0)
    session = FakeSession(FakeResponse(b"a"), FakeResponse(b"b"))
    client = HttpClient(UA, delay=1.0, session=session, sleep=slept.append, clock=clock)
    client.get("https://example.test/1")
    assert slept == []
    clock.value = 0.3
    client.get("https://example.test/2")
    assert slept == [pytest.approx(0.7)]


def test_no_wait_when_enough_time_passed():
    slept = []
    clock = FakeClock(0.0)
    session = FakeSession(FakeResponse(b"a"), FakeResponse(b"b"))
    client = HttpClient(UA, delay=1.0, session=session, sleep=slept.append, clock=clock)
    client.get("https://example.test/1")
    clock.value = 2.0
    client.get("https://example.test/2")
    assert slept == []
```

- [ ] **Step 2: Chạy test, xác nhận fail**

Run: `pytest tests/test_fetch.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'books_crawler.fetch'`.

- [ ] **Step 3: Viết `fetch.py` phần cơ bản**

`__init__` tạo `requests.Session()` nếu không được inject. `get` thực hiện: nếu đã có request trước, `wait = delay - (clock() - last_end)` và `sleep(wait)` khi `wait > 0`; gọi `session.get(url, headers={"User-Agent": self.user_agent}, timeout=self.timeout)`; ghi `last_end = clock()`; trả `resp.content.decode("utf-8")`. Task này chưa xử lý status lỗi/retry.

- [ ] **Step 4: Chạy test, xác nhận pass**

Run: `pytest tests/test_fetch.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add books_crawler/fetch.py tests/test_fetch.py
git commit -m "feat: HTTP client with user agent, timeout and politeness delay"
```

## Task 4: Retry, 4xx và FetchError

**Files:**
- Modify: `books_crawler/fetch.py`
- Test: `tests/test_fetch.py`

**Interfaces:**
- Produces: hành vi retry cố định — 3 lần thử, backoff `[1, 2]`, 4xx không retry; lỗi cuối cùng là `FetchError` với message chứa status (nếu có) và URL.

- [ ] **Step 1: Viết test đỏ cho retry**

Thêm vào `tests/test_fetch.py`:

```python
import requests


def test_retries_three_attempts_with_backoff():
    slept = []
    session = FakeSession(
        requests.ConnectionError("boom"), requests.Timeout("slow"), FakeResponse(b"ok")
    )
    client = HttpClient(
        UA, session=session, sleep=slept.append, clock=FakeClock()
    )
    assert client.get("https://example.test/") == "ok"
    assert len(session.calls) == 3
    assert slept == [1, 2]


def test_gives_up_after_three_attempts():
    session = FakeSession(*[requests.Timeout("slow")] * 3)
    client = HttpClient(UA, session=session, sleep=lambda s: None, clock=FakeClock())
    with pytest.raises(FetchError):
        client.get("https://example.test/")
    assert len(session.calls) == 3


def test_404_is_not_retried():
    session = FakeSession(FakeResponse(b"nope", status_code=404))
    client = HttpClient(UA, session=session, sleep=lambda s: None, clock=FakeClock())
    with pytest.raises(FetchError) as excinfo:
        client.get("https://example.test/missing")
    assert len(session.calls) == 1
    assert "404" in str(excinfo.value)
    assert "https://example.test/missing" in str(excinfo.value)


def test_500_is_retried():
    session = FakeSession(FakeResponse(b"", status_code=500), FakeResponse(b"ok"))
    client = HttpClient(UA, session=session, sleep=lambda s: None, clock=FakeClock())
    assert client.get("https://example.test/") == "ok"
    assert len(session.calls) == 2
```

- [ ] **Step 2: Chạy test, xác nhận fail**

Run: `pytest tests/test_fetch.py -v`
Expected: FAIL — không có retry, không raise `FetchError`.

- [ ] **Step 3: Cài retry**

Vòng lặp tối đa 3 attempt quanh lời gọi `session.get`. Bắt `requests.RequestException`; response `>= 500` coi như lỗi tạm; response `400..499` raise `FetchError` ngay không retry. Trước lần thử lại thứ hai `sleep(1)`, thứ ba `sleep(2)`. Sau mỗi attempt cập nhật `last_end = clock()`. Hết lượt raise `FetchError` chứa URL và status/message cuối.

- [ ] **Step 4: Chạy test, xác nhận pass**

Run: `pytest tests/test_fetch.py -v`
Expected: 8 passed.

- [ ] **Step 5: Commit**

```bash
git add books_crawler/fetch.py tests/test_fetch.py
git commit -m "feat: retry transient failures and fail fast on 4xx"
```

## Task 5: `crawl()` đi theo chuỗi trang

**Files:**
- Create: `books_crawler/crawl.py`
- Test: `tests/test_crawl.py`

**Interfaces:**
- Consumes: client có `get(url) -> str`; `parse_page`, `PageResult` từ Task 1–2.
- Produces: `BASE_URL`; `crawl(client, max_pages: int | None = None) -> Iterator[Book]`; `ShortCrawlError(Exception)` với `pages_crawled`, `pages_requested`.

- [ ] **Step 1: Viết test đỏ**

`tests/test_crawl.py`:

```python
import pathlib

import pytest

from books_crawler.crawl import BASE_URL, ShortCrawlError, crawl

FIXTURES = pathlib.Path(__file__).parent / "fixtures"
PAGE_2_URL = "https://books.toscrape.com/catalogue/page-2.html"
PAGE_3_URL = "https://books.toscrape.com/catalogue/page-3.html"


def read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


class FakeClient:
    def __init__(self, pages: dict[str, str]):
        self.pages = pages
        self.calls: list[str] = []

    def get(self, url: str) -> str:
        self.calls.append(url)
        return self.pages[url]


def chain() -> FakeClient:
    return FakeClient(
        {
            BASE_URL: read("page-1.html"),
            PAGE_2_URL: read("page-2.html"),
            PAGE_3_URL: read("page-50.html"),
        }
    )


def test_follows_chain_to_the_end():
    client = chain()
    books = list(crawl(client))
    assert len(books) == 60
    assert client.calls == [BASE_URL, PAGE_2_URL, PAGE_3_URL]


def test_stops_after_max_pages():
    client = chain()
    assert len(list(crawl(client, max_pages=2))) == 40
    assert len(client.calls) == 2


def test_short_chain_raises_when_fewer_pages_than_requested():
    with pytest.raises(ShortCrawlError) as excinfo:
        list(crawl(chain(), max_pages=50))
    assert excinfo.value.pages_crawled == 3
    assert excinfo.value.pages_requested == 50
```

- [ ] **Step 2: Chạy test, xác nhận fail**

Run: `pytest tests/test_crawl.py -v`
Expected: FAIL — module `books_crawler.crawl` không tồn tại.

- [ ] **Step 3: Viết `crawl.py`**

Bắt đầu `url = BASE_URL`, `pages = 0`. Lặp: `result = parse_page(client.get(url), url)`; tăng `pages`; log stderr `page {pages}/{max_pages} · {books_so_far} books` (không có `max_pages` thì bỏ mẫu số); yield từng `Book`; nếu `max_pages` và `pages >= max_pages` thì return; `url = result.next_url`, `None` thì thoát vòng. Nếu `max_pages` và `pages < max_pages` khi chuỗi kết thúc → raise `ShortCrawlError(pages_crawled=pages, pages_requested=max_pages)`. `max_pages` là `None` hoặc `<= 0` nghĩa là chạy đến hết.

- [ ] **Step 4: Chạy test, xác nhận pass**

Run: `pytest tests/test_crawl.py -v`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add books_crawler/crawl.py tests/test_crawl.py
git commit -m "feat: crawl listing pages through next links"
```

## Task 6: CLI ghi CSV (đường thành công)

**Files:**
- Create: `books_crawler/cli.py`
- Test: `tests/test_cli.py`
- Create: `tests/conftest.py` (dùng chung `FakeClient`, `chain()`, `read()`)

**Interfaces:**
- Consumes: `crawl`, `ShortCrawlError`, `BASE_URL`; `HttpClient`.
- Produces: `main(argv: list[str] | None = None, client_factory=None) -> int`; flags `--pages` (int, default 50), `--delay` (float, default 1.0), `--out` (path, default `books.csv`). `client_factory` là callable **không tham số** trả về client; khi `None`, `main` tự dựng `HttpClient(UA, delay=args.delay)`.

- [ ] **Step 1: Tách helper test dùng chung**

Chuyển `FakeClient`, `chain()`, `read()`, `PAGE_2_URL`, `PAGE_3_URL` từ `tests/test_crawl.py` sang `tests/conftest.py` (import trong test_crawl), giữ nguyên hành vi.

- [ ] **Step 2: Viết test đỏ**

`tests/test_cli.py`:

```python
import csv

from books_crawler.cli import main
from conftest import chain


def test_writes_csv_with_header_and_rows(tmp_path):
    out = tmp_path / "books.csv"
    code = main(["--pages", "2", "--out", str(out)], client_factory=chain)
    assert code == 0
    with out.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 40
    assert list(rows[0].keys()) == ["title", "price", "rating", "in_stock", "url"]
    assert rows[0]["title"] == "A Light in the Attic"
    assert rows[0]["price"] == "51.77"
    assert rows[0]["in_stock"] == "true"
```

- [ ] **Step 3: Chạy test, xác nhận fail**

Run: `pytest tests/test_cli.py -v`
Expected: FAIL — module `books_crawler.cli` không tồn tại.

- [ ] **Step 4: Viết `cli.py`**

`argparse` với 3 flag đúng default. `UA = "books-crawler/1.0 (learning project for superpowers workflow)"` khai báo trong `cli.py`. Dựng client:

```python
client = client_factory() if client_factory else HttpClient(UA, delay=args.delay)
```

Ghi CSV streaming: mở `args.out` (`encoding="utf-8"`, `newline=""`), `DictWriter` với header đúng thứ tự, ghi từng `Book` ngay trong vòng lặp `crawl(...)`. Trả `0`. Task này chưa xử lý exception.

- [ ] **Step 5: Chạy test, xác nhận pass**

Run: `pytest tests/test_cli.py -v`
Expected: 1 passed.

- [ ] **Step 6: Commit**

```bash
git add books_crawler/cli.py tests/test_cli.py tests/conftest.py
git commit -m "feat: stream crawled books to CSV from the CLI"
```

## Task 7: CLI — giữ dữ liệu đã ghi khi lỗi

**Files:**
- Modify: `books_crawler/cli.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: `FetchError`, `ParseError`, `ShortCrawlError`.
- Produces: exit code `1` cho mọi lỗi; stderr chứa số dòng đã ghi và URL/nguyên nhân; file CSV giữ nguyên các dòng đã ghi.

- [ ] **Step 1: Viết test đỏ**

Thêm vào `tests/test_cli.py`:

```python
import csv

from books_crawler.crawl import BASE_URL
from books_crawler.fetch import FetchError
from conftest import PAGE_2_URL, PAGE_3_URL, FakeClient, chain, read


class FailingOnPage2(FakeClient):
    def get(self, url: str) -> str:
        if url == PAGE_2_URL:
            raise FetchError(f"GET {url} failed: 500")
        return super().get(url)


def failing_chain() -> FailingOnPage2:
    return FailingOnPage2(
        {
            BASE_URL: read("page-1.html"),
            PAGE_2_URL: read("page-2.html"),
            PAGE_3_URL: read("page-50.html"),
        }
    )


def rows_in(path):
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def test_fetch_error_keeps_written_rows(tmp_path, capsys):
    out = tmp_path / "books.csv"
    code = main(["--pages", "50", "--out", str(out)], client_factory=failing_chain)
    assert code == 1
    assert len(rows_in(out)) == 20
    err = capsys.readouterr().err
    assert "20" in err
    assert PAGE_2_URL in err


def test_short_chain_is_reported(tmp_path, capsys):
    out = tmp_path / "books.csv"
    code = main(["--pages", "50", "--out", str(out)], client_factory=chain)
    assert code == 1
    assert len(rows_in(out)) == 60
    assert "3/50" in capsys.readouterr().err


def test_parse_error_reports_page_url(tmp_path, capsys):
    broken = FakeClient({BASE_URL: "<html><body>changed</body></html>"})
    out = tmp_path / "books.csv"
    code = main(["--pages", "1", "--out", str(out)], client_factory=lambda: broken)
    assert code == 1
    assert BASE_URL in capsys.readouterr().err
```

`read()` và `PAGE_3_URL` được export từ `tests/conftest.py` ở Task 6.

- [ ] **Step 2: Chạy test, xác nhận fail**

Run: `pytest tests/test_cli.py -v`
Expected: FAIL — exception bay ra ngoài, exit code khác 1.

- [ ] **Step 3: Cài xử lý lỗi**

Bọc vòng lặp ghi trong `try/except (FetchError, ParseError, ShortCrawlError)`. Dùng `try/finally` để file luôn được flush/close trước khi in. Đếm số dòng đã ghi; in stderr: `Đã lưu {n} dòng. Lỗi tại {url}: {reason}`; riêng `ShortCrawlError` in `chỉ crawl được {pages_crawled}/{pages_requested} trang`. Trả `1`.

- [ ] **Step 4: Chạy test, xác nhận pass**

Run: `pytest -v`
Expected: toàn bộ pass (khoảng 19 test).

- [ ] **Step 5: Commit**

```bash
git add books_crawler/cli.py tests/test_cli.py tests/conftest.py
git commit -m "feat: keep partial CSV and report failing URL on errors"
```

## Task 8: Nghiệm thu chạy thật

**Files:**
- Modify: `.gitignore` (đảm bảo có `books.csv`)
- Không tạo file code mới.

- [ ] **Step 1: Chạy thử 1 trang**

```powershell
python -m books_crawler.cli --pages 1 --delay 1 --out books.csv
```

Expected: exit 0; file có 21 dòng (1 header + 20 sách).

- [ ] **Step 2: Chạy đủ 50 trang, đo thời gian**

```powershell
Measure-Command { python -m books_crawler.cli --pages 50 --delay 1 --out books.csv }
```

Expected: exit 0; thời gian ≥ 49 giây.

- [ ] **Step 3: Kiểm dữ liệu**

```powershell
python -c "import csv; rows=list(csv.DictReader(open('books.csv',encoding='utf-8'))); print(len(rows)); print(rows[0]); print(sum(1 for r in rows if r['price'].startswith('£'))); print(sum(1 for r in rows if r['title'].endswith('...'))); print(sorted({r['rating'] for r in rows}))"
```

Expected: `1000`; dòng đầu là `A Light in the Attic` giá `51.77`; hai số đếm bằng `0`; rating là `['1','2','3','4','5']`.

- [ ] **Step 4: Commit**

```bash
git add .gitignore
git commit -m "chore: ignore generated CSV output"
```

---

## Ghi chú thi hành

- Mỗi task là một chu kỳ đỏ → xanh → commit; không gộp test của task sau vào task trước.
- Không được thêm dependency ngoài `requests`, `beautifulsoup4`, `pytest`.
- Fixture HTML là dữ liệu thật đã lưu; không sửa nội dung fixture.
- Không chạy mạng trong pytest; Task 8 là bước nghiệm thu thủ công, không đưa vào test suite.
