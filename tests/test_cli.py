import csv

from books_crawler.cli import main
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
