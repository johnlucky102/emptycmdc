# Books to Scrape crawler — thiết kế

- Ngày: 2026-12-01
- Trạng thái: đã được người duyệt chốt nội dung (duyệt kèm 2 bổ sung về `test_fetch.py` và xử lý lỗi giữa chừng)
- Nguồn: `https://books.toscrape.com`

## 1. Ý định và lý do

Mục đích là **học và kiểm chứng quy trình superpowers** (brainstorming → design → plan → TDD → review), không phải thu thập dữ liệu thật. Sản phẩm là một crawler Python lấy tên sách và giá từ books.toscrape.com, xuất CSV, có test chạy offline. Dữ liệu tạo ra được xem là không dùng thật.

Site là sandbox công khai dành cho scraping, không có `robots.txt` (404), nằm sau HTML tĩnh — không cần trình duyệt headless.

## 2. Mục tiêu, ngoài phạm vi, anti-goals

**Mục tiêu**

- Crawl đủ 50 trang danh sách, tổng 1000 sách.
- Mỗi sách gồm: title đầy đủ, price (số), rating (1–5), in_stock, url tuyệt đối.
- Xuất CSV 5 cột, ghi streaming.
- Toàn bộ test chạy offline, không gọi mạng.
- Có một lệnh chạy thật riêng, tôn trọng site (delay ~1s, User-Agent rõ ràng).

**Ngoài phạm vi**

- Không crawl trang chi tiết sách, không tải ảnh, không lọc theo category.
- Không lưu DB, không cào song song, không đóng gói phát hành lên PyPI.
- Không hỗ trợ incremental update hay resume giữa các lần chạy (dừng giữa chừng thì giữ file, lần sau chạy lại từ đầu).

**Anti-goals**

- Sinh CSV rỗng mà không báo lỗi khi layout site đổi.
- Test chạm mạng hoặc phụ thuộc thời điểm chạy.
- Gửi request dồn dập, không delay, không nhận diện.

## 3. Ràng buộc

- Python 3.11+.
- Thư viện: `requests`, `beautifulsoup4` (dùng `html.parser` built-in, không cần `lxml`), `pytest`.
- Mạng chỉ cần cho hai việc: chép fixture một lần, và lệnh chạy thật. Test chạy được khi tắt mạng.
- Repo đặt package ở root để chạy `python -m books_crawler.cli` không cần bước install.

## 4. Các hướng đã cân nhắc

**A. Module tách lớp, test bằng fixture + client giả (đã chọn)**

- `parse.py` là hàm thuần, không I/O; `fetch.py` là nơi duy nhất chạm mạng; `crawl.py` điều phối; `cli.py` lo tham số và CSV.
- Test offline bằng HTML thật đã lưu và `FakeClient`, không mock thư viện HTTP.
- Ưu: TDD rõ nhất, parse kiểm được bằng dữ liệu thật, dễ thêm field/retry sau này.
- Nhược: 4 module + `__init__.py` là hơi nhiều lớp so với quy mô.

**B. Một file `crawler.py`, test mock HTTP (`responses`/`requests-mock`)**

- Ưu: ít file, đọc liền mạch.
- Nhược: parse dính vào chỗ gọi HTTP, test phải mock thay vì kiểm hàm thuần; khó tái dùng parser; loại vì làm mờ phần cần học.

**C. Scrapy (spider + feed export)**

- Ưu: có sẵn delay/retry/export, sát production.
- Nhược: dependency nặng, mô hình async làm test đơn vị kém trực diện, phần lớn hành vi đã có sẵn nên ít đất học TDD; overkill cho HTML tĩnh.

**Quyết định:** chọn A. Người duyệt đồng ý, kèm yêu cầu gộp `Book` vào `parse.py` cho gọn.

## 5. Cấu trúc dự án

```text
books_crawler/
  __init__.py     # rỗng
  parse.py        # Book, PageResult, ParseError, parse_page()
  fetch.py        # FetchError, HttpClient
  crawl.py        # BASE_URL, crawl()
  cli.py          # main(argv, client_factory)
tests/
  fixtures/page-1.html, page-2.html, page-50.html
  test_parse.py
  test_fetch.py
  test_crawl.py
  test_cli.py
pyproject.toml    # khai báo deps + cấu hình pytest (testpaths, pythonpath)
```

## 6. `parse.py`

```python
@dataclass(frozen=True)
class Book:
    title: str      # a["title"], không lấy chữ hiển thị (chữ bị cắt "...")
    price: Decimal  # "£51.77" -> Decimal("51.77")
    rating: int     # class "Three" -> 3
    in_stock: bool  # "In stock" -> True
    url: str        # urljoin(page_url, href)

@dataclass(frozen=True)
class PageResult:
    books: list[Book]
    next_url: str | None   # urljoin(page_url, "catalogue/page-2.html") ...

class ParseError(Exception):
    # message + page_url + mô tả vị trí card và field hỏng

def parse_page(html: str, page_url: str) -> PageResult
```

Chi tiết:

