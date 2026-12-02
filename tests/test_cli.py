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
