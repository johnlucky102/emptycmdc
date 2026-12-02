import csv
import re

from books_crawler.cli import main
from books_crawler.crawl import BASE_URL
from books_crawler.fetch import FetchError
from conftest import PAGE_2_URL, PAGE_3_URL, FakeClient, chain, read


class FailingOnPage2(FakeClient):
    def get(self, url: str) -> str:
        if url == PAGE_2_URL:
            raise FetchError(f"GET {url} failed with status 500", url=url)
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
    captured = capsys.readouterr()
    assert captured.out == ""
    err = captured.err
    assert "20" in err
    assert PAGE_2_URL in err
    # The crawl progress line also mentions "20" ("page 1/50 · 20 books"), so the
    # bare number above pins nothing. These pin the CLI's own message: only the
    # FetchError branch of main() can produce this text.
    assert "Đã lưu 20 dòng." in err
    assert "Lỗi tại" in err
    assert f"Lỗi tại {PAGE_2_URL}" in err


def test_failure_message_names_url_once(tmp_path, capsys):
    """The failure line locates the page once, and the reason does not repeat it."""

    fetch_out = tmp_path / "fetch.csv"
    assert main(
        ["--pages", "50", "--out", str(fetch_out)], client_factory=failing_chain
    ) == 1
    fetch_err = capsys.readouterr().err
    assert fetch_err.count(PAGE_2_URL) == 1, fetch_err
    assert f"Lỗi tại {PAGE_2_URL}: failed with status 500" in fetch_err

    broken = FakeClient({BASE_URL: "<html><body>changed</body></html>"})
    parse_out = tmp_path / "parse.csv"
    assert main(
        ["--pages", "1", "--out", str(parse_out)], client_factory=lambda: broken
    ) == 1
    parse_err = capsys.readouterr().err
    assert parse_err.count(BASE_URL) == 1, parse_err
    assert f"Lỗi tại {BASE_URL}: no book cards found on the page" in parse_err


def test_short_chain_is_reported(tmp_path, capsys):
    out = tmp_path / "books.csv"
    code = main(["--pages", "50", "--out", str(out)], client_factory=chain)
    assert code == 1
    assert len(rows_in(out)) == 60
    captured = capsys.readouterr()
    assert captured.out == ""
    err = captured.err
    assert "3/50" in err
    # "3/50" arrives from the progress line too ("page 3/50 · 60 books"), so the
    # ShortCrawlError message itself needs pinning by its own wording.
    assert "Đã lưu 60 dòng." in err
    assert "chỉ crawl được 3/50 trang" in err


def test_parse_error_reports_page_url(tmp_path, capsys):
    broken = FakeClient({BASE_URL: "<html><body>changed</body></html>"})
    out = tmp_path / "books.csv"
    code = main(["--pages", "1", "--out", str(out)], client_factory=lambda: broken)
    assert code == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    err = captured.err
    assert BASE_URL in err
    # Nothing was written before the failure, so the reported row count is 0; the
    # failure must be located by a "Lỗi tại" message, not by a page URL that
    # happens to appear in some other line.
    assert "Đã lưu 0 dòng." in err
    assert "Lỗi tại" in err
    assert f"Lỗi tại {BASE_URL}" in err


def _error_runs(tmp_path, capsys):
    """Run the three failing crawls and yield ``(out_path, captured)`` for each.

    Kept out of the test bodies so the shared stdout/row-count expectations are
    checked against every error path at once.
    """

    def broken() -> FakeClient:
        return FakeClient({BASE_URL: "<html><body>changed</body></html>"})

    runs = [("50", failing_chain), ("50", chain), ("1", broken)]
    for index, (pages, factory) in enumerate(runs):
        out = tmp_path / f"books-{index}.csv"
        code = main(["--pages", pages, "--out", str(out)], client_factory=factory)
        assert code == 1
        yield out, capsys.readouterr()


def test_error_paths_write_to_stderr_only(tmp_path, capsys):
    for _out, captured in _error_runs(tmp_path, capsys):
        assert captured.out == ""


def test_error_message_row_count_matches_rows_on_disk(tmp_path, capsys):
    for out, captured in _error_runs(tmp_path, capsys):
        reported = re.search(r"Đã lưu (\d+) dòng\.", captured.err)
        assert reported is not None, captured.err
        assert int(reported.group(1)) == len(rows_in(out))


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