- Card là `article.product_pod`.
- Title: `h3 a["title"]`.
- Price: text của `p.price_color`, bỏ `£`, chuyển `Decimal` (giá trên site không có dấu ngăn nghìn).
- Rating: class `star-rating {One..Five}` → `1..5`; class không nhận diện được → `ParseError`.
- In stock: text `p.instock.availability` chứa "In stock" → `True`, "Out of stock" → `False`.
- URL: `urljoin(page_url, href)`.
- `next_url`: href của `li.next a` nếu có, ghép bằng `urljoin(page_url, href)`; trang cuối trả `None`.
- `parse_page` raise `ParseError` khi không tìm thấy `article.product_pod` nào, để layout đổi không tạo CSV rỗng im lặng.
- Một card lỗi giữa trang (title rỗng, price không ra `Decimal`, availability lạ, rating lạ) cũng raise `ParseError`, thông điệp nêu `page_url`, vị trí card và field hỏng. Không bỏ qua card, không ghi giá trị đoán: anti-goal là không có CSV sai một cách im lặng.
- `ParseError` mang theo `page_url` để tầng CLI in được URL gây lỗi mà không phải bọc lại exception.

## 7. `fetch.py`

```python
class FetchError(Exception): ...

class HttpClient:
    def __init__(self, user_agent: str, delay: float = 1.0, timeout: float = 15.0,
                 session: requests.Session | None = None,
                 sleep=time.sleep, clock=time.monotonic): ...
    def get(self, url: str) -> str
```

- User-Agent mặc định: `books-crawler/1.0 (learning project for superpowers workflow)`.
- Timeout mặc định 15s.
- Delay đo bằng `clock`, áp dụng **giữa hai request**: `sleep(max(0, delay - elapsed))`; không sleep trước request đầu, không sleep sau request cuối.
- Retry: tối đa **3 lần thử** cho timeout, lỗi mạng và response 5xx; nghỉ **1s rồi 2s** giữa các lần. Hết lượt → `FetchError`.
- **4xx không retry** — raise `FetchError` ngay, thông điệp kèm status code và URL.
- Backoff của retry **thay cho** delay giữa hai trang, không cộng dồn: giữa hai lần thử chỉ sleep 1s rồi 2s.
- Delay giữa hai trang đo từ lúc **kết thúc lần thử cuối cùng** của request trước; vì vậy một chuỗi retry không bị cộng thêm delay lần nữa, và test retry thấy `sleep` đúng `[1, 2]`.
- Decode `resp.content.decode("utf-8")` thay vì tin `resp.text`.
- `sleep`/`clock`/`session` inject được để test không chờ thật và không đi mạng.

## 8. `crawl.py`

```python
BASE_URL = "https://books.toscrape.com/"
def crawl(client, max_pages: int | None = None) -> Iterator[Book]
```

- Bắt đầu từ `BASE_URL`, yield từng `Book`, đi tiếp `next_url`.
- Dừng khi `next_url is None` hoặc đã đủ `max_pages`.
- Log tiến độ ra stderr: `page 7 · 140 books`; khi `max_pages > 0` thì `page 7/50 · 140 books` (mẫu số chính là `max_pages`, không hardcode tổng số trang của site).
- Khi `max_pages > 0` mà chuỗi phân trang kết thúc sớm hơn số trang yêu cầu (site đổi layout) → báo lỗi theo §9, không lặng lẽ coi là thành công.
- Không dedupe; URL sách trên site là duy nhất, thêm bước dedupe là YAGNI.

## 9. `cli.py`

```bash
python -m books_crawler.cli --pages 50 --delay 1 --out books.csv
```

- `--pages` mặc định 50, `0` nghĩa là chạy đến hết.
- `--delay` mặc định 1.0 (giây).
- `--out` mặc định `books.csv`.
- `main(argv: list[str] | None = None, client_factory=HttpClient) -> int`; test truyền `FakeClient` qua `client_factory`, không có đường nào để test đi ra mạng.
- CSV ghi streaming: mở file trước khi crawl, `csv.DictWriter`, `encoding="utf-8"`, `newline=""` (bắt buộc trên Windows).
- Header: `title,price,rating,in_stock,url`. Price format `f"{price:.2f}"`. `in_stock` ghi `true`/`false`.
- Lỗi giữa chừng (`FetchError`/`ParseError`): **giữ nguyên các dòng đã ghi**, flush/close file, in ra stderr số dòng đã lưu và URL gây lỗi, thoát mã `1`.
- Chuỗi phân trang kết thúc sớm hơn `--pages` (site đổi layout, mất nút next): in ra stderr `chỉ crawl được N/M trang`, giữ nguyên dữ liệu đã ghi, thoát mã `1`.
- Không có lỗi: thoát mã `0`.

## 10. Test offline

**Fixture** — chép nguyên 3 trang thật, tổng ~300–400KB, commit vào repo:

- `page-1.html` ← `https://books.toscrape.com/`
- `page-2.html` ← `https://books.toscrape.com/catalogue/page-2.html`
- `page-50.html` ← `https://books.toscrape.com/catalogue/page-50.html`

**`tests/test_fetch.py`** (bổ sung theo yêu cầu):

- Retry: session giả fail 2 lần rồi thành công → gọi đúng 3 lần, `sleep` nhận `[1, 2]` (backoff thay delay, không cộng dồn).
- Hết lượt retry → `FetchError`.
- 4xx (vd. 404) → `FetchError` ngay, không retry (session chỉ được gọi 1 lần).
- 5xx → có retry.
- User-Agent và timeout có mặt trong request gửi đi (kiểm headers/`request` object của session giả).
- Delay: hai lần `get` liên tiếp với `clock` giả → `sleep` được gọi với `max(0, delay - elapsed)`; request đầu không sleep.
- Decode UTF-8: body tiếng Anh có ký tự typographic/`£` trả về đúng.

**`tests/test_parse.py`**

- Trang 1 → 20 sách; sách đầu: `A Light in the Attic`, `Decimal("51.77")`, rating 3, `in_stock True`, URL tuyệt đối.
- Không title nào kết thúc bằng `...`.
- `Shakespeare's Sonnets` được giải mã đúng entity.
- `next_url`: trang 1 → `.../catalogue/page-2.html`; trang 2 → `.../catalogue/page-3.html` (bắt lỗi urljoin); trang 50 → `None`.
- HTML không có card → `ParseError`.
- Rating lạ → `ParseError`.

**`tests/test_crawl.py`**

- `FakeClient` map URL → fixture, đếm số lần gọi. Chuỗi 3 trang dựng từ HTML thật: `page-1.html` phục vụ ở `BASE_URL` (next → `catalogue/page-2.html`), `page-2.html` ở `.../catalogue/page-2.html` (next → `.../catalogue/page-3.html`), `page-50.html` ở `.../catalogue/page-3.html` (next `None`, đóng vai trang cuối). Không thêm fixture mới, không sinh HTML giả.
- Crawl đi đúng chuỗi 3 trang (60 sách) và dừng khi `next_url is None`.
- `max_pages=2` chỉ lấy 2 trang (40 sách), `FakeClient` được gọi đúng 2 lần.
- Generator yield `Book` theo đúng thứ tự xuất hiện trên trang.

**`tests/test_cli.py`**

- `main(["--pages","2","--out", tmp_path], client_factory=FakeClient)` → CSV đúng header, 40 dòng, price 2 chữ số thập phân, đọc lại bằng UTF-8 không lỗi.
- Lỗi giữa chừng: `FakeClient` fail ở trang 2 → file vẫn còn 20 dòng của trang 1, stderr chứa số dòng đã lưu và URL lỗi, exit code `1`.
- Chuỗi kết thúc sớm: `--pages 50` với `FakeClient` chỉ có 3 trang → exit code `1`, stderr chứa `3/50`, file vẫn có 60 dòng.
- Thành công → exit code `0`.

## 11. Tiêu chí hoàn thành

- `pytest` xanh khi tắt mạng.
- Lệnh chạy thật ra đúng 1000 dòng dữ liệu + header, 5 cột, không còn `£`, không có `...` trong title, rating trong 1–5.
- Thời gian chạy ≥ ~49 giây, chứng tỏ delay có tác dụng; log không có 4xx/5xx.
- Lỗi giữa chừng để lại file CSV còn dữ liệu đã ghi (không rỗng, không ghi đè mất), kèm thông báo rõ ràng.

## 12. Các quyết định đã chốt khi trao đổi

1. Package đặt ở root, không dùng `src/`.
2. Giữ nguyên 3 fixture đầy đủ thay vì cắt nhỏ.
3. `in_stock` ghi `true`/`false` trong CSV.
4. Retry 3 lần, nghỉ 1s rồi 2s; 4xx không retry.
5. `--pages` mặc định 50.
6. Ghi streaming để file có dữ liệu ngay cả khi lỗi giữa chừng.

## 13. Kết quả builder check

Một subagent đóng vai kỹ sư Python đọc bản thiết kế và nêu 5 điểm phải đoán. Không điểm nào cần người viết trả lời — cả 5 đều do builder quyết và đã được ghi thẳng vào các mục trên:

1. **Card lỗi giữa trang** → `ParseError` (không bỏ qua, không đoán giá trị). Lý do: anti-goal "không CSV sai im lặng". Sửa ở §6.
2. **Mẫu số của log tiến độ và dừng sớm** → mẫu số là `max_pages`, không hardcode 50; chuỗi kết thúc sớm hơn `--pages` là lỗi, exit 1. Sửa ở §8, §9.
3. **Chuỗi 3 trang cho test_crawl** → dùng 3 fixture thật, trong đó `page-50.html` đóng vai trang thứ ba (next `None`); không thêm fixture, không sinh HTML giả. Sửa ở §10.
4. **URL của `ParseError`** → `ParseError` mang `page_url`; `parse_page` đã nhận `page_url` nên không đổi interface. Sửa ở §6.
5. **Backoff retry và delay politeness** → backoff thay delay, không cộng dồn; delay đo từ lần thử cuối. Test retry thấy `sleep [1, 2]`. Sửa ở §7, §10.
